from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class PersonalLibraryService:
    """Bounded private catalog for documents, notes and references."""

    TYPES = {"document", "note", "idea", "research", "reference", "link", "generated_content"}
    MAX_ITEMS = 5000
    MAX_TOTAL_CHARACTERS = 10_000_000

    def __init__(self, path: str | Path = "memory/personal_library.json"):
        self.store = AtomicJsonStore(path)
        self.path = Path(path)
        self.store.initialize_if_missing(self._default())

    @staticmethod
    def _default():
        return {"schema_version": 1, "items": []}

    @staticmethod
    def _clean(value, name, limit):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"{name} must contain 1 to {limit} characters")
        return value.strip()

    @classmethod
    def _validate(cls, document):
        if not isinstance(document, dict) or type(document.get("schema_version")) is not int or document["schema_version"] != 1 or not isinstance(document.get("items"), list):
            raise PersistenceIntegrityError("Invalid personal library schema")
        items = document["items"]
        if len(items) > cls.MAX_ITEMS:
            raise PersistenceIntegrityError("Personal library exceeds retention limit")
        seen = set()
        total = 0
        for item in items:
            try:
                if not isinstance(item, dict):
                    raise ValueError()
                identifier = cls._clean(item["item_id"], "item_id", 128)
                if identifier in seen or identifier != item["item_id"]:
                    raise ValueError()
                seen.add(identifier)
                cls._clean(item["title"], "title", 300)
                if item["type"] not in cls.TYPES or not isinstance(item["content"], str) or len(item["content"]) > 100000:
                    raise ValueError()
                for field, maximum in (("project_id", 200), ("source", 2000)):
                    if item.get(field) is not None:
                        cls._clean(item[field], field, maximum)
                datetime.fromisoformat(item["created_at"])
                total += len(item["content"])
                if total > cls.MAX_TOTAL_CHARACTERS:
                    raise ValueError()
            except (ValueError, KeyError, TypeError) as exc:
                raise PersistenceIntegrityError("Invalid personal library item") from exc
        return document

    def add(self, title: str, item_type: str, content: str = "", project_id: str | None = None, source: str | None = None) -> dict:
        title = self._clean(title, "title", 300)
        if not isinstance(item_type, str) or item_type not in self.TYPES:
            raise ValueError("Unsupported library item type")
        if not isinstance(content, str) or len(content) > 100000:
            raise ValueError("Content must be at most 100000 characters")
        if project_id is not None:
            project_id = self._clean(project_id, "project_id", 200)
        if source is not None:
            source = self._clean(source, "source", 2000)
        item = {"item_id": str(uuid4()), "title": title, "type": item_type, "content": content,
                "project_id": project_id, "source": source, "created_at": datetime.now(UTC).isoformat()}
        def append(document):
            items = self._validate(document)["items"]
            if len(items) >= self.MAX_ITEMS or sum(len(x["content"]) for x in items) + len(content) > self.MAX_TOTAL_CHARACTERS:
                raise ValueError("Personal library capacity reached")
            items.append(item)
            return deepcopy(item)
        return self.store.update(append, self._default())

    def _items(self):
        return self._validate(self.store.read(self._default()))["items"]

    @staticmethod
    def _limit(limit):
        if type(limit) is not int or not 0 <= limit <= 200:
            raise ValueError("Limit must be between 0 and 200")

    def list(self, item_type: str | None = None, project_id: str | None = None, limit: int = 100) -> list[dict]:
        if item_type is not None and (not isinstance(item_type, str) or item_type not in self.TYPES):
            raise ValueError("Unsupported library item type")
        self._limit(limit)
        if project_id is not None:
            project_id = self._clean(project_id, "project_id", 200)
        items = [item for item in reversed(self._items()) if (item_type is None or item["type"] == item_type) and (project_id is None or item.get("project_id") == project_id)]
        return deepcopy(items[:limit])

    def search(self, query: str, limit: int = 50, item_type: str | None = None) -> list[dict]:
        self._limit(limit)
        query = self._clean(query, "query", 500).casefold()
        if item_type is not None and (not isinstance(item_type, str) or item_type not in self.TYPES):
            raise ValueError("Unsupported library item type")
        return deepcopy([item for item in reversed(self._items()) if (item_type is None or item["type"] == item_type) and query in (item["title"] + "\n" + item["content"]).casefold()][:limit])

    def get(self, item_id):
        item_id = self._clean(item_id, "item_id", 128)
        return next((deepcopy(item) for item in self._items() if item["item_id"] == item_id), None)

    def rename(self, item_id, title):
        item_id = self._clean(item_id, "item_id", 128)
        title = self._clean(title, "title", 300)
        def update(document):
            for item in self._validate(document)["items"]:
                if item["item_id"] == item_id:
                    item["title"] = title
                    item["updated_at"] = datetime.now(UTC).isoformat()
                    return deepcopy(item)
            raise KeyError("Item not found")
        return self.store.update(update, self._default())
