from __future__ import annotations

import re
import json
import hashlib
from copy import deepcopy
from pathlib import Path
from typing import Any

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError
from app.services.plugins.plugin_execution_provider import PluginExecutionProvider
from app.services.security.security_audit_log_service import SecurityAuditLogService


class PluginRegistryError(ValueError):
    pass


class PluginRegistryService:
    """Plugin lifecycle and execution policy; plugin source only runs in the sandbox provider."""

    APPROVAL_STATES = {"approved", "pending", "revoked"}
    MAX_PLUGINS = 100
    MAX_MANIFEST_BYTES = 16_384
    MAX_PLUGIN_SOURCE_BYTES = 65_536
    MANIFEST_FIELDS = {
        "schema_version", "plugin_id", "name", "version", "api_version",
        "description", "capabilities", "permissions", "dependencies",
    }

    def __init__(
        self,
        registry_path: str | Path = "memory/plugins/registry.json",
        audit_log: SecurityAuditLogService | None = None,
        execution_provider: PluginExecutionProvider | None = None,
    ) -> None:
        self.store = AtomicJsonStore(registry_path)
        self.audit_log = audit_log or SecurityAuditLogService()
        self.execution_provider = execution_provider or PluginExecutionProvider()

    @staticmethod
    def _empty_document() -> dict:
        return {"schema_version": 1, "plugins": {}}

    def _read(self) -> dict:
        document = self.store.read(default=self._empty_document())
        if (
            not isinstance(document, dict)
            or document.get("schema_version") != 1
            or not isinstance(document.get("plugins"), dict)
            or len(document["plugins"]) > self.MAX_PLUGINS
        ):
            raise PersistenceIntegrityError("Invalid plugin registry document")
        for plugin_id, record in document["plugins"].items():
            self._validate_plugin(plugin_id, record)
        return document

    @classmethod
    def _validate_plugin(cls, plugin_id: str, record: Any) -> dict:
        if (
            not isinstance(plugin_id, str)
            or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,127}", plugin_id)
            or not isinstance(record, dict)
        ):
            raise PersistenceIntegrityError("Invalid plugin registry entry")
        manifest = record.get("manifest")
        if not isinstance(manifest, dict):
            raise PersistenceIntegrityError("Plugin manifest must be an object")
        if (
            set(manifest) != cls.MANIFEST_FIELDS
            or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1
        ):
            raise PersistenceIntegrityError("Invalid plugin manifest shape or schema version")
        if manifest.get("plugin_id") != plugin_id:
            raise PersistenceIntegrityError("Plugin manifest ID mismatch")
        for field in ("name", "version", "api_version", "description"):
            value = manifest.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 500:
                raise PersistenceIntegrityError(f"Invalid plugin manifest field: {field}")
        for field in ("capabilities", "permissions", "dependencies"):
            value = manifest.get(field)
            if (
                not isinstance(value, list)
                or len(value) > 100
                or not all(isinstance(item, str) and item.strip() and len(item) <= 200 for item in value)
                or len(set(value)) != len(value)
            ):
                raise PersistenceIntegrityError(f"Invalid plugin manifest field: {field}")
        if not all(re.fullmatch(r"[a-zA-Z0-9._-]{1,200}", item) for item in manifest["permissions"]):
            raise PersistenceIntegrityError("Invalid plugin permission declaration")
        approval = record.get("approval_state")
        grants = record.get("granted_permissions")
        if approval not in cls.APPROVAL_STATES:
            raise PersistenceIntegrityError("Invalid plugin approval state")
        if (
            not isinstance(grants, list)
            or len(grants) > 100
            or not all(isinstance(item, str) and item.strip() and len(item) <= 200 for item in grants)
        ):
            raise PersistenceIntegrityError("Invalid plugin permission grants")
        permissions = set(manifest["permissions"])
        if not set(grants).issubset(permissions):
            raise PersistenceIntegrityError("Plugin permission grant exceeds manifest declarations")
        if approval != "approved" and grants:
            raise PersistenceIntegrityError("Unapproved plugin cannot retain permission grants")
        enabled = record.get("execution_enabled", False)
        if (
            not isinstance(enabled, bool)
            or (
                enabled
                and (
                    approval != "approved"
                    or not permissions.issubset(grants)
                )
            )
        ):
            raise PersistenceIntegrityError("Invalid plugin execution state")
        source = record.get("source_code")
        source_hash = record.get("source_sha256")
        if source is not None:
            try:
                source_size = len(source.encode("utf-8")) if isinstance(source, str) else 0
            except UnicodeEncodeError as exc:
                raise PersistenceIntegrityError("Invalid plugin source integrity") from exc
            if (
                not isinstance(source, str)
                or not source.strip()
                or source_size > cls.MAX_PLUGIN_SOURCE_BYTES
                or not isinstance(source_hash, str)
                or not re.fullmatch(r"[a-f0-9]{64}", source_hash)
                or hashlib.sha256(source.encode("utf-8")).hexdigest() != source_hash
            ):
                raise PersistenceIntegrityError("Invalid plugin source integrity")
        elif source_hash is not None or enabled:
            raise PersistenceIntegrityError("Executable plugin source is missing")
        return record

    def list_plugins(self) -> dict:
        document = self._read()
        plugins = []
        for plugin_id in sorted(document["plugins"]):
            record = document["plugins"][plugin_id]
            plugins.append({
                "plugin_id": plugin_id,
                "name": record["manifest"]["name"],
                "version": record["manifest"]["version"],
                "api_version": record["manifest"]["api_version"],
                "description": record["manifest"]["description"],
                "capabilities": list(record["manifest"]["capabilities"]),
                "declared_permissions": list(record["manifest"]["permissions"]),
                "dependencies": list(record["manifest"]["dependencies"]),
                "approval_state": record["approval_state"],
                "granted_permissions": list(record["granted_permissions"]),
                "execution_enabled": bool(record.get("execution_enabled", False)),
                "execution": "enabled" if record.get("execution_enabled", False) else "disabled",
            })
        return {"success": True, "plugins": plugins, "count": len(plugins)}

    def register(self, manifest: dict, actor: str = "local", source_code: str | None = None) -> dict:
        if not isinstance(manifest, dict):
            raise PluginRegistryError("invalid_plugin_manifest")
        try:
            encoded = json.dumps(manifest, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise PluginRegistryError("invalid_plugin_manifest") from exc
        if len(encoded.encode("utf-8")) > self.MAX_MANIFEST_BYTES:
            raise PluginRegistryError("plugin_manifest_too_large")
        if (
            set(manifest) != self.MANIFEST_FIELDS
            or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1
        ):
            raise PluginRegistryError("invalid_plugin_manifest")
        if source_code is not None:
            try:
                source_size = len(source_code.encode("utf-8")) if isinstance(source_code, str) else 0
            except UnicodeEncodeError:
                raise PluginRegistryError("invalid_plugin_source")
            if not isinstance(source_code, str) or not source_code.strip() or source_size > self.MAX_PLUGIN_SOURCE_BYTES:
                raise PluginRegistryError("invalid_plugin_source")
            if not PluginExecutionProvider._validate_source(source_code):
                raise PluginRegistryError("plugin_source_policy_violation")
        plugin_id = manifest.get("plugin_id")
        candidate = {
            "manifest": deepcopy(manifest),
            "approval_state": "pending",
            "granted_permissions": [],
            "execution_enabled": False,
        }
        if source_code is not None:
            candidate["source_code"] = source_code
            candidate["source_sha256"] = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
        try:
            self._validate_plugin(plugin_id, candidate)
        except PersistenceIntegrityError as exc:
            raise PluginRegistryError("invalid_plugin_manifest") from exc

        def mutate(document: dict) -> dict:
            if not isinstance(plugin_id, str) or plugin_id in document["plugins"]:
                raise PluginRegistryError("plugin_already_registered")
            document["plugins"][plugin_id] = deepcopy(candidate)
            return {"plugin_id": plugin_id, "approval_state": "pending"}

        try:
            self.audit_log.append(
                event_type="plugin_lifecycle",
                action="plugin.register",
                outcome="pending",
                actor=actor,
                details={"plugin_id": str(plugin_id)},
            )
        except Exception as exc:
            raise PluginRegistryError("plugin_audit_unavailable") from exc
        result = self.store.update(mutate, default=self._empty_document())
        return {"success": True, **result}

    def set_approval(self, plugin_id: str, approval_state: str, actor: str = "local") -> dict:
        if approval_state not in self.APPROVAL_STATES:
            raise PluginRegistryError("invalid_plugin_approval_state")

        def mutate(document: dict) -> dict:
            record = document["plugins"].get(plugin_id)
            if not isinstance(record, dict):
                raise PluginRegistryError("plugin_not_found")
            previous = record["approval_state"]
            record["approval_state"] = approval_state
            if approval_state != "approved":
                record["granted_permissions"] = []
                record["execution_enabled"] = False
            self._validate_plugin(plugin_id, record)
            return {
                "plugin_id": plugin_id,
                "previous_state": previous,
                "approval_state": approval_state,
            }

        document = self._read()
        previous = document["plugins"].get(plugin_id, {}).get("approval_state")
        if previous is None:
            raise PluginRegistryError("plugin_not_found")
        try:
            self.audit_log.append(
                event_type="plugin_lifecycle",
                action="plugin.approval",
                outcome=approval_state,
                actor=actor,
                details={"plugin_id": plugin_id, "previous_state": previous,
                         "approval_state": approval_state},
            )
        except Exception as exc:
            raise PluginRegistryError("plugin_audit_unavailable") from exc
        result = self.store.update(mutate, default=self._empty_document())
        return {"success": True, **result}

    def set_execution_enabled(self, plugin_id: str, enabled: bool, actor: str = "local") -> dict:
        if not isinstance(enabled, bool):
            raise PluginRegistryError("invalid_plugin_execution_state")
        document = self._read()
        record = document["plugins"].get(plugin_id)
        if not isinstance(record, dict):
            raise PluginRegistryError("plugin_not_found")
        if enabled:
            if record["approval_state"] != "approved":
                raise PluginRegistryError("plugin_not_approved")
            if not record.get("source_code"):
                raise PluginRegistryError("plugin_source_missing")
            if not set(record["manifest"]["permissions"]).issubset(record["granted_permissions"]):
                raise PluginRegistryError("plugin_permissions_incomplete")
            try:
                status = self.execution_provider.status()
            except Exception:
                status = {"available": False}
            if not isinstance(status, dict) or status.get("available") is not True:
                try:
                    self.audit_log.append(
                        event_type="plugin_lifecycle",
                        action="plugin.execution_policy",
                        outcome="blocked",
                        actor=actor,
                        details={"plugin_id": plugin_id, "reason": "sandbox_unavailable"},
                    )
                except Exception as exc:
                    raise PluginRegistryError("plugin_audit_unavailable") from exc
                raise PluginRegistryError("plugin_sandbox_unavailable")
        previous = bool(record.get("execution_enabled", False))
        try:
            self.audit_log.append(
                event_type="plugin_lifecycle",
                action="plugin.execution_policy",
                outcome="enabled" if enabled else "disabled",
                actor=actor,
                details={"plugin_id": plugin_id, "previous_enabled": previous},
            )
        except Exception as exc:
            raise PluginRegistryError("plugin_audit_unavailable") from exc

        def mutate(current: dict) -> dict:
            target = current["plugins"].get(plugin_id)
            if not isinstance(target, dict):
                raise PluginRegistryError("plugin_not_found")
            if enabled and (
                target["approval_state"] != "approved"
                or not target.get("source_code")
                or not set(target["manifest"]["permissions"]).issubset(target["granted_permissions"])
            ):
                raise PluginRegistryError("plugin_execution_requirements_unmet")
            target["execution_enabled"] = enabled
            self._validate_plugin(plugin_id, target)
            return {"plugin_id": plugin_id, "execution_enabled": enabled}

        result = self.store.update(mutate, default=self._empty_document())
        return {"success": True, **result}

    def execute(
        self,
        plugin_id: str,
        input_data: dict,
        *,
        timeout_seconds: int = 5,
        actor: str = "local",
    ) -> dict:
        document = self._read()
        record = document["plugins"].get(plugin_id)
        if not isinstance(record, dict):
            raise PluginRegistryError("plugin_not_found")
        if record["approval_state"] != "approved":
            raise PluginRegistryError("plugin_not_approved")
        if not record.get("execution_enabled", False):
            raise PluginRegistryError("plugin_execution_disabled")
        if not record.get("source_code"):
            raise PluginRegistryError("plugin_source_missing")
        if not set(record["manifest"]["permissions"]).issubset(record["granted_permissions"]):
            raise PluginRegistryError("plugin_permissions_incomplete")
        try:
            self.audit_log.append(
                event_type="plugin_execution",
                action="plugin.execute",
                outcome="started",
                actor=actor,
                details={"plugin_id": plugin_id},
            )
        except Exception as exc:
            raise PluginRegistryError("plugin_audit_unavailable") from exc
        try:
            result = self.execution_provider.execute(
                record["source_code"],
                input_data,
                timeout_seconds=timeout_seconds,
            )
            outcome = "success" if result.get("success") is True else "failed"
        except Exception as exc:
            try:
                self.audit_log.append(
                    event_type="plugin_execution",
                    action="plugin.execute",
                    outcome="failed",
                    actor=actor,
                    details={"plugin_id": plugin_id},
                )
            except Exception as audit_exc:
                raise PluginRegistryError("plugin_audit_unavailable") from audit_exc
            raise PluginRegistryError("plugin_sandbox_execution_failed") from exc
        try:
            self.audit_log.append(
                event_type="plugin_execution",
                action="plugin.execute",
                outcome=outcome,
                actor=actor,
                details={"plugin_id": plugin_id, "result_code": result.get("code", "ok")},
            )
        except Exception as exc:
            raise PluginRegistryError("plugin_audit_unavailable") from exc
        return result

    def set_permission(self, plugin_id: str, permission: str, granted: bool, actor: str = "local") -> dict:
        if not isinstance(granted, bool):
            raise PluginRegistryError("invalid_plugin_permission")
        if not isinstance(permission, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,200}", permission):
            raise PluginRegistryError("invalid_plugin_permission")

        def mutate(document: dict) -> dict:
            record = document["plugins"].get(plugin_id)
            if not isinstance(record, dict):
                raise PluginRegistryError("plugin_not_found")
            if record["approval_state"] != "approved":
                raise PluginRegistryError("plugin_not_approved")
            manifest_permissions = set(record["manifest"]["permissions"])
            if permission not in manifest_permissions:
                raise PluginRegistryError("permission_not_declared")
            grants = set(record["granted_permissions"])
            if granted:
                grants.add(permission)
            else:
                grants.discard(permission)
            record["granted_permissions"] = sorted(grants)
            if not set(record["manifest"]["permissions"]).issubset(grants):
                record["execution_enabled"] = False
            self._validate_plugin(plugin_id, record)
            return {"plugin_id": plugin_id, "permission": permission, "granted": granted,
                    "granted_permissions": record["granted_permissions"],
                    "execution_enabled": bool(record.get("execution_enabled", False))}

        document = self._read()
        record = document["plugins"].get(plugin_id)
        if not isinstance(record, dict):
            raise PluginRegistryError("plugin_not_found")
        if record["approval_state"] != "approved":
            raise PluginRegistryError("plugin_not_approved")
        if permission not in set(record["manifest"]["permissions"]):
            raise PluginRegistryError("permission_not_declared")
        try:
            self.audit_log.append(
                event_type="plugin_lifecycle",
                action="plugin.permission",
                outcome="granted" if granted else "revoked",
                actor=actor,
                details={"plugin_id": plugin_id, "permission": permission},
            )
        except Exception as exc:
            raise PluginRegistryError("plugin_audit_unavailable") from exc
        result = self.store.update(mutate, default=self._empty_document())
        return {"success": True, **result}
