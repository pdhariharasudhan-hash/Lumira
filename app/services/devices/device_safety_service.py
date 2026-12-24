"""Device safety controls: global emergency stop and command audit log.

The emergency stop is a restrictive operator control — engaging or
releasing it requires explicit confirmation but no model involvement, so it
stays fast and works even when inference is unavailable. While engaged,
DeviceGatewayService refuses every command send.
"""
from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError

ESTOP_SCHEMA_VERSION = 1
AUDIT_SCHEMA_VERSION = 1
MAX_AUDIT = 200
MAX_HISTORY = 50


class DeviceSafetyService:
    """Global emergency stop state persisted across restarts."""

    def __init__(self, path: str | Path = "memory/device_estop.json"):
        self.store = AtomicJsonStore(Path(path))
        if not Path(path).exists():
            self.store.write(self._default())

    @staticmethod
    def _default():
        return {"schema_version": ESTOP_SCHEMA_VERSION, "active": False,
                "reason": None, "engaged_at": None, "released_at": None, "history": []}

    @staticmethod
    def _validate(document):
        if not isinstance(document, dict) or document.get("schema_version") != ESTOP_SCHEMA_VERSION:
            raise PersistenceIntegrityError("Device emergency-stop store is invalid")
        if type(document.get("active")) is not bool or not isinstance(document.get("history"), list):
            raise PersistenceIntegrityError("Device emergency-stop store is invalid")
        return document

    def status(self) -> dict:
        document = self._validate(self.store.read(self._default()))
        return {"active": document["active"], "reason": document.get("reason"),
                "engaged_at": document.get("engaged_at"), "released_at": document.get("released_at"),
                "history": list(document.get("history", []))[-10:]}

    def is_active(self) -> bool:
        return self.status()["active"] is True

    def engage(self, reason: str = "") -> dict:
        now = datetime.now(UTC).isoformat()
        clean_reason = (reason or "").strip()[:200]

        def mutate(document):
            self._validate(document)
            was_active = document["active"]
            document["active"] = True
            document["reason"] = clean_reason or document.get("reason")
            document["engaged_at"] = now if not was_active else document.get("engaged_at")
            document["history"].append({"event": "engaged", "at": now, "reason": document["reason"]})
            document["history"] = document["history"][-MAX_HISTORY:]
            return self.status_from(document)

        return self.store.update(mutate, self._default())

    def release(self) -> dict:
        now = datetime.now(UTC).isoformat()

        def mutate(document):
            self._validate(document)
            document["active"] = False
            document["released_at"] = now
            document["history"].append({"event": "released", "at": now})
            document["history"] = document["history"][-MAX_HISTORY:]
            return self.status_from(document)

        return self.store.update(mutate, self._default())

    @staticmethod
    def status_from(document):
        return {"active": document["active"], "reason": document.get("reason"),
                "engaged_at": document.get("engaged_at"), "released_at": document.get("released_at"),
                "history": list(document.get("history", []))[-10:]}


class DeviceCommandAudit:
    """Bounded audit trail of device commands that reached the transport."""

    def __init__(self, path: str | Path = "memory/device_command_audit.json"):
        self.store = AtomicJsonStore(Path(path))
        if not Path(path).exists():
            self.store.write({"schema_version": AUDIT_SCHEMA_VERSION, "entries": []})

    @staticmethod
    def _default():
        return {"schema_version": AUDIT_SCHEMA_VERSION, "entries": []}

    @staticmethod
    def _validate(document):
        if not isinstance(document, dict) or document.get("schema_version") != AUDIT_SCHEMA_VERSION or not isinstance(document.get("entries"), list):
            raise PersistenceIntegrityError("Device command audit store is invalid")
        return document

    def record(self, device_id: str, device_type: str, action: str, command_id, success: bool, transport: str = "") -> dict:
        entry = {
            "entry_id": str(uuid4()),
            "at": datetime.now(UTC).isoformat(),
            "device_id": device_id if isinstance(device_id, str) else "",
            "device_type": device_type if isinstance(device_type, str) else "",
            "action": action if isinstance(action, str) else "",
            "command_id": command_id if isinstance(command_id, str) else None,
            "success": success is True,
            "transport": transport if isinstance(transport, str) else "",
        }

        def mutate(document):
            self._validate(document)
            document["entries"].append(entry)
            document["entries"] = document["entries"][-MAX_AUDIT:]
            return entry

        return self.store.update(mutate, self._default())

    def list(self, limit: int = 50) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 0 <= limit <= MAX_AUDIT:
            raise ValueError("limit must be between 0 and 200")
        document = self._validate(self.store.read(self._default()))
        return list(reversed(document["entries"]))[:limit]
