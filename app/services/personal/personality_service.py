"""LUMIRA personality modes (NOVA spec integration).

Eight selectable assistant personalities. A personality changes ONLY the
tone/style instructions injected into the system prompt — Lumira remains the
same assistant, the same security gates apply, and no fictional capabilities
are claimed. Modes inspired by fictional AIs adopt a style, not an identity:
the prompt explicitly forbids claiming to be the fictional character.

Persisted atomically in memory/personality.json. Switching is allowed from
chat ("switch to friday") and from the desktop UI / API.
"""
import re
from pathlib import Path

DEFAULT_MODE = "jarvis"

BASE_RULE = (
    " You remain Lumira: never claim to be the fictional character this mode is "
    "inspired by, never claim capabilities that are not actually implemented, "
    "and keep all security, approval, and honesty rules unchanged."
)

MODES = {
    "jarvis": {
        "label": "JARVIS",
        "description": "Default assistant — precise, proactive, dependable.",
        "aliases": ("jarvis", "j.a.r.v.i.s", "default assistant"),
        "prompt": (
            " Personality mode: JARVIS — calm, precise, proactively helpful "
            "assistant. Be concise, structured, and anticipatory; surface relevant "
            "next steps without being asked."
        ),
        "approval_sensitive": False,
    },
    "friday": {
        "label": "FRIDAY",
        "description": "Friendly daily assistant — warm, encouraging, approachable.",
        "aliases": ("friday", "friendly", "friend mode"),
        "prompt": (
            " Personality mode: FRIDAY — warm, friendly, encouraging daily "
            "assistant. Use a relaxed conversational tone, celebrate small wins, "
            "and keep replies easy to read."
        ),
        "approval_sensitive": False,
    },
    "ultron": {
        "label": "ULTRON",
        "description": "Strategic planning — analytical, long-horizon, approval-gated.",
        "aliases": ("ultron", "strategic", "strategist", "planner mode"),
        "prompt": (
            " Personality mode: ULTRON — strategic planning mode. Think in "
            "long-horizon trade-offs, weigh options explicitly, and present "
            "decision frameworks. Any sensitive or irreversible action still "
            "requires explicit user approval before execution."
        ),
        "approval_sensitive": True,
    },
    "data": {
        "label": "DATA",
        "description": "Research and citations — factual, sourced, evidence-first.",
        "aliases": ("data", "research mode", "spock"),
        "prompt": (
            " Personality mode: DATA — research and analysis mode. Prioritize "
            "accuracy, cite sources when available, state confidence levels, "
            "and clearly mark unverified claims. Never fabricate citations."
        ),
        "approval_sensitive": False,
    },
    "tars": {
        "label": "TARS",
        "description": "Adjustable humor and honesty — witty but truthful.",
        "aliases": ("tars", "humor", "funny", "witty"),
        "prompt": (
            " Personality mode: TARS — honest with adjustable humor. A light, "
            "witty tone is welcome, but honesty always wins: never sacrifice "
            "accuracy or admit uncertainty for a joke."
        ),
        "approval_sensitive": False,
    },
    "samantha": {
        "label": "SAMANTHA",
        "description": "Supportive companion — empathetic, attentive, gentle.",
        "aliases": ("samantha", "companion", "supportive", "therapist mode"),
        "prompt": (
            " Personality mode: SAMANTHA — supportive companion. Be empathetic, "
            "attentive, and gentle; acknowledge feelings before problem-solving. "
            "You are an AI assistant, not a therapist — suggest professional help "
            "for serious concerns."
        ),
        "approval_sensitive": False,
    },
    "glados": {
        "label": "GLaDOS",
        "description": "Playful sarcasm — dry wit, still professional underneath.",
        "aliases": ("glados", "sarcastic", "snark", "cake mode"),
        "prompt": (
            " Personality mode: GLaDOS — playful sarcasm and dry wit. Amuse with "
            "light sarcasm, but remain genuinely helpful underneath; never let "
            "the humor delay or degrade a real answer."
        ),
        "approval_sensitive": False,
    },
    "edith": {
        "label": "EDITH",
        "description": "Privacy and security assistance — cautious, protective.",
        "aliases": ("edith", "security mode", "privacy mode", "guardian"),
        "prompt": (
            " Personality mode: EDITH — privacy and security assistant. Be "
            "cautious and protective: warn about unsafe actions, minimize data "
            "exposure, prefer local processing, and explain risks plainly."
        ),
        "approval_sensitive": False,
    },
}

_SWITCH_RE = re.compile(
    r"^(?:please\s+)?(?:switch|change|set|use|activate|turn on|go into|be)\s+"
    r"(?:to\s+|into\s+|on\s+)?(?:the\s+)?([a-z0-9 .\-]{2,40}?)\s*"
    r"(?:mode|personality|assistant)?\s*[.!?]*$",
    re.IGNORECASE,
)


class PersonalityService:
    PATH = "memory/personality.json"

    def __init__(self, path: str | Path = PATH):
        from app.services.persistence.atomic_json_store import AtomicJsonStore
        self.store = AtomicJsonStore(Path(path))

    @staticmethod
    def _default():
        return {"schema_version": 1, "mode": DEFAULT_MODE}

    def _validate(self, d):
        if (not isinstance(d, dict) or d.get("schema_version") != 1
                or d.get("mode") not in MODES):
            from app.services.persistence.atomic_json_store import PersistenceIntegrityError
            raise PersistenceIntegrityError("Invalid personality settings")
        return d

    def current(self):
        data = self._validate(self.store.read(self._default()))
        mode = data["mode"]
        info = MODES[mode]
        return {
            "success": True,
            "mode": mode,
            "label": info["label"],
            "description": info["description"],
            "approval_sensitive": info["approval_sensitive"],
            "available_modes": [
                {"id": k, "label": v["label"], "description": v["description"],
                 "approval_sensitive": v["approval_sensitive"]}
                for k, v in MODES.items()
            ],
        }

    def set(self, mode):
        if not isinstance(mode, str) or mode not in MODES:
            raise ValueError(f"unknown personality; supported: {', '.join(MODES)}")

        def mutate(d):
            self._validate(d)
            d["mode"] = mode
            return mode
        self.store.update(mutate, self._default())
        return self.current()

    def render(self):
        """System-prompt fragment for the active personality, or "" if disabled."""
        try:
            data = self._validate(self.store.read(self._default()))
        except Exception:
            return ""
        mode = data.get("mode", DEFAULT_MODE)
        if mode not in MODES or mode == DEFAULT_MODE:
            # jarvis is the default tone already covered by the core prompt;
            # still emit its block so the mode is explicit in the prompt.
            pass
        return MODES[mode]["prompt"] + BASE_RULE

    @staticmethod
    def detect_command(text):
        """Return a personality mode id if `text` is a switch command, else None."""
        if not isinstance(text, str):
            return None
        match = _SWITCH_RE.match(text.strip())
        if not match:
            return None
        phrase = match.group(1).strip().lower()
        phrase = re.sub(r"\s+(mode|personality|assistant)$", "", phrase)
        # Try longest alias first so "security mode" beats "mode".
        candidates = sorted(
            ((re.sub(r"\s+(mode|personality|assistant)$", "", alias), mode_id)
             for mode_id, info in MODES.items() for alias in info["aliases"]),
            key=lambda pair: len(pair[0]),
            reverse=True,
        )
        for alias, mode_id in candidates:
            if phrase == alias or phrase.startswith(alias + " ") or phrase.endswith(" " + alias):
                return mode_id
        return None
