"""Natural-language personal memory commands for /command.

Handles explicit remember / recall / update / forget requests against
PersonalMemory (the same store behind /personal-os/memory). Forgetting is
two-step: the first request stages a pending deletion keyed by session and
the user must confirm before anything is removed.

Commands that find no matching memory (or no pending deletion) return None
so the caller can fall through to normal command parsing instead of
hijacking unrelated requests.
"""
from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.services.persistence.atomic_json_store import AtomicJsonStore
from app.services.personal.personal_os_service import PersonalMemory
from app.services.sessions.session_manager_service import redact_sensitive_text

_REMEMBER_RE = re.compile(
    r"^(?:please\s+)?remember(?:\s+that|\s+this)?\s+(.+)$", re.IGNORECASE | re.DOTALL
)
_RECALL_RE = re.compile(
    r"^(?:what\s+(?:do|did)\s+you\s+remember(?:\s+about|\s+of)?|"
    r"do\s+you\s+remember|"
    r"tell\s+me\s+what\s+you\s+remember(?:\s+about)?|"
    r"(?:list|show|recall)\s+(?:my\s+)?memories|"
    r"what(?:'s|\s+is|\s+are)\s+my\s+(.+))[:\s]*(.*)$",
    re.IGNORECASE | re.DOTALL,
)
_FORGET_RE = re.compile(
    r"^(?:please\s+)?(?:forget|delete|remove)\s+(?:that\s+|this\s+|the\s+memory\s+|memory\s+|my\s+)?(.+)$",
    re.IGNORECASE | re.DOTALL,
)
_UPDATE_RE = re.compile(
    r"^(?:please\s+)?(?:update|change|correct|set)\s+(?:my\s+|the\s+)?(.+?)\s+(?:to|as|=)\s+(.+)$",
    re.IGNORECASE | re.DOTALL,
)
_CONFIRM_RE = re.compile(
    r"^(?:yes|yeah|yep|confirm|confirmed|go ahead|do it|proceed|ok(?:ay)?)[,.!\s]*"
    r"(?:forget|delete|remove)?[\s.!]*$",
    re.IGNORECASE,
)
_CANCEL_RE = re.compile(r"^(?:no|nope|cancel|never mind|nevermind)\b", re.IGNORECASE)

# "Remember that this/the project ..." refers to the active project and must
# keep flowing to project decision routing instead of personal memory.
_ACTIVE_PROJECT_REF = re.compile(
    r"\b(?:this|the|our|current|active)\s+project\b", re.IGNORECASE
)

# Queries that are pure anaphora or empty of searchable content.
_FORGET_STOPWORDS = {"it", "that", "this", "about it", "about that", "everything", "all", "them"}

_PREFERENCE_HINTS = ("favorite", "favourite", "prefer", "preference", "like", "love", "hate", "always", "never", "usually", "dislike")
_PROJECT_HINTS = ("project", "build", "robot", "arduino", "esp32", "esp8266", "firmware", "circuit", "cad", "3d model", "game")
_GOAL_HINTS = ("goal", "want to", "plan to", "aim to", "hope to", "dream of", "working toward")
_HABIT_HINTS = ("habit", "routine", "every day", "every morning", "every night", "weekly", "daily")
_EVENT_HINTS = ("birthday", "anniversary", "appointment", "meeting on", "event on", "trip on", "deadline")
_STUDY_HINTS = ("study", "studying", "learning", "course", "exam", "revision", "practice")

_PENDING_TTL = timedelta(minutes=10)


def _kind_for(text: str) -> str:
    lowered = text.casefold()
    for hints, kind in (
        (_PREFERENCE_HINTS, "preference"),
        (_GOAL_HINTS, "goal"),
        (_HABIT_HINTS, "habit"),
        (_EVENT_HINTS, "event"),
        (_STUDY_HINTS, "study"),
        (_PROJECT_HINTS, "project"),
    ):
        if any(hint in lowered for hint in hints):
            return kind
    return "preference"


def _title_for(text: str) -> str:
    cleaned = re.sub(r"^(?:that|this|about|of)\s+", "", text.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"^my\s+", "", cleaned, flags=re.IGNORECASE)
    words = cleaned.split()
    title = " ".join(words[:10])
    return title if len(title) <= 160 else title[:157].rstrip() + "..."


class PersonalMemoryCommandService:
    """Detect and execute explicit personal-memory chat commands."""

    def __init__(self, memory: PersonalMemory | None = None, pending_path: str = "memory/pending_memory_forget.json"):
        self.memory = memory or PersonalMemory()
        self.pending_store = AtomicJsonStore(Path(pending_path))

    # ---------------- intent detection ----------------

    def detect(self, text: str) -> dict | None:
        raw = (text or "").strip()
        if not raw:
            return None
        match = _REMEMBER_RE.match(raw)
        if match:
            content = match.group(1).strip().rstrip(".")
            if not content:
                return None
            return {"action": "remember", "content": content}
        match = _RECALL_RE.match(raw)
        if match:
            # The "what's my X" branch captures the subject in group 1;
            # the explicit recall phrases leave it empty and use group 2.
            query = (match.group(1) or match.group(2) or "").strip().rstrip("?.!,;:")
            return {"action": "recall", "query": query}
        match = _FORGET_RE.match(raw)
        if match:
            query = match.group(1).strip().rstrip("?.!,;:")
            if query.casefold() in _FORGET_STOPWORDS or len(query) < 3:
                return None
            return {"action": "forget_query", "query": query}
        match = _UPDATE_RE.match(raw)
        if match:
            subject, value = match.group(1).strip(), match.group(2).strip().rstrip(".")
            if subject and value:
                return {"action": "update", "subject": subject, "value": value}
        if _CONFIRM_RE.match(raw):
            return {"action": "confirm"}
        if _CANCEL_RE.match(raw):
            return {"action": "cancel"}
        return None

    # ---------------- pending forget store ----------------

    def _pending_default(self):
        return {"schema_version": 1, "pending": {}}

    def _stage_forget(self, session_id: str, memory_id: str, title: str):
        def stage(data):
            pending = dict(data.get("pending") or {})
            now = datetime.now(UTC)
            pending = {k: v for k, v in pending.items() if self._pending_valid(v, now)}
            pending[session_id] = {
                "memory_id": memory_id,
                "title": title[:160],
                "expires_at": (now + _PENDING_TTL).isoformat(),
            }
            data["pending"] = pending
            return pending[session_id]
        return self.pending_store.update(stage, self._pending_default())

    @staticmethod
    def _pending_valid(entry, now):
        try:
            return datetime.fromisoformat(entry["expires_at"]) > now
        except (KeyError, TypeError, ValueError):
            return False

    def _pending_for(self, session_id: str):
        data = self.pending_store.read(self._pending_default())
        pending = data.get("pending") or {}
        entry = pending.get(session_id)
        if entry and self._pending_valid(entry, datetime.now(UTC)):
            return entry
        return None

    def has_pending(self, session_id: str) -> bool:
        return self._pending_for(session_id) is not None

    def _clear_pending(self, session_id: str):
        def clear(data):
            pending = dict(data.get("pending") or {})
            pending.pop(session_id, None)
            data["pending"] = pending
            return True
        self.pending_store.update(clear, self._pending_default())

    # ---------------- command entry point ----------------

    def try_handle(self, text: str, session_id: str) -> dict | None:
        """Return a result dict when the input is a handled memory command,
        or None when normal command processing should continue."""
        intent = self.detect(text)
        if intent is None:
            return None
        action = intent["action"]
        if action in {"confirm", "cancel"} and not self.has_pending(session_id):
            return None
        if action == "remember" and _ACTIVE_PROJECT_REF.search(intent["content"]):
            return None
        return self._dispatch(intent, session_id)

    def _dispatch(self, intent: dict, session_id: str) -> dict:
        action = intent["action"]
        if action == "remember":
            return self._remember(intent["content"])
        if action == "recall":
            return self._recall(intent["query"])
        if action == "forget_query":
            return self._forget(intent["query"], session_id)
        if action == "update":
            return self._update(intent["subject"], intent["value"])
        if action == "confirm":
            return self._confirm(session_id)
        if action == "cancel":
            self._clear_pending(session_id)
            return self._ok("cancel", "Okay — I left your saved memories unchanged.")
        return self._ok(action, "I did not understand that memory request.", success=False)

    @staticmethod
    def _ok(action: str, message: str, success: bool = True, **extra) -> dict:
        return {"success": success, "capability": "personal_memory", "action": action,
                "message": message, **extra}

    # ---------------- actions ----------------

    def _remember(self, content: str) -> dict:
        kind = _kind_for(content)
        text = redact_sensitive_text(content.strip())
        title = _title_for(text)
        try:
            row = self.memory.add(kind, title, text, tags=[])
        except (ValueError, OSError):
            return self._ok("remember", "I could not save that to memory right now.", success=False)
        # Confirm only after persistence is verified by reading it back.
        stored = next((item for item in self.memory.list(title) if item["id"] == row["id"]), None)
        if stored is None:
            return self._ok("remember",
                            "I could not verify the memory was saved, so I am not confirming it.",
                            success=False)
        return self._ok(
            "remember",
            f"Got it — I've saved that as a {kind} memory: \"{title}\".",
            kind=kind, memory_id=row["id"],
        )

    def _recall(self, query: str) -> dict:
        items = self.memory.list(query, limit=5)
        if not items:
            scope = f" about \"{query}\"" if query else ""
            return self._ok("recall", f"I don't have any saved memories{scope}.", items=[])
        lines = [f"- [{item['kind']}] {item['title']}" for item in items]
        return self._ok("recall", "Here's what I have saved:\n" + "\n".join(lines), items=items)

    def _forget(self, query: str, session_id: str):
        matches = self.memory.list(query, limit=5)
        if not matches:
            return None  # not a memory deletion — let normal routing decide
        if len(matches) > 1:
            lines = "\n".join(f"- {item['title']}" for item in matches)
            return self._ok("forget_ambiguous",
                            "I found more than one match. Which one should I forget?\n" + lines,
                            candidates=[item["id"] for item in matches])
        item = matches[0]
        self._stage_forget(session_id, item["id"], item["title"])
        return self._ok(
            "forget_pending",
            f"This will permanently remove \"{item['title']}\" from your saved memories. "
            "Reply 'confirm' within 10 minutes to proceed, or 'cancel' to keep it.",
            memory_id=item["id"],
        )

    def _confirm(self, session_id: str) -> dict:
        entry = self._pending_for(session_id)
        self._clear_pending(session_id)
        try:
            self.memory.remove(entry["memory_id"])
        except (KeyError, TypeError):
            return self._ok("forget", "That memory no longer exists, so nothing was removed.", success=False)
        return self._ok("forget",
                        f"Done — I removed \"{entry['title']}\" from your saved memories.",
                        memory_id=entry["memory_id"])

    def _update(self, subject: str, value: str):
        matches = self.memory.list(subject, limit=5)
        if not matches:
            return None  # e.g. "set my alarm to 7" — not a memory edit
        if len(matches) > 1:
            lines = "\n".join(f"- {item['title']}" for item in matches)
            return self._ok("update_ambiguous",
                            "I found more than one match. Which one should I update?\n" + lines,
                            candidates=[item["id"] for item in matches])
        item = matches[0]
        try:
            self.memory.update(item["id"], text=value)
        except (KeyError, ValueError, OSError):
            return self._ok("update", "I could not update that memory right now.", success=False)
        return self._ok("update",
                        f"Updated — \"{item['title']}\" now reads: \"{value}\".",
                        memory_id=item["id"])
