from pathlib import Path
import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import app
from app.services.mediator.mediator_models import MediatorRequest
from app.services.mediator.mediator_service import MediatorService
from app.services.security.security_audit_log_service import SecurityAuditLogService


class MemoryAudit:
    def __init__(self):
        self.events = []

    def append(self, **event):
        record = {"event_id": f"event-{len(self.events) + 1}", **event}
        self.events.append(record)
        return record


def make_request(scope, operation="evidence_review"):
    return MediatorRequest.model_validate({
        "request_id": "test-request",
        "operation": operation,
        "target": "W02",
        "evidence_scope": scope,
    })


def test_request_rejects_unknown_fields_and_path_traversal():
    with pytest.raises(ValidationError):
        MediatorRequest.model_validate({
            "request_id": "bad",
            "operation": "inventory_read",
            "target": "W02",
            "unexpected": True,
        })
    with pytest.raises(ValidationError):
        make_request(["../../secrets.txt"])


def test_request_budget_is_hard_bounded():
    with pytest.raises(ValidationError):
        MediatorRequest.model_validate({
            "request_id": "bad",
            "operation": "inventory_read",
            "target": "W02",
            "budget": {"max_files": 21},
        })


def test_service_reads_only_allowlisted_files_and_audits(tmp_path: Path):
    target = tmp_path / "workflows" / "n8n" / "matrix.md"
    target.parent.mkdir(parents=True)
    target.write_text("# W02 evidence\n", encoding="utf-8")
    (tmp_path / "secrets.txt").write_text("secret", encoding="utf-8")
    audit = MemoryAudit()
    service = MediatorService(repository_root=tmp_path, audit_log=audit)

    result = service.handle(
        make_request(["workflows/n8n/matrix.md"]),
        actor="owner",
    )
    assert result.status == "completed"
    assert result.result["files_inspected"] == 1
    assert len(result.evidence) == 2
    assert len(audit.events) == 2
    assert result.audit_reference == "event-2"

    denied = service.handle(make_request(["secrets.txt"]), actor="owner")
    assert denied.status == "rejected"
    assert "evidence_path_outside_allowlist" in denied.blockers


def test_audit_failure_blocks_execution(tmp_path: Path):
    target = tmp_path / "workflows" / "n8n" / "matrix.md"
    target.parent.mkdir(parents=True)
    target.write_text("# W02\n", encoding="utf-8")

    class BrokenAudit:
        def append(self, **kwargs):
            raise OSError("audit unavailable")

    service = MediatorService(repository_root=tmp_path, audit_log=BrokenAudit())
    result = service.handle(
        make_request(["workflows/n8n/matrix.md"]),
        actor="owner",
    )
    assert result.status == "blocked"
    assert "security_audit_unavailable" in result.blockers


def test_w02_reconciliation_is_bounded_and_never_claims_runtime_acceptance():
    from app.services.mediator.w02_reconciliation_service import W02ReconciliationService

    repository_root = Path(__file__).resolve().parents[1]
    request = MediatorRequest.model_validate({
        "request_id": "w02-reconciliation-test",
        "operation": "reconcile",
        "target": "W02",
    })
    result, evidence = W02ReconciliationService(repository_root).reconcile(request)

    assert result["requirements_total"] == 63
    assert result["domains_in_matrix"] == 30
    assert result["source_files_inspected"] <= 20
    assert len(evidence) <= 20
    assert "runtime_verification_not_performed" in result["blockers"]
    assert "owner_acceptance_pending" in result["blockers"]
    assert all(item["evidence_status"] not in {"VERIFIED", "ACCEPTED"} for item in result["requirements"])


def test_mediator_reconcile_operation_is_audited_and_uses_fixed_baseline():
    repository_root = Path(__file__).resolve().parents[1]
    audit = MemoryAudit()
    service = MediatorService(repository_root=repository_root, audit_log=audit)
    request = MediatorRequest.model_validate({
        "request_id": "w02-mediated-reconcile",
        "operation": "reconcile",
        "target": "W02",
    })

    result = service.handle(request, actor="owner")

    assert result.status == "completed"
    assert result.result["workflow"] == "W02"
    assert result.result["requirements_total"] == 63
    assert len(audit.events) == 2
    assert result.audit_reference == "event-2"


def test_w02_source_map_rejects_traversal_and_outside_roots(tmp_path: Path):
    from app.services.mediator.w02_reconciliation_service import W02ReconciliationService

    service = W02ReconciliationService(tmp_path)
    assert service._safe_path("../../outside.txt") is None
    assert service._safe_path("app/../secrets.txt") is None
    assert service._safe_path("memory/project_memory.json") is None


def test_w02_reconciliation_obeys_short_deadline():
    from app.services.mediator.w02_reconciliation_service import W02ReconciliationService

    repository_root = Path(__file__).resolve().parents[1]
    request = MediatorRequest.model_validate({
        "request_id": "w02-deadline-test",
        "operation": "reconcile",
        "target": "W02",
        "budget": {"timeout_seconds": 0.000001},
    })
    with pytest.raises(TimeoutError, match="w02_source_scan_timeout"):
        W02ReconciliationService(repository_root).reconcile(request)


def test_mediator_api_requires_authentication_from_remote_clients(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    token = TestClient(app).post("/auth/local-token").json()["access_token"]

    async def request_remote():
        transport = httpx.ASGITransport(app=app, client=("198.51.100.42", 4321))
        async with httpx.AsyncClient(transport=transport, base_url="http://lumira") as client:
            missing = await client.post(
                "/mediator/w02/run",
                json={
                    "request_id": "remote-missing-auth",
                    "operation": "reconcile",
                    "target": "W02",
                },
            )
            invalid = await client.post(
                "/mediator/w02/run",
                json={
                    "request_id": "remote-invalid-auth",
                    "operation": "reconcile",
                    "target": "W02",
                },
                headers={"Authorization": "Bearer invalid.token.value"},
            )
            authorized = await client.post(
                "/mediator/w02/run",
                json={
                    "request_id": "remote-authorized",
                    "operation": "reconcile",
                    "target": "W02",
                },
                headers={"Authorization": f"Bearer {token}"},
            )
            return missing, invalid, authorized

    missing, invalid, authorized = asyncio.run(request_remote())

    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert authorized.status_code == 200
    assert authorized.json()["status"] == "completed"
    assert authorized.json()["audit_reference"]


def test_mediator_loopback_api_persists_authenticated_owner_audit(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)

    response = client.post(
        "/mediator/w02/run",
        json={
            "request_id": "loopback-w02-run",
            "operation": "reconcile",
            "target": "W02",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["result"]["workflow"] == "W02"

    audit_path = tmp_path / "memory" / "security_audit_log.json"
    assert audit_path.is_file()
    audit = SecurityAuditLogService(audit_path)
    integrity = audit.verify_integrity()
    recent = audit.recent_events(limit=10)

    assert integrity["valid"] is True
    assert integrity["event_count"] >= 2
    assert any(
        event["event_type"] == "mediator_request"
        and event["action"] == "mediator.w02"
        and event["actor"] == "local"
        for event in recent
    )
    assert any(
        event["event_type"] == "mediator_result"
        and event["outcome"] == "completed"
        and event["actor"] == "local"
        for event in recent
    )


def test_n8n_bridge_rejects_invalid_mediator_payloads():
    from tools.n8n_bridge import validate_mediator_payload

    valid = {
        "request_id": "w02-n8n-test",
        "operation": "reconcile",
        "target": "W02",
        "evidence_scope": [],
        "budget": {
            "max_files": 20,
            "max_file_bytes": 131072,
            "timeout_seconds": 5,
        },
    }
    assert validate_mediator_payload(valid) == valid

    invalid_payloads = [
        {**valid, "unexpected": True},
        {**valid, "operation": "inventory_read"},
        {**valid, "target": "R01"},
        {**valid, "evidence_scope": ["app/main.py"]},
        {**valid, "budget": {"timeout_seconds": 0}},
        {**valid, "budget": {"timeout_seconds": 6}},
        {**valid, "budget": {"max_files": True}},
        {**valid, "budget": {"max_file_bytes": 131073}},
    ]
    for payload in invalid_payloads:
        with pytest.raises(ValueError):
            validate_mediator_payload(payload)


def test_n8n_bridge_forwards_local_bearer_and_handles_success(monkeypatch):
    import tools.n8n_bridge as bridge

    calls = []

    class Response:
        def __init__(self, payload, status=200):
            self.payload = payload
            self.status = status

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, *_args):
            return json.dumps(self.payload).encode("utf-8")

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, request.headers, timeout))
        if request.full_url.endswith("/auth/local-token"):
            return Response({"access_token": "lumira-test-token"})
        return Response({
            "request_id": "w02-n8n-test",
            "status": "completed",
            "operation": "reconcile",
        })

    monkeypatch.setattr(bridge.urllib.request, "urlopen", fake_urlopen)

    status, payload = bridge.lumira_mediator_reconcile({
        "request_id": "w02-n8n-test",
        "operation": "reconcile",
        "target": "W02",
        "evidence_scope": [],
        "budget": {"timeout_seconds": 5},
    })

    assert status == 200
    assert payload["status"] == "completed"
    assert calls[1][0].endswith("/mediator/w02/run")
    assert "Bearer lumira-test-token" in calls[1][1].get("Authorization", "")


def test_n8n_bridge_handles_lumira_unavailable(monkeypatch):
    import tools.n8n_bridge as bridge
    import urllib.error

    def unavailable(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(bridge.urllib.request, "urlopen", unavailable)

    status, payload = bridge.lumira_mediator_reconcile({
        "request_id": "w02-n8n-unavailable",
        "operation": "reconcile",
        "target": "W02",
    })

    assert status == 503
    assert payload["error"] == "lumira_unavailable"


def test_n8n_bridge_handles_lumira_timeout(monkeypatch):
    import tools.n8n_bridge as bridge

    class BootstrapResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self, *_args):
            return json.dumps({"access_token": "lumira-test-token"}).encode("utf-8")

    def timed_out(request, *args, **kwargs):
        if request.full_url.endswith("/auth/local-token"):
            return BootstrapResponse()
        raise TimeoutError("deadline")

    monkeypatch.setattr(bridge.urllib.request, "urlopen", timed_out)

    status, payload = bridge.lumira_mediator_reconcile({
        "request_id": "w02-n8n-timeout",
        "operation": "reconcile",
        "target": "W02",
    })

    assert status == 504
    assert payload["error"] == "lumira_mediator_timeout"


def test_n8n_bridge_http_authorization_is_fail_closed(monkeypatch):
    import tools.n8n_bridge as bridge

    class Headers:
        def __init__(self, authorization):
            self.authorization = authorization

        def get(self, name, default=None):
            if name.lower() == "authorization":
                return self.authorization
            return default

    monkeypatch.setattr(bridge, "TOKEN", "w02-bridge-secret-0123456789")

    authorized = object.__new__(bridge.Handler)
    authorized.headers = Headers("Bearer w02-bridge-secret-0123456789")
    denied = object.__new__(bridge.Handler)
    denied.headers = Headers("Bearer wrong-secret")
    missing = object.__new__(bridge.Handler)
    missing.headers = Headers("")

    assert authorized.authorized() is True
    assert denied.authorized() is False
    assert missing.authorized() is False
