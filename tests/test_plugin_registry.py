import hashlib
import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.persistence.atomic_json_store import PersistenceIntegrityError
from app.services.plugins.plugin_execution_provider import PluginExecutionProvider
from app.services.plugins.plugin_registry_service import PluginRegistryError, PluginRegistryService
from app.services.security.security_audit_log_service import SecurityAuditLogService
from app.services.workspace.container_sandbox_provider import SandboxStatus


def manifest(plugin_id: str = "lumira.test"):
    return {
        "schema_version": 1,
        "plugin_id": plugin_id,
        "name": "Lumira Test Plugin",
        "version": "1.0.0",
        "api_version": "1",
        "description": "Manifest-only test plugin.",
        "capabilities": ["core.test"],
        "permissions": ["memory.read"],
        "dependencies": [],
    }


def write_registry(path, approval="approved", grants=None):
    path.write_text(json.dumps({
        "schema_version": 1,
        "plugins": {
            "lumira.test": {
                "manifest": manifest(),
                "approval_state": approval,
                "granted_permissions": grants or [],
            }
        },
    }), encoding="utf-8")


def test_plugin_registry_lists_manifest_only_and_never_enables_execution(tmp_path):
    path = tmp_path / "registry.json"
    write_registry(path)

    result = PluginRegistryService(path, SecurityAuditLogService(tmp_path / "audit.json")).list_plugins()

    assert result["count"] == 1
    assert result["plugins"][0]["execution"] == "disabled"
    assert result["plugins"][0]["plugin_id"] == "lumira.test"


def test_plugin_registry_rejects_id_mismatch_permission_drift_and_corruption(tmp_path):
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "plugins": {
            "lumira.test": {
                "manifest": manifest("lumira.other"),
                "approval_state": "approved",
                "granted_permissions": [],
            }
        },
    }), encoding="utf-8")
    with pytest.raises(PersistenceIntegrityError, match="ID mismatch"):
        PluginRegistryService(path).list_plugins()

    write_registry(path, approval="approved", grants=["filesystem.write"])
    with pytest.raises(PersistenceIntegrityError, match="grant exceeds"):
        PluginRegistryService(path).list_plugins()

    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(PersistenceIntegrityError):
        PluginRegistryService(path).list_plugins()


def test_plugin_registry_rejects_malicious_permission_declarations(tmp_path):
    invalid = manifest()
    invalid["permissions"] = ["filesystem write"]
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "plugins": {
            "lumira.test": {
                "manifest": invalid,
                "approval_state": "pending",
                "granted_permissions": [],
            }
        },
    }), encoding="utf-8")

    with pytest.raises(PersistenceIntegrityError, match="permission declaration"):
        PluginRegistryService(path).list_plugins()


def test_plugin_registry_rejects_enabled_policy_without_all_grants(tmp_path):
    path = tmp_path / "registry.json"
    write_registry(path)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["plugins"]["lumira.test"]["execution_enabled"] = True
    document["plugins"]["lumira.test"]["source_code"] = "def run(data): return data"
    document["plugins"]["lumira.test"]["source_sha256"] = hashlib.sha256(
        b"def run(data): return data"
    ).hexdigest()
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(PersistenceIntegrityError, match="execution state"):
        PluginRegistryService(path).list_plugins()


def test_plugin_revocation_clears_grants_and_is_audited(tmp_path):
    path = tmp_path / "registry.json"
    audit_path = tmp_path / "audit.json"
    write_registry(path, grants=["memory.read"])
    audit = SecurityAuditLogService(audit_path)
    service = PluginRegistryService(path, audit)

    result = service.set_approval("lumira.test", "revoked", actor="owner")

    assert result["success"] is True
    assert json.loads(path.read_text(encoding="utf-8"))["plugins"]["lumira.test"]["granted_permissions"] == []
    events = audit.recent_events()
    assert events[-1]["event_type"] == "plugin_lifecycle"
    assert events[-1]["action"] == "plugin.approval"
    assert events[-1]["outcome"] == "revoked"
    assert audit.verify_integrity()["valid"] is True


def test_plugin_permission_changes_require_approval_and_manifest_declaration(tmp_path):
    path = tmp_path / "registry.json"
    write_registry(path)
    service = PluginRegistryService(path, SecurityAuditLogService(tmp_path / "audit.json"))

    granted = service.set_permission("lumira.test", "memory.read", True, actor="owner")
    assert granted["granted"] is True

    with pytest.raises(PluginRegistryError, match="permission_not_declared"):
        service.set_permission("lumira.test", "filesystem.write", True, actor="owner")

    service.set_approval("lumira.test", "pending", actor="owner")
    with pytest.raises(PluginRegistryError, match="plugin_not_approved"):
        service.set_permission("lumira.test", "memory.read", False, actor="owner")


def test_plugin_api_is_registered_and_fail_closed(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)

    listed = client.get("/plugins")
    assert listed.status_code == 200
    assert listed.json()["plugins"] == []

    unknown = client.post(
        "/plugins/lumira.missing/approval",
        json={"approval_state": "approved"},
    )
    assert unknown.status_code == 404


def test_plugin_register_defaults_pending_and_does_not_execute(tmp_path):
    path = tmp_path / "registry.json"
    audit_path = tmp_path / "audit.json"
    service = PluginRegistryService(path, SecurityAuditLogService(audit_path))

    result = service.register(manifest(), actor="owner")

    assert result["success"] is True
    assert result["approval_state"] == "pending"
    record = json.loads(path.read_text(encoding="utf-8"))["plugins"]["lumira.test"]
    assert record["approval_state"] == "pending"
    assert record["granted_permissions"] == []
    assert service.list_plugins()["plugins"][0]["execution"] == "disabled"


def test_plugin_registration_rejects_untrusted_import_policy(tmp_path):
    service = PluginRegistryService(
        tmp_path / "registry.json",
        SecurityAuditLogService(tmp_path / "audit.json"),
    )

    with pytest.raises(PluginRegistryError, match="plugin_source_policy_violation"):
        service.register(
            manifest(),
            actor="owner",
            source_code="import os\ndef run(data): return data",
        )

    assert service.list_plugins()["plugins"] == []


def test_plugin_registration_rejects_invalid_permission_declarations(tmp_path):
    service = PluginRegistryService(
        tmp_path / "registry.json",
        SecurityAuditLogService(tmp_path / "audit.json"),
    )
    invalid = manifest()
    invalid["permissions"] = ["filesystem write"]

    with pytest.raises(PluginRegistryError, match="invalid_plugin_manifest"):
        service.register(invalid, actor="owner")

    assert service.list_plugins()["plugins"] == []


def test_plugin_registration_is_blocked_when_audit_is_unavailable(tmp_path):
    path = tmp_path / "registry.json"

    class BrokenAudit:
        def append(self, **kwargs):
            raise OSError("audit unavailable")

    service = PluginRegistryService(path, BrokenAudit())

    with pytest.raises(PluginRegistryError, match="plugin_audit_unavailable"):
        service.register(manifest(), actor="owner")
    assert not path.exists()


class FakePluginSandbox:
    def __init__(self, available=True):
        self.available = available
        self.calls = []

    def status(self):
        return SandboxStatus(self.available, "windows_sandbox", "verified" if self.available else "unavailable")

    def run_plugin(self, source, input_data, **kwargs):
        self.calls.append((source, input_data, kwargs))
        return {"success": True, "result": {"answer": 42}}


def test_plugin_execution_provider_fails_closed_without_verified_sandbox():
    sandbox = FakePluginSandbox(available=False)
    provider = PluginExecutionProvider(sandbox)

    result = provider.execute("def run(data): return data", {})

    assert result["success"] is False
    assert result["code"] == "plugin_sandbox_unavailable"
    assert sandbox.calls == []


def test_plugin_execution_provider_rejects_imports_builtins_and_unbounded_requests():
    sandbox = FakePluginSandbox()
    provider = PluginExecutionProvider(sandbox)

    assert provider.execute("import os\ndef run(data): return data", {})["code"] == "plugin_source_policy_violation"
    assert provider.execute("def run(data): return open('secret')", {})["code"] == "plugin_source_policy_violation"
    assert provider.execute("def run(data): return data", {"x": "a" * 20_000})["code"] == "plugin_input_too_large"
    assert provider.execute("def run(data): return data", {}, timeout_seconds=11)["code"] == "plugin_timeout_out_of_bounds"
    assert sandbox.calls == []


def test_plugin_execution_provider_dispatches_only_bounded_source_and_json():
    sandbox = FakePluginSandbox()
    provider = PluginExecutionProvider(sandbox)
    source = "def run(data): return {'answer': data['value'] + 1}"

    result = provider.execute(source, {"value": 41}, timeout_seconds=3)

    assert result == {"success": True, "result": {"answer": 42}}
    sent_source, sent_input, options = sandbox.calls[0]
    assert sent_source == source
    assert json.loads(sent_input) == {"value": 41}
    assert options["timeout"] == 3
    assert options["max_output_bytes"] == provider.MAX_OUTPUT_BYTES
    assert "exec(" in options["runner"]


def test_plugin_execution_provider_rejects_resource_exhausting_output():
    class OversizedSandbox(FakePluginSandbox):
        def run_plugin(self, source, input_data, **kwargs):
            return {"success": True, "result": "x" * (kwargs["max_output_bytes"] + 1)}

    provider = PluginExecutionProvider(OversizedSandbox())

    result = provider.execute("def run(data): return data", {})

    assert result == {"success": False, "code": "plugin_output_too_large"}


def test_plugin_execution_provider_maps_sandbox_timeout():
    class TimeoutSandbox(FakePluginSandbox):
        def run_plugin(self, source, input_data, **kwargs):
            raise subprocess.TimeoutExpired("plugin", kwargs["timeout"])

    result = PluginExecutionProvider(TimeoutSandbox()).execute(
        "def run(data): return data",
        {},
    )

    assert result == {"success": False, "code": "plugin_execution_timeout"}


def test_plugin_execution_requires_separate_opt_in_and_permission_grants(tmp_path):
    path = tmp_path / "registry.json"
    audit = SecurityAuditLogService(tmp_path / "audit.json")
    sandbox = FakePluginSandbox()
    service = PluginRegistryService(
        path,
        audit,
        execution_provider=PluginExecutionProvider(sandbox),
    )
    source = "def run(data): return {'answer': data['value'] + 1}"
    service.register(manifest(), actor="owner", source_code=source)
    service.set_approval("lumira.test", "approved", actor="owner")

    assert service.list_plugins()["plugins"][0]["execution"] == "disabled"
    with pytest.raises(PluginRegistryError, match="plugin_execution_disabled"):
        service.execute("lumira.test", {"value": 41}, actor="owner")
    with pytest.raises(PluginRegistryError, match="plugin_permissions_incomplete"):
        service.set_execution_enabled("lumira.test", True, actor="owner")

    service.set_permission("lumira.test", "memory.read", True, actor="owner")
    service.set_execution_enabled("lumira.test", True, actor="owner")
    assert service.execute("lumira.test", {"value": 41}, actor="owner") == {
        "success": True,
        "result": {"answer": 42},
    }
    assert audit.verify_integrity()["valid"] is True
    assert [event["outcome"] for event in audit.recent_events()[-2:]] == ["started", "success"]


def test_plugin_execution_timeout_output_exhaustion_and_audit_failure(tmp_path):
    path = tmp_path / "registry.json"

    class FailedExecutionProvider:
        def status(self):
            return {"available": True, "provider": "windows_sandbox", "reason": "verified"}

        def execute(self, *args, **kwargs):
            return {"success": False, "code": "plugin_execution_timeout"}

    audit = SecurityAuditLogService(tmp_path / "audit.json")
    service = PluginRegistryService(path, audit, execution_provider=FailedExecutionProvider())
    service.register(manifest(), actor="owner", source_code="def run(data): return None")
    service.set_approval("lumira.test", "approved", actor="owner")
    service.set_permission("lumira.test", "memory.read", True, actor="owner")
    service.set_execution_enabled("lumira.test", True, actor="owner")

    result = service.execute("lumira.test", {}, actor="owner")
    assert result == {"success": False, "code": "plugin_execution_timeout"}
    assert audit.recent_events()[-1]["outcome"] == "failed"

    class BrokenAudit:
        def append(self, **kwargs):
            raise OSError("audit unavailable")

    blocked = PluginRegistryService(path, BrokenAudit(), execution_provider=FailedExecutionProvider())
    with pytest.raises(PluginRegistryError, match="plugin_audit_unavailable"):
        blocked.execute("lumira.test", {}, actor="owner")


def test_execution_policy_cannot_be_enabled_without_verified_sandbox(tmp_path):
    path = tmp_path / "registry.json"
    audit = SecurityAuditLogService(tmp_path / "audit.json")
    provider = PluginExecutionProvider(FakePluginSandbox(available=False))
    service = PluginRegistryService(path, audit, execution_provider=provider)
    service.register(manifest(), actor="owner", source_code="def run(data): return data")
    service.set_approval("lumira.test", "approved", actor="owner")
    service.set_permission("lumira.test", "memory.read", True, actor="owner")

    with pytest.raises(PluginRegistryError, match="plugin_sandbox_unavailable"):
        service.set_execution_enabled("lumira.test", True, actor="owner")

    assert service.list_plugins()["plugins"][0]["execution"] == "disabled"
    assert audit.recent_events()[-1]["outcome"] == "blocked"


def test_approval_and_revocation_never_leave_execution_enabled(tmp_path):
    path = tmp_path / "registry.json"
    service = PluginRegistryService(
        path,
        SecurityAuditLogService(tmp_path / "audit.json"),
        execution_provider=PluginExecutionProvider(FakePluginSandbox()),
    )
    service.register(manifest(), actor="owner", source_code="def run(data): return data")
    service.set_approval("lumira.test", "approved", actor="owner")
    service.set_permission("lumira.test", "memory.read", True, actor="owner")
    service.set_execution_enabled("lumira.test", True, actor="owner")

    service.set_approval("lumira.test", "revoked", actor="owner")

    plugin = service.list_plugins()["plugins"][0]
    assert plugin["execution_enabled"] is False
    assert plugin["granted_permissions"] == []


def test_revoking_required_permission_disables_execution_policy(tmp_path):
    path = tmp_path / "registry.json"
    service = PluginRegistryService(
        path,
        SecurityAuditLogService(tmp_path / "audit.json"),
        execution_provider=PluginExecutionProvider(FakePluginSandbox()),
    )
    service.register(manifest(), actor="owner", source_code="def run(data): return data")
    service.set_approval("lumira.test", "approved", actor="owner")
    service.set_permission("lumira.test", "memory.read", True, actor="owner")
    service.set_execution_enabled("lumira.test", True, actor="owner")

    result = service.set_permission("lumira.test", "memory.read", False, actor="owner")

    assert result["execution_enabled"] is False
    with pytest.raises(PluginRegistryError, match="plugin_execution_disabled"):
        service.execute("lumira.test", {}, actor="owner")


def test_plugin_api_lifecycle_and_execution_contract(tmp_path, monkeypatch):
    service = PluginRegistryService(
        tmp_path / "registry.json",
        SecurityAuditLogService(tmp_path / "audit.json"),
        execution_provider=PluginExecutionProvider(FakePluginSandbox()),
    )
    monkeypatch.setattr("app.routes.plugins.PluginRegistryService", lambda: service)
    client = TestClient(app)
    request_manifest = manifest()
    request_manifest["source_code"] = "def run(data): return {'answer': data['value'] + 1}"

    registered = client.post("/plugins", json=request_manifest)
    assert registered.status_code == 200
    assert registered.json()["approval_state"] == "pending"

    approved = client.post(
        "/plugins/lumira.test/approval",
        json={"approval_state": "approved"},
    )
    assert approved.status_code == 200
    assert client.get("/plugins").json()["plugins"][0]["execution"] == "disabled"

    denied = client.post(
        "/plugins/lumira.test/execution-policy",
        json={"enabled": True},
    )
    assert denied.status_code == 409
    assert denied.json()["detail"] == "plugin_permissions_incomplete"

    granted = client.post(
        "/plugins/lumira.test/permissions",
        json={"permission": "memory.read", "granted": True},
    )
    assert granted.status_code == 200
    enabled = client.post(
        "/plugins/lumira.test/execution-policy",
        json={"enabled": True},
    )
    assert enabled.status_code == 200

    executed = client.post(
        "/plugins/lumira.test/execute",
        json={"input_data": {"value": 41}, "timeout_seconds": 3},
    )
    assert executed.status_code == 200
    assert executed.json() == {"success": True, "result": {"answer": 42}}

    invalid = client.post(
        "/plugins/lumira.test/execute",
        json={"input_data": {}, "timeout_seconds": 11},
    )
    assert invalid.status_code == 422
