from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.routes import development
from app.services.autonomous_development.development_backlog_service import DevelopmentBacklogService
from app.services.autonomous_development.development_task_planner import DevelopmentTaskPlanner
from app.services.persistence.atomic_json_store import PersistenceIntegrityError


def _audit(*objectives: str) -> dict:
    return {
        "findings": [
            {
                "objective": objective,
                "category": "integration",
                "priority": 80 - index,
                "path": "app/services/example.py",
                "acceptance": "Add the verified behavior and a focused regression test.",
                "evidence": "Synthetic test finding.",
            }
            for index, objective in enumerate(objectives)
        ],
        "completion_ready": False,
        "completion_blockers": ["Behavioral verification remains required."],
    }


def test_planner_creates_a_new_program_after_the_previous_one_is_completed(tmp_path):
    backlog = DevelopmentBacklogService(tmp_path / "development_backlog.json")
    planner = DevelopmentTaskPlanner(backlog)

    first = planner.create_or_resume_program("Finish feature alpha", _audit("Implement alpha"))
    backlog.set_program_status(first["program_id"], "completed")

    second = planner.create_or_resume_program("Finish feature beta", _audit("Implement beta"))

    assert second["program_id"] != first["program_id"]
    assert second["goal"] == "Finish feature beta"
    assert second["tasks"][0]["objective"] == "Implement beta"


def test_planner_marks_empty_audit_program_completed(tmp_path):
    backlog = DevelopmentBacklogService(tmp_path / "development_backlog.json")
    planner = DevelopmentTaskPlanner(backlog)

    program = planner.create_or_resume_program("Check completed workspace", _audit())

    assert program["status"] == "completed"
    assert program["tasks"] == []
    assert backlog.active_program() is None


def test_backlog_rejects_cyclic_dependencies_without_persisting_program(tmp_path):
    backlog = DevelopmentBacklogService(tmp_path / "development_backlog.json")

    with pytest.raises(PersistenceIntegrityError, match="contain a cycle"):
        backlog.create_program(
            "Cyclic plan",
            [
                {"objective": "Task A", "dependencies": [1]},
                {"objective": "Task B", "dependencies": [0]},
            ],
            audit={},
        )

    assert backlog.list_programs() == []


def test_backlog_rejects_duplicate_and_self_referential_dependencies(tmp_path):
    backlog = DevelopmentBacklogService(tmp_path / "development_backlog.json")

    with pytest.raises(PersistenceIntegrityError, match="dependencies are invalid"):
        backlog.create_program(
            "Self dependency",
            [{"objective": "Task A", "dependencies": [0]}],
            audit={},
        )

    with pytest.raises(PersistenceIntegrityError, match="dependencies are invalid"):
        backlog.create_program(
            "Duplicate dependency",
            [
                {"objective": "Task A"},
                {"objective": "Task B", "dependencies": [0, 0]},
            ],
            audit={},
        )

    assert backlog.list_programs() == []


def test_next_ready_task_respects_dependencies_then_priority(tmp_path):
    backlog = DevelopmentBacklogService(tmp_path / "development_backlog.json")
    program = backlog.create_program(
        "Ordered plan",
        [
            {"objective": "Prerequisite", "priority": 10},
            {"objective": "Blocked high priority", "priority": 100, "dependencies": [0]},
            {"objective": "Independent low priority", "priority": 20},
        ],
        audit={},
    )

    ready = backlog.next_ready_task(program["program_id"])
    assert ready["objective"] == "Independent low priority"

    backlog.update_task(program["program_id"], ready["task_id"], status="completed")
    next_ready = backlog.next_ready_task(program["program_id"])
    assert next_ready["objective"] == "Prerequisite"


def test_status_reports_real_object_status_without_creating_backlog(tmp_path, monkeypatch):
    monkeypatch.setattr(development, "WORKSPACE_ROOT", tmp_path)
    monkeypatch.setattr(development, "MEMORY_ROOT", tmp_path / "memory")

    class FakeSandbox:
        def status(self):
            return SimpleNamespace(
                available=False,
                provider="windows_sandbox",
                reason="windows_sandbox_host_memory_low",
            )

    monkeypatch.setattr(development, "WindowsSandboxProvider", FakeSandbox)
    monkeypatch.setattr(
        development.ResourceBudgetService,
        "snapshot",
        lambda self: {"memory": {"available": True, "available_gib": 1.0}, "resource_pressure": "critical"},
    )

    result = development.development_status()

    assert result["success"] is True
    assert result["sandbox"] == {
        "available": False,
        "provider": "windows_sandbox",
        "reason": "windows_sandbox_host_memory_low",
    }
    assert result["execution_available"] is False
    assert "windows_sandbox_host_memory_low" in result["execution_blockers"]
    assert not (tmp_path / "memory" / "development_backlog.json").exists()


def test_audit_requires_confirmation_and_main_brain_authorization(monkeypatch):
    from app.routes.development import DevelopmentRequest

    with pytest.raises(HTTPException) as error:
        development.audit_development(
            DevelopmentRequest(goal="Review Lumira", confirmed=False)
        )
    assert error.value.status_code == 409

    monkeypatch.setattr(
        development,
        "_authorize_brain",
        lambda instruction, session_id: {"authorized": True},
    )

    class FakeAudit:
        def run(self):
            return {"file_count": 25, "findings": [], "completion_ready": False}

    monkeypatch.setattr(development, "_audit_stack", lambda: (None, FakeAudit()))
    result = development.audit_development(
        DevelopmentRequest(goal="Review Lumira", confirmed=True)
    )

    assert result["success"] is True
    assert result["audit"]["file_count"] == 25
    assert result["changes_applied"] is False
    assert result["commands_executed"] == 0


def test_plan_persists_queue_but_does_not_execute(tmp_path, monkeypatch):
    from app.routes.development import DevelopmentRequest

    backlog = DevelopmentBacklogService(tmp_path / "development_backlog.json")

    class FakeAudit:
        def run(self):
            return _audit("Connect the repository audit to the new development UI")

    monkeypatch.setattr(
        development,
        "_authorize_brain",
        lambda instruction, session_id: {"authorized": True},
    )
    monkeypatch.setattr(development, "_audit_stack", lambda: (backlog, FakeAudit()))

    result = development.create_development_plan(
        DevelopmentRequest(goal="Expose the development queue", confirmed=True)
    )

    assert result["success"] is True
    assert result["program"]["task_count"] == 1
    assert result["tasks"][0]["status"] == "planned"
    assert result["execution_started"] is False
    assert backlog.active_program()["program_id"] == result["program"]["program_id"]


def test_execute_next_is_blocked_before_permission_or_service_when_sandbox_is_unavailable(monkeypatch):
    from app.routes.development import ExecuteNextRequest

    class FakeSandbox:
        def status(self):
            return SimpleNamespace(
                available=False,
                provider="windows_sandbox",
                reason="windows_sandbox_host_memory_low",
            )

    monkeypatch.setattr(development, "WindowsSandboxProvider", FakeSandbox)
    monkeypatch.setattr(
        development,
        "_authorize_brain",
        lambda instruction, session_id: {"authorized": True},
    )
    monkeypatch.setattr(
        development,
        "_autonomy",
        lambda: pytest.fail("autonomy permission store must not be opened before Sandbox readiness"),
    )

    with pytest.raises(HTTPException) as error:
        development.execute_next_development_task(
            ExecuteNextRequest(program_id="p1", task_id="t1", confirmed=True)
        )

    assert error.value.status_code == 423
    assert error.value.detail["code"] == "windows_sandbox_host_memory_low"
    assert "No code was applied or executed" in error.value.detail["message"]
