from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class PersonalTodoService:
    STATUSES = {"pending", "in_progress", "blocked", "completed", "paused"}
    PRIORITIES = {"low", "medium", "high", "critical"}
    MAX_ITEMS = 1000

    def __init__(self, path: str | Path = "memory/personal_todos.json"):
        self.store = AtomicJsonStore(path)
        self.store.initialize_if_missing(self._default())

    @staticmethod
    def _default():
        return {"schema_version": 1, "items": []}

    @staticmethod
    def _text(value, maximum, field, optional=False):
        if value is None and optional:
            return None
        if not isinstance(value, str) or not value.strip() or len(value) > maximum:
            raise ValueError(f"{field} must contain 1 to {maximum} characters")
        return value.strip()

    @classmethod
    def _validate(cls, data):
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise PersistenceIntegrityError("invalid personal todo schema")
        items = data.get("items")
        if not isinstance(items, list) or len(items) > cls.MAX_ITEMS:
            raise PersistenceIntegrityError("invalid personal todo collection")
        seen = set()
        for item in items:
            try:
                if not isinstance(item, dict):
                    raise ValueError("invalid item")
                identifier = cls._text(item.get("task_id"), 128, "task_id")
                if identifier != item["task_id"] or identifier in seen:
                    raise ValueError("duplicate or invalid id")
                seen.add(identifier)
                cls._text(item.get("title"), 500, "title")
                cls._text(item.get("project_id"), 200, "project_id", optional=True)
                cls._text(item.get("blocker"), 1000, "blocker", optional=True)
                if item.get("priority") not in cls.PRIORITIES or item.get("status") not in cls.STATUSES:
                    raise ValueError("invalid task state")
                progress = item.get("progress")
                if type(progress) is not int or not 0 <= progress <= 100 or (progress == 100) != (item["status"] == "completed"):
                    raise ValueError("invalid progress")
                datetime.fromisoformat(item["created_at"])
                cls._deadline(item.get("due_at"))
            except (ValueError, KeyError, TypeError) as exc:
                raise PersistenceIntegrityError("invalid personal todo record") from exc
        return items

    @staticmethod
    def _deadline(value):
        if value is None:
            return None
        from datetime import date
        if not isinstance(value, str) or len(value) > 40:
            raise ValueError("Invalid deadline")
        if len(value) == 10:
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError("Invalid deadline")
            return value
        stamp = datetime.fromisoformat(value)
        if stamp.utcoffset() is None:
            raise ValueError("Deadline must include timezone offset")
        return stamp.isoformat()

    def set_deadline(self, task_id, due_at):
        task_id = self._text(task_id, 128, "task_id")
        due_at = self._deadline(due_at)
        def update(data):
            for item in self._validate(data):
                if item["task_id"] == task_id:
                    item["due_at"] = due_at
                    item["updated_at"] = datetime.now(UTC).isoformat()
                    return deepcopy(item)
            raise KeyError("task not found")
        return self.store.update(update, self._default())

    def create(self, title: str, priority: str = "medium", project_id: str | None = None, blocker: str | None = None):
        title = self._text(title, 500, "title")
        if not isinstance(priority, str) or priority not in self.PRIORITIES:
            raise ValueError("unsupported priority")
        project_id = self._text(project_id, 200, "project_id", optional=True)
        blocker = self._text(blocker, 1000, "blocker", optional=True)
        item = {"task_id": str(uuid4()), "title": title, "priority": priority,
                "project_id": project_id, "blocker": blocker, "status": "blocked" if blocker else "pending",
                "progress": 0, "created_at": datetime.now(UTC).isoformat()}
        def append(data):
            items = self._validate(data)
            if len(items) >= self.MAX_ITEMS:
                raise ValueError("task capacity reached; existing tasks preserved")
            items.append(item)
            return deepcopy(item)
        return self.store.update(append, self._default())

    def update_progress(self, task_id: str, progress: int):
        task_id = self._text(task_id, 128, "task_id")
        if type(progress) is not int or not 0 <= progress <= 100:
            raise ValueError("progress must be between 0 and 100")
        def update(data):
            for item in self._validate(data):
                if item["task_id"] == task_id:
                    if progress == 100 and item.get("blocker"):
                        raise ValueError("resolve task blocker before completing")
                    item["progress"] = progress
                    item["status"] = "completed" if progress == 100 else ("blocked" if item.get("blocker") else "in_progress" if progress else "pending")
                    item["updated_at"] = datetime.now(UTC).isoformat()
                    return deepcopy(item)
            raise KeyError("task not found")
        return self.store.update(update, self._default())

    def resolve_blocker(self, task_id: str):
        task_id = self._text(task_id, 128, "task_id")
        def update(data):
            for item in self._validate(data):
                if item["task_id"] == task_id:
                    item["blocker"] = None
                    if item["status"] == "blocked":
                        item["status"] = "in_progress" if item["progress"] else "pending"
                    item["updated_at"] = datetime.now(UTC).isoformat()
                    return deepcopy(item)
            raise KeyError("task not found")
        return self.store.update(update, self._default())

    def list(self, status: str | None = None):
        if status is not None and (not isinstance(status, str) or status not in self.STATUSES):
            raise ValueError("unsupported status")
        return [deepcopy(item) for item in reversed(self._validate(self.store.read(self._default()))) if status is None or item["status"] == status]
