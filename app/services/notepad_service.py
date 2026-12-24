from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4
from typing import Any

from app.services.memory.memory_service import MemoryService
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class NotepadValidationError(ValueError):
    pass


class NotepadService:
    """Small persistent personal notepad backed by atomic JSON writes."""

    def __init__(self, path: str = "memory/notepad.json"):
        self.path = path
        self.store = AtomicJsonStore(path)
        self._ensure_store()

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    def _ensure_store(self) -> None:
        if Path(self.path).exists():
            self._validate_document(self.store.read(default=None))
            return
        # Initialization and mutations share the same store lock, so concurrent
        # constructors cannot erase an already-created note in this process.
        self.store.update(self._validate_document, default={"schema_version": 1, "notes": []})

    @staticmethod
    def _validate_document(document: Any) -> None:
        if not isinstance(document, dict) or document.get("schema_version") != 1:
            raise PersistenceIntegrityError("Notepad document has an unsupported schema")
        notes = document.get("notes")
        if not isinstance(notes, list):
            raise PersistenceIntegrityError("Notepad notes must be a list")
        seen: set[str] = set()
        for note in notes:
            if not isinstance(note, dict):
                raise PersistenceIntegrityError("Notepad contains a malformed note")
            note_id, title, content = note.get("note_id"), note.get("title"), note.get("content")
            if (
                not isinstance(note_id, str) or not note_id.strip() or note_id in seen
                or not isinstance(title, str) or not title.strip() or len(title) > 200
                or not isinstance(content, str) or len(content) > 20000
                or not isinstance(note.get("created_at"), str)
                or not isinstance(note.get("updated_at"), str)
            ):
                raise PersistenceIntegrityError("Notepad contains an invalid note record")
            seen.add(note_id)

    def _read(self) -> dict[str, Any]:
        document = self.store.read(default=None)
        self._validate_document(document)
        return document

    @staticmethod
    def _text(value: Any, field: str, maximum: int, allow_empty: bool = False) -> str:
        if not isinstance(value, str):
            raise NotepadValidationError(f"{field} must be text")
        value = value.strip() if field == "title" else value
        if (not allow_empty and not value.strip()) or len(value) > maximum:
            raise NotepadValidationError(f"{field} must be non-empty and at most {maximum} characters")
        return MemoryService._safe_text(value)

    def list_notes(self) -> list[dict[str, Any]]:
        notes = deepcopy(self._read()["notes"])
        notes.sort(key=lambda item: (item["updated_at"], item["note_id"]), reverse=True)
        return notes

    def search_notes(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        query = self._text(query, "query", 500)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise NotepadValidationError("limit must be between 1 and 100")
        terms = [term.casefold() for term in query.split() if term]
        matches = []
        for note in self.list_notes():
            searchable = (note["title"] + " " + note["content"]).casefold()
            if all(term in searchable for term in terms):
                matches.append(note)
                if len(matches) >= limit:
                    break
        return matches

    def recent_notes(self, limit: int = 20) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 0 <= limit <= 100:
            raise NotepadValidationError("limit must be between 0 and 100")
        return self.list_notes()[:limit]

    def note_summary(self) -> dict[str, int]:
        notes = self.list_notes()
        return {"total": len(notes), "with_content": sum(1 for note in notes if note.get("content", "").strip())}

    def create_note(self, title: str, content: str = "") -> dict[str, Any]:
        title = self._text(title, "title", 200)
        content = self._text(content, "content", 20000, allow_empty=True)
        now = self._now()
        note = {
            "note_id": uuid4().hex,
            "title": title,
            "content": content,
            "created_at": now,
            "updated_at": now,
        }
        def append(document):
            self._validate_document(document)
            document["notes"].append(note)
            return deepcopy(note)

        return self.store.update(append, default=None)

    def update_note(self, note_id: str, *, title: str | None = None, content: str | None = None) -> dict[str, Any]:
        if not isinstance(note_id, str) or not note_id.strip():
            raise NotepadValidationError("note_id is invalid")
        if title is None and content is None:
            raise NotepadValidationError("At least one field must be supplied")
        safe_title = self._text(title, "title", 200) if title is not None else None
        safe_content = self._text(content, "content", 20000, allow_empty=True) if content is not None else None

        def update(document):
            self._validate_document(document)
            for note in document["notes"]:
                if note["note_id"] != note_id:
                    continue
                if safe_title is not None:
                    note["title"] = safe_title
                if safe_content is not None:
                    note["content"] = safe_content
                note["updated_at"] = self._now()
                return deepcopy(note)
            raise KeyError(note_id)

        return self.store.update(update, default=None)

    def delete_note(self, note_id: str) -> bool:
        if not isinstance(note_id, str) or not note_id.strip():
            raise NotepadValidationError("note_id is invalid")
        def remove(document):
            self._validate_document(document)
            remaining = [note for note in document["notes"] if note["note_id"] != note_id]
            if len(remaining) == len(document["notes"]):
                raise KeyError(note_id)
            document["notes"] = remaining
            return True

        return self.store.update(remove, default=None)
