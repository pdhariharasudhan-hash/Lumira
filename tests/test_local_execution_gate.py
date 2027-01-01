from collections import deque

import pytest

from app.services.resources.local_execution_gate import LocalExecutionGate
from app.services.resources.resource_budget_service import ResourceBudgetService


@pytest.fixture(autouse=True)
def reset_local_execution_gate():
    with LocalExecutionGate._lock:
        assert not LocalExecutionGate._active
        LocalExecutionGate._events = deque(maxlen=200)
    yield
    with LocalExecutionGate._lock:
        assert not LocalExecutionGate._active


def set_guidance(monkeypatch, *, pressure="normal", capacity=1):
    monkeypatch.setattr(
        ResourceBudgetService,
        "execution_guidance",
        lambda self: {
            "resource_pressure": pressure,
            "max_concurrent_agents": capacity,
        },
    )


def test_low_memory_profile_admits_one_shared_local_worker(monkeypatch):
    set_guidance(monkeypatch, pressure="normal", capacity=1)

    first = LocalExecutionGate.acquire("agent.dispatch")
    second = LocalExecutionGate.acquire("workflow.stage")

    assert first["allowed"] is True
    assert first["capacity"] == 1
    assert second["allowed"] is False
    assert second["code"] == "local_execution_capacity_reached"
    assert second["active"] == 1
    assert second["capacity"] == 1

    assert LocalExecutionGate.release(first["token"]) is True
    assert LocalExecutionGate.release(first["token"]) is False


def test_standard_normal_profile_allows_at_most_two_shared_workers(monkeypatch):
    set_guidance(monkeypatch, pressure="normal", capacity=2)

    first = LocalExecutionGate.acquire("agent.dispatch")
    second = LocalExecutionGate.acquire("workflow.stage")
    third = LocalExecutionGate.acquire("workflow.stage")

    assert first["allowed"] is True
    assert second["allowed"] is True
    assert third["allowed"] is False
    assert third["active"] == 2
    assert third["capacity"] == 2

    assert LocalExecutionGate.release(first["token"]) is True
    assert LocalExecutionGate.release(second["token"]) is True


@pytest.mark.parametrize("pressure", ["constrained", "critical", "unknown"])
def test_unverified_or_high_memory_pressure_fails_closed_to_one_slot(monkeypatch, pressure):
    set_guidance(monkeypatch, pressure=pressure, capacity=2)

    first = LocalExecutionGate.acquire("workflow.stage")
    second = LocalExecutionGate.acquire("agent.dispatch")

    assert first["allowed"] is True
    assert first["capacity"] == 1
    assert second["allowed"] is False
    assert second["capacity"] == 1
    assert LocalExecutionGate.release(first["token"]) is True


def test_resource_telemetry_exception_uses_one_slot(monkeypatch):
    def unavailable(self):
        raise OSError("private telemetry failure")

    monkeypatch.setattr(ResourceBudgetService, "execution_guidance", unavailable)

    result = LocalExecutionGate.acquire("agent.dispatch")

    assert result["allowed"] is True
    assert result["capacity"] == 1
    assert result["resource_pressure"] == "unknown"
    assert result["policy_source"] == "resource_guidance_unavailable"
    assert LocalExecutionGate.release(result["token"]) is True


def test_gate_rejects_invalid_operation_and_unknown_release_token(monkeypatch):
    set_guidance(monkeypatch)

    assert LocalExecutionGate.acquire(" " )["code"] == "invalid_execution_operation"
    assert LocalExecutionGate.release("not-a-token") is False
    assert LocalExecutionGate.release(None) is False


def test_gate_status_exposes_only_runtime_metadata(monkeypatch):
    set_guidance(monkeypatch, pressure="normal", capacity=1)
    admission = LocalExecutionGate.acquire("workflow.stage")

    status = LocalExecutionGate.status()

    assert status["active"] == 1
    assert status["max_concurrent"] == 1
    assert status["active_operations"][0]["operation"] == "workflow.stage"
    assert status["active_operations"][0]["quarantined"] is False
    assert "prompt" not in str(status).casefold()
    assert "secret" not in str(status).casefold()

    assert LocalExecutionGate.release(admission["token"]) is True


def test_agent_and_workflow_workers_share_the_same_low_memory_slot(monkeypatch):
    from app.agents.agent_manager import AgentManager
    from app.agents.workflow_engine import WorkflowEngine

    set_guidance(monkeypatch, pressure="normal", capacity=1)
    active = LocalExecutionGate.acquire("workflow.stage")
    assert active["allowed"] is True

    class Registry:
        def get(self, name):
            return object()

    manager = AgentManager.__new__(AgentManager)
    manager.registry = Registry()
    agent_result = manager._run("test_agent", "run bounded work")

    engine = WorkflowEngine.__new__(WorkflowEngine)
    engine.isolated = True
    workflow_result = engine._execute_stage("busy-run", "search", "goal", {})

    assert agent_result["state"] == "deferred"
    assert agent_result["code"] == "agent_capacity_reached"
    assert workflow_result["success"] is False
    assert workflow_result["code"] == "capability_capacity_reached"
    assert LocalExecutionGate.status()["active"] == 1

    assert LocalExecutionGate.release(active["token"]) is True


def test_runtime_resource_endpoint_reports_local_execution_gate(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app

    set_guidance(monkeypatch, pressure="normal", capacity=1)
    monkeypatch.chdir(tmp_path)

    response = TestClient(app).get("/resources/runtime")

    assert response.status_code == 200
    gate = response.json()["local_execution"]
    assert gate["active"] == 0
    assert gate["max_concurrent"] == 1
    assert gate["resource_pressure"] == "normal"
    assert gate["policy_source"] == "resource_policy"


def test_unconfirmed_worker_cleanup_quarantines_slot_until_restart(monkeypatch):
    set_guidance(monkeypatch, pressure="normal", capacity=2)
    admission = LocalExecutionGate.acquire("agent.dispatch")
    token = admission["token"]
    try:
        assert LocalExecutionGate.quarantine(token) is True
        assert LocalExecutionGate.release(token) is False

        status = LocalExecutionGate.status()
        assert status["active"] == 1
        assert status["active_operations"][0]["quarantined"] is True
        assert status["active_operations"][0]["quarantine_reason"] == "worker_exit_unconfirmed"

        next_admission = LocalExecutionGate.acquire("workflow.stage")
        assert next_admission["allowed"] is True
        assert LocalExecutionGate.release(next_admission["token"]) is True

        set_guidance(monkeypatch, pressure="normal", capacity=1)
        blocked = LocalExecutionGate.acquire("workflow.stage")
        assert blocked["allowed"] is False
        assert blocked["active"] == 1
    finally:
        with LocalExecutionGate._lock:
            LocalExecutionGate._active.pop(token, None)
