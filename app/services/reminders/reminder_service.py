from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class ReminderService:
    """Persistent reminders with explicit due checks and retryable inbox delivery."""

    MAX_ITEMS = 1000

    def __init__(self, storage_path: str | Path = "memory/reminders.json", notification_service=None):
        self.storage_path = Path(storage_path)
        self.store = AtomicJsonStore(self.storage_path)
        self.notification_service = notification_service

    @staticmethod
    def _timestamp(value):
        if not isinstance(value, str) or len(value) > 40:
            raise ValueError("Invalid timestamp")
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("Timestamp must include an offset")
        return stamp.astimezone(timezone.utc)

    @classmethod
    def _validate(cls, items):
        if not isinstance(items, list) or len(items) > cls.MAX_ITEMS:
            raise PersistenceIntegrityError("Invalid reminder collection")
        seen = set()
        for item in items:
            try:
                if not isinstance(item, dict):
                    raise ValueError()
                identifier = item["id"]
                if not isinstance(identifier, str) or not identifier or len(identifier) > 100 or identifier in seen:
                    raise ValueError()
                seen.add(identifier)
                if not isinstance(item["message"], str) or not item["message"].strip() or len(item["message"]) > 2000:
                    raise ValueError()
                if item["status"] not in {"pending", "due", "cancelled"}:
                    raise ValueError()
                cls._timestamp(item["due_at"])
                cls._timestamp(item["created_at"])
            except (TypeError, ValueError, KeyError, OverflowError) as exc:
                raise PersistenceIntegrityError("Invalid reminder record") from exc
        return items

    def _load(self):
        return self._validate(self.store.read([]))

    def create(self, message: str, due_at: str, session_id: str | None = None,
               project_id: str | None = None, goal_id: str | None = None) -> dict:
        if not isinstance(message, str) or not message.strip() or len(message) > 2000:
            return {"success": False, "error": "invalid_message"}
        try:
            due = self._timestamp(due_at)
        except (TypeError, ValueError, OverflowError):
            return {"success": False, "error": "invalid_due_at"}
        from app.services.system.core_runtime_bridge_service import CoreRuntimeBridgeService
        context = CoreRuntimeBridgeService().execution_context(
            "reminder_create", session_id=session_id, project_id=project_id, goal_id=goal_id
        )
        item = {"id": f"reminder-{uuid4()}", "message": message.strip(), "due_at": due.isoformat(),
                "status": "pending", "created_at": datetime.now(timezone.utc).isoformat(), "core_context": context}
        def append(items):
            self._validate(items)
            if len(items) >= self.MAX_ITEMS:
                return {"success": False, "error": "reminder_capacity_reached"}
            items.append(item)
            return {"success": True, "reminder": deepcopy(item)}
        return self.store.update(append, [])

    def due(self, now: datetime | None = None) -> dict:
        now = now or datetime.now(timezone.utc)
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Due check requires an offset-aware time")
        now = now.astimezone(timezone.utc)
        def update(items):
            triggered = []
            pending_delivery = 0
            for item in self._validate(items):
                if item["status"] != "pending" or self._timestamp(item["due_at"]) > now:
                    continue
                notification = self._notify_due(item)
                if not notification:
                    pending_delivery += 1
                    continue
                item.update(status="due", triggered_at=now.isoformat(), notification_id=notification)
                triggered.append(deepcopy(item))
            return {"success": pending_delivery == 0, "reminders": triggered, "pending_delivery": pending_delivery}
        return self.store.update(update, [])

    def _notify_due(self, item: dict[str, Any]) -> str | None:
        try:
            service = self.notification_service
            if service is None:
                from app.services.notifications.notification_service import NotificationService
                service = NotificationService()
            context = item.get("core_context") if isinstance(item.get("core_context"), dict) else {}
            values = context.get("context", {}) if isinstance(context.get("context"), dict) else {}
            result = service.create(item["message"], "info", session_id=values.get("session_id"),
                                    project_id=values.get("project_id"), goal_id=values.get("goal_id"),
                                    reminder_id=item["id"])
            notification = result.get("notification") if isinstance(result, dict) and result.get("success") is True else None
            identifier = notification.get("id") if isinstance(notification, dict) else None
            return identifier if isinstance(identifier, str) and identifier else None
        except Exception:
            return None

    def cancel(self, reminder_id: str):
        def update(items):
            for item in self._validate(items):
                if item["id"] == reminder_id:
                    if item["status"] != "pending":
                        return {"success": False, "error": "reminder_not_pending"}
                    item.update(status="cancelled", cancelled_at=datetime.now(timezone.utc).isoformat())
                    return {"success": True, "reminder": deepcopy(item)}
            return {"success": False, "error": "reminder_not_found"}
        return self.store.update(update, [])

    def list(self) -> dict:
        return {"success": True, "reminders": self._load()}
