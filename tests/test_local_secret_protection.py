"""Synthetic credential markers only; never inspect real credentials."""
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.services.auth.local_auth_service import LocalAuthService
from app.services.security.security_audit_log_service import SecurityAuditLogService


def test_concurrent_auth_initialization_preserves_all_issued_tokens(tmp_path):
    path = tmp_path / "key.json"
    with ThreadPoolExecutor(max_workers=8) as pool:
        tokens = list(pool.map(lambda _: LocalAuthService(path).issue_local_token()["access_token"], range(24)))
    service = LocalAuthService(path)
    assert all(service.verify(token)["owner_id"] == "local" for token in tokens)
    assert len(set(tokens)) == 24
    raw = path.read_bytes()
    assert all(token.encode() not in raw for token in tokens)
    assert service.verify("invalid") is None
    assert path.read_bytes() == raw


def test_audit_redacts_synthetic_values_before_storage_and_public_read(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    service = SecurityAuditLogService()
    marker = "SYNTHETIC_AUDIT_FIXTURE_NOT_A_REAL_CREDENTIAL"
    service.append(event_type="test", action="review", outcome="allowed",
        details={"api_key": marker, "diagnostic": "password: " + marker,
                 "messages": ["Bearer " + marker]})
    assert marker.encode() not in service.store.path.read_bytes()
    assert service.verify_integrity()["valid"] is True
    client = TestClient(app)
    for url in ("/security/audit/events", "/security/audit/summary"):
        response = client.get(url)
        assert response.status_code == 200
        assert marker not in response.text


def test_corrupt_key_is_not_replaced(tmp_path):
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    import pytest
    path = tmp_path / "key.json"
    raw = '{"schema_version":true,"key":"invalid"}'
    path.write_text(raw, encoding="utf-8")
    service = LocalAuthService(path)
    with pytest.raises(PersistenceIntegrityError):
        service.issue_local_token()
    assert path.read_text(encoding="utf-8") == raw
