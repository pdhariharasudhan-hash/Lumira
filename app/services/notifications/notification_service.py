from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class NotificationService:
    """Durable in-app inbox. Retains existing records when capacity is reached."""

    MAX_ITEMS = 500
    LEVELS = {"info", "success", "warning", "error"}

    def __init__(self, storage_path: str | Path = "memory/notifications.json"):
        self.storage_path = Path(storage_path)
        self.store = AtomicJsonStore(self.storage_path)

    @classmethod
    def _validate(cls, items):
        if not isinstance(items, list) or len(items) > cls.MAX_ITEMS:
            raise PersistenceIntegrityError("Invalid notification collection")
        seen = set()
        for item in items:
            try:
                if not isinstance(item, dict):
                    raise ValueError()
                identifier = item["id"]
                if not isinstance(identifier, str) or not identifier or len(identifier) > 128 or identifier in seen:
                    raise ValueError()
                seen.add(identifier)
                if not isinstance(item["message"], str) or not item["message"].strip() or len(item["message"]) > 2000:
                    raise ValueError()
                if item["level"] not in cls.LEVELS or item["status"] not in {"read", "unread"}:
                    raise ValueError()
                datetime.fromisoformat(item["created_at"])
            except (KeyError, TypeError, ValueError) as exc:
                raise PersistenceIntegrityError("Invalid notification record") from exc
        return items

    def _load(self):
        return self._validate(self.store.read([]))

    def create(self, message: str, level: str = "info",
               session_id: str | None = None, project_id: str | None = None,
               goal_id: str | None = None, *, reminder_id: str | None = None) -> dict[str, Any]:
        if not isinstance(message, str) or not message.strip() or len(message) > 2000:
            return {"success": False, "error": "invalid_message"}
        if not isinstance(level, str) or level not in self.LEVELS:
            return {"success": False, "error": "invalid_level"}
        if reminder_id is not None and (not isinstance(reminder_id, str) or not reminder_id or len(reminder_id) > 100):
            return {"success": False, "error": "invalid_reminder_id"}

        from app.services.system.core_runtime_bridge_service import CoreRuntimeBridgeService
        context = CoreRuntimeBridgeService().execution_context(
            "notification_create", session_id=session_id, project_id=project_id, goal_id=goal_id
        )
        item = {
            "id": f"notification-{uuid4()}" if reminder_id is None else f"due-{reminder_id}",
            "message": message.strip(), "level": level, "status": "unread",
            "created_at": datetime.now(timezone.utc).isoformat(), "core_context": context,
        }
        def append(items):
            self._validate(items)
            existing = next((entry for entry in items if entry["id"] == item["id"]), None)
            if existing is not None:
                if existing["message"] != item["message"] or existing["level"] != level:
                    return {"success": False, "error": "notification_conflict"}
                return {"success": True, "notification": deepcopy(existing)}
            if len(items) >= self.MAX_ITEMS:
                return {"success": False, "error": "notification_capacity_reached"}
            items.append(item)
            return {"success": True, "notification": deepcopy(item)}
        return self.store.update(append, [])

    def create_from_core_event(self, event_record: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(event_record, dict):
            return {"success": False, "error": "invalid_event_record"}
        event = event_record.get("event_record", event_record)
        if not isinstance(event, dict):
            return {"success": False, "error": "invalid_event_record"}
        context = event.get("core_context") if isinstance(event.get("core_context"), dict) else {}
        values = context.get("context") if isinstance(context.get("context"), dict) else {}
        label = str(event.get("event") or "core_event").replace("_", " ").capitalize()
        source = str(event.get("source") or "lumira")
        return self.create(f"{label} ({source})", "info", session_id=values.get("session_id"),
                           project_id=values.get("project_id"), goal_id=values.get("goal_id"))

    def list(self, unread_only: bool = False):
        items = self._load()
        return {"success": True, "notifications": [item for item in items if not unread_only or item["status"] == "unread"]}

    def mark_all_read(self):
        def update(items):
            now = datetime.now(timezone.utc).isoformat()
            changed = 0
            for item in self._validate(items):
                if item["status"] == "unread":
                    item.update(status="read", read_at=now)
                    changed += 1
            return {"success": True, "marked_read": changed}
        return self.store.update(update, [])

    def delete(self, notification_id: str):
        def update(items):
            for index, item in enumerate(self._validate(items)):
                if item["id"] == notification_id:
                    items.pop(index)
                    return {"success": True, "deleted_id": notification_id}
            return {"success": False, "error": "notification_not_found"}
        return self.store.update(update, [])

    def mark_read(self, notification_id: str):
        def update(items):
            for item in self._validate(items):
                if item["id"] == notification_id:
                    if item["status"] != "read":
                        item.update(status="read", read_at=datetime.now(timezone.utc).isoformat())
                    return {"success": True, "notification": deepcopy(item)}
            return {"success": False, "error": "notification_not_found"}
        return self.store.update(update, [])
