from pathlib import Path

import pytest
from pydantic import ValidationError

from app.services.mediator.mediator_models import MediatorRequest
from app.services.mediator.mediator_service import MediatorService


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
