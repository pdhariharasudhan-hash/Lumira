from fastapi.testclient import TestClient
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService, AUTONOMY_OPERATIONS


def test_explicit_revocation_persists_and_denies_future_autonomous_requests(tmp_path, monkeypatch):
    from app.main import app
    from app.routes import autonomy
    from app.services.brain.brain_agent_orchestrator import BrainAgentOrchestrator
    monkeypatch.chdir(tmp_path)
    service = AutonomyPermissionService()
    monkeypatch.setattr(autonomy, "service", service)
    # Disposable fixture only; no actual autonomous work is launched.
    for operation in AUTONOMY_OPERATIONS:
        service.set_permission(operation, True, "isolated test fixture")
    client = TestClient(app)
    assert all(item["enabled"] for item in client.get("/autonomy/permissions").json()["permissions"].values())
    result = client.post("/autonomy/permissions/revoke-all")
    assert result.status_code == 200 and result.json()["success"] is True
    reloaded = AutonomyPermissionService()
    assert all(not reloaded.authorize(op, autonomous=True)["allowed"] for op in AUTONOMY_OPERATIONS)
    assert all(not row["enabled"] for row in client.get("/autonomy/permissions").json()["permissions"].values())
    blocked = BrainAgentOrchestrator().execute("Research local workspace documents", autonomous=True)
    assert blocked["success"] is False and blocked["code"] == "autonomous_permission_required"
    assert {row["operation"] for row in reloaded.status()["recent_events"] if row["state"] == "permission_revoked"} == AUTONOMY_OPERATIONS


def test_corrupt_permission_state_is_not_overwritten(tmp_path, monkeypatch):
    from app.main import app
    from app.routes import autonomy
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    import pytest
    monkeypatch.chdir(tmp_path)
    service = AutonomyPermissionService()
    monkeypatch.setattr(autonomy, "service", service)
    raw = '{"schema_version":1,"permissions":{"code.execute":{"enabled":1}},"events":[]}'
    service.store.path.write_text(raw, encoding="utf-8")
    client = TestClient(app)
    assert client.get("/autonomy/permissions").status_code == 503
    assert client.post("/autonomy/permissions/revoke-all").status_code == 503
    with pytest.raises(PersistenceIntegrityError):
        service.authorize("code.execute", autonomous=True)
    assert service.store.path.read_text(encoding="utf-8") == raw
