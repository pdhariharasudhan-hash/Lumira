from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


AUTONOMY_SCHEMA_VERSION = 1
AUTONOMY_OPERATIONS = {"agent.dispatch", "workflow.run", "code.execute"}
MAX_EVENTS = 200


class AutonomyPermissionService:
    """Fail-closed durable permissions and lifecycle state for autonomous work."""

    def __init__(self, path: str | Path = "memory/autonomy_permissions.json"):
        self.store = AtomicJsonStore(path)
        self.store.initialize_if_missing({
            "schema_version": AUTONOMY_SCHEMA_VERSION, "permissions": {}, "events": [],
        })

    @staticmethod
    def _operation(operation: str) -> str:
        if not isinstance(operation, str) or operation not in AUTONOMY_OPERATIONS:
            raise ValueError("unsupported autonomous operation")
        return operation

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    def _read(self) -> dict:
        return self._validate(self.store.read())

    @staticmethod
    def _validate(document):
        if (
            not isinstance(document, dict)
            or type(document.get("schema_version")) is not int
            or document.get("schema_version") != AUTONOMY_SCHEMA_VERSION
            or not isinstance(document.get("permissions"), dict)
            or not isinstance(document.get("events"), list)
            or len(document["events"]) > MAX_EVENTS
        ):
            raise PersistenceIntegrityError("Autonomy permission store is invalid")
        level = document.get("action_level")
        if level is not None and (type(level) is not int or not 1 <= level <= 5):
            raise PersistenceIntegrityError("Invalid action level")
        for operation, record in document["permissions"].items():
            if operation not in AUTONOMY_OPERATIONS or not isinstance(record, dict) or type(record.get("enabled")) is not bool:
                raise PersistenceIntegrityError("Invalid autonomy permission")
        if any(not isinstance(event, dict) or event.get("operation") not in AUTONOMY_OPERATIONS
               for event in document["events"]):
            raise PersistenceIntegrityError("Invalid permission event")
        return document

    def revoke_all(self):
        def mutate(document):
            self._validate(document)
            for operation in sorted(AUTONOMY_OPERATIONS):
                document["permissions"][operation] = {"enabled": False, "updated_at": self._now(), "reason": "User requested revocation"}
                self._append_event(document, operation, "permission_revoked")
            return {"success": True, "revoked_operations": sorted(AUTONOMY_OPERATIONS)}
        return self.store.update(mutate, default={"schema_version": AUTONOMY_SCHEMA_VERSION, "permissions": {}, "events": []})

    def status(self) -> dict:
        document = self._read()
        permissions = {}
        for operation in sorted(AUTONOMY_OPERATIONS):
            record = document["permissions"].get(operation, {})
            permissions[operation] = {
                "enabled": record.get("enabled") is True,
                "updated_at": record.get("updated_at"),
                "reason": record.get("reason"),
            }
        return {"success": True, "permissions": permissions, "recent_events": document["events"][-20:]}

    def set_permission(self, operation: str, enabled: bool, reason: str | None = None) -> dict:
        operation = self._operation(operation)
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        if reason is not None and (not isinstance(reason, str) or len(reason) > 500):
            raise ValueError("reason must be at most 500 characters")
        timestamp = self._now()

        def mutate(document):
            self._validate(document)
            if enabled and document.get("action_level") is not None and document["action_level"] < 5:
                raise ValueError("Selected action level does not allow advanced permission grants")
            document["permissions"][operation] = {
                "enabled": enabled,
                "updated_at": timestamp,
                "reason": reason.strip() if isinstance(reason, str) else None,
            }
            self._append_event(document, operation, "permission_granted" if enabled else "permission_revoked")
            return document["permissions"][operation]

        record = self.store.update(mutate, default={
            "schema_version": AUTONOMY_SCHEMA_VERSION, "permissions": {}, "events": [],
        })
        return {"success": True, "operation": operation, "permission": record}

    def authorize(self, operation: str, *, autonomous: bool) -> dict:
        operation = self._operation(operation)
        if autonomous is not True:
            return {"allowed": True, "operation": operation, "mode": "interactive"}
        document = self._read()
        if document.get("action_level") is not None and document["action_level"] < 5:
            return {"allowed": False, "operation": operation, "mode": "autonomous",
                    "code": "action_level_restricted",
                    "message": "The selected action level does not permit advanced autonomous dispatch."}
        record = document["permissions"].get(operation)
        if not isinstance(record, dict) or record.get("enabled") is not True:
            return {
                "allowed": False,
                "operation": operation,
                "mode": "autonomous",
                "code": "autonomous_permission_required",
                "message": f"Explicit permission is required for autonomous operation '{operation}'.",
            }
        return {
            "allowed": True,
            "operation": operation,
            "mode": "autonomous",
            "permission_updated_at": record.get("updated_at"),
        }

    def action_level(self):
        selected = self._read().get("action_level")
        return {"selected": selected, "new_routine_level": selected if selected is not None else 2,
                "advanced_autonomy_requires_existing_permissions": True,
                "scope": "New diagnostic routines and existing autonomous dispatch gates only; no permission grants."}

    def set_action_level(self, level, expected):
        if type(level) is not int or not 1 <= level <= 5:
            raise ValueError("Choose an action level from 1 to 5")
        def mutate(document):
            self._validate(document)
            if document.get("action_level") != expected:
                raise ValueError("Action level changed; review again")
            document["action_level"] = level
            # Lower levels revoke existing autonomous grants, never silently
            # re-enable them on a subsequent level change.
            if level < 5:
                for operation, record in document["permissions"].items():
                    if record["enabled"] is True:
                        record.update(enabled=False, updated_at=self._now(), reason="User selected restrictive action level")
                        self._append_event(document, operation, "permission_revoked")
            return {"selected": level, "new_routine_level": level, "permission_grants_added": False}
        return self.store.update(mutate, {"schema_version": AUTONOMY_SCHEMA_VERSION, "permissions": {}, "events": []})

    def require_local_level(self, minimum, *, new_routine=False):
        selected = self._read().get("action_level")
        effective = selected if selected is not None else (2 if new_routine else 5)
        if effective < minimum:
            raise ValueError("Selected action level does not permit this diagnostic action")

    def record_state(self, operation: str, state: str, *, run_id: str | None = None, detail: str | None = None) -> dict:
        operation = self._operation(operation)
        if not isinstance(state, str) or not state.strip() or len(state) > 40:
            raise ValueError("state must contain 1-40 characters")
        event = {
            "event_id": uuid4().hex,
            "operation": operation,
            "state": state.strip(),
            "run_id": run_id if isinstance(run_id, str) and len(run_id) <= 128 else None,
            "detail": detail[:500] if isinstance(detail, str) else None,
            "timestamp": self._now(),
        }

        def mutate(document):
            self._validate(document)
            self._append_event(document, operation, event["state"], event)
            return event

        return self.store.update(mutate, default={
            "schema_version": AUTONOMY_SCHEMA_VERSION, "permissions": {}, "events": [],
        })

    @staticmethod
    def _append_event(document: dict, operation: str, state: str, event: dict | None = None) -> None:
        item = event or {
            "event_id": uuid4().hex,
            "operation": operation,
            "state": state,
            "run_id": None,
            "detail": None,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        document["events"].append(item)
        del document["events"][:-MAX_EVENTS]
