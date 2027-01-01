from app.agents.agent_collaboration_service import AgentCollaborationService


class Manager:
    def __init__(self):
        self.calls = []

    def run(self, agent, task):
        self.calls.append((agent, task))
        return {"success": True, "state": "completed", "agent": agent}


def test_collaboration_is_structured_bounded_and_sequential():
    manager = Manager()
    service = AgentCollaborationService(manager)
    result = service.collaborate([
        {"agent": "planner_agent", "task": "Create a plan"},
        {"agent": "code_agent", "task": "Review the plan"},
    ])
    assert result["success"] is True
    assert manager.calls == [
        ("planner_agent", "Create a plan"),
        ("code_agent", "Review the plan"),
    ]


def test_collaboration_rejects_duplicate_tasks_and_evaluates_failures():
    service = AgentCollaborationService(Manager())
    duplicate = service.collaborate([
        {"agent": "planner_agent", "task": "same"},
        {"agent": "planner_agent", "task": "same"},
    ])
    assert duplicate["code"] == "duplicate_task"
    evaluation = service.evaluate([
        {"result": {"success": True}},
        {"result": {"success": False}},
    ])
    assert evaluation["success"] is False
    assert evaluation["accepted"] == 1
    assert evaluation["rejected"] == 1


def test_communication_validates_and_preserves_structured_messages():
    result = AgentCollaborationService(Manager()).communicate([
        {"sender": "planner_agent", "recipient": "code_agent", "content": "Use the approved plan."},
    ])
    assert result["success"] is True
    assert result["messages"][0]["content"] == "Use the approved plan."


def test_optimization_reports_outcomes_without_guessing_quality():
    result = AgentCollaborationService.optimize([
        {"agent": "planner_agent", "result": {"success": True}},
        {"agent": "planner_agent", "result": {"success": False}},
    ])
    assert result["success"] is True
    assert result["metrics"]["planner_agent"] == {"runs": 2, "successes": 1, "failures": 1}
    assert result["recommendations"][0]["recommendation"] == "investigate failures before increasing allocation"


def test_agent_collaboration_routes_integrate_with_the_real_service_boundary(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    calls = []

    def successful_run(self, agent_name, task):
        calls.append((agent_name, task))
        return {"success": True, "state": "completed", "agent": agent_name}

    monkeypatch.setattr("app.agents.agent_manager.AgentManager.run", successful_run)
    monkeypatch.setattr(
        "app.routes.agents.run_through_main_brain",
        lambda *args, **kwargs: {"authorized": True, "brain": {}},
    )
    client = TestClient(app)
    response = client.post(
        "/agents/collaborate",
        json={"tasks": [
            {"agent": "planner_agent", "task": "Create a bounded plan"},
            {"agent": "code_agent", "task": "Implement the approved plan"},
        ]},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["state"] == "completed"
    assert calls == [
        ("planner_agent", "Create a bounded plan"),
        ("code_agent", "Implement the approved plan"),
    ]

    def failing_run(self, agent_name, task):
        return {"success": False, "state": "failed", "agent": agent_name}

    monkeypatch.setattr("app.agents.agent_manager.AgentManager.run", failing_run)
    failed = client.post(
        "/agents/collaborate",
        json={"tasks": [
            {"agent": "planner_agent", "task": "Create a bounded plan"},
            {"agent": "code_agent", "task": "Implement the approved plan"},
        ]},
    )
    assert failed.status_code == 200
    assert failed.json()["success"] is False
    assert failed.json()["code"] == "agent_failed"
    assert len(failed.json()["results"]) == 1


def test_collaboration_rejects_brain_denial_before_agent_execution(monkeypatch):
    from fastapi import HTTPException
    import app.routes.agents as route

    calls = []
    monkeypatch.setattr(
        route,
        "run_through_main_brain",
        lambda *args, **kwargs: {"authorized": False, "brain": {"error": "rejected"}},
    )
    monkeypatch.setattr(
        route.AgentCollaborationService,
        "collaborate",
        lambda self, tasks: calls.append(tasks),
    )

    request = route.CollaborationRequest(tasks=[
        {"agent": "planner_agent", "task": "Create a bounded plan"},
    ])
    try:
        route.collaborate_agents(request)
    except HTTPException as error:
        assert error.status_code == 409
    else:
        raise AssertionError("collaboration should stop when Main Brain rejects")
    assert calls == []


def test_collaboration_validates_entire_batch_before_any_agent_runs():
    manager = Manager()
    service = AgentCollaborationService(manager)

    result = service.collaborate([
        {"agent": "planner_agent", "task": "valid task"},
        {"agent": "code_agent", "task": ""},
    ])

    assert result["success"] is False
    assert result["code"] == "invalid_task"
    assert manager.calls == []


def test_agent_communication_and_self_evaluation_routes_cover_success_and_failure():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    communicated = client.post(
        "/agents/communicate",
        json={"messages": [
            {"sender": "planner_agent", "recipient": "code_agent", "content": "Use the approved plan."}
        ]},
    )
    assert communicated.status_code == 200
    assert communicated.json()["success"] is True
    assert communicated.json()["messages"][0]["content"] == "Use the approved plan."

    invalid_message = client.post(
        "/agents/communicate",
        json={"messages": [
            {"sender": "planner_agent", "recipient": "code_agent", "content": ""}
        ]},
    )
    assert invalid_message.status_code == 200
    assert invalid_message.json()["success"] is False
    assert invalid_message.json()["code"] == "invalid_message"

    evaluated = client.post(
        "/agents/evaluate",
        json={"results": [
            {"agent": "planner_agent", "result": {"success": True}},
            {"agent": "code_agent", "result": {"success": False}},
        ]},
    )
    assert evaluated.status_code == 200
    assert evaluated.json()["success"] is False
    assert evaluated.json()["accepted"] == 1
    assert evaluated.json()["rejected"] == 1


def test_agent_optimization_route_returns_measured_outcomes():
    from fastapi.testclient import TestClient
    from app.main import app

    response = TestClient(app).post(
        "/agents/optimize",
        json={"results": [
            {"agent": "planner_agent", "result": {"success": True}},
            {"agent": "planner_agent", "result": {"success": False}},
        ]},
    )
    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["metrics"]["planner_agent"] == {
        "runs": 2, "successes": 1, "failures": 1
    }
    assert response.json()["recommendations"][0]["recommendation"] == (
        "investigate failures before increasing allocation"
    )


def test_collaboration_fails_closed_on_inconsistent_and_invalid_results():
    class BrokenManager(Manager):
        def __init__(self, result):
            super().__init__()
            self.result = result
        def run(self, agent, task):
            self.calls.append((agent, task))
            return self.result
    for value in (None, [], {"success": True, "state": "running"},
                  {"success": True, "status": "failed"}, {"success": "true"},
                  {"success": True, "result": float("nan")},
                  {"success": True, "result": "x" * 250001}):
        manager = BrokenManager(value)
        outcome = AgentCollaborationService(manager).collaborate([
            {"agent": "planner_agent", "task": "Create plan"},
            {"agent": "code_agent", "task": "Review plan"},
        ])
        assert outcome["success"] is False
        assert outcome["remaining_tasks"] == 1
        assert len(manager.calls) == 1


def test_collaboration_does_not_leak_exception_or_execute_remaining_tasks():
    class BrokenManager(Manager):
        def run(self, agent, task):
            self.calls.append((agent, task))
            raise RuntimeError("private error detail")
    manager = BrokenManager()
    result = AgentCollaborationService(manager).collaborate([
        {"agent": "planner_agent", "task": "Plan"},
        {"agent": "code_agent", "task": "Review"},
    ])
    assert result["success"] is False
    assert result["results"][0]["result"]["code"] == "agent_dispatch_failed"
    assert "private error detail" not in str(result)
    assert len(manager.calls) == 1


def test_agent_message_validation_is_not_delivery():
    service = AgentCollaborationService(Manager())
    message = {"sender": "planner_agent", "recipient": "code_agent", "content": "Review the plan"}
    assert service.communicate([message])["delivery_status"] == "validated_not_delivered"
    assert service.communicate([{**message, "recipient": "unknown"}])["code"] == "unknown_agent"
    assert service.communicate([{**message, "execute": True}])["success"] is False


def test_agent_outcome_analysis_is_bounded_and_advisory():
    service = AgentCollaborationService(Manager())
    report = {"agent": "planner_agent", "result": {"success": True, "state": "running"}}
    assert service.evaluate([report])["accepted"] == 0
    analysis = service.optimize([report])
    assert analysis["metrics"]["planner_agent"]["failures"] == 1
    assert analysis["policy_changed"] is False
    assert analysis["basis"] == "caller_supplied_outcomes_not_independently_verified"
    assert service.evaluate([report] * 9)["success"] is False
    assert service.optimize([{**report, "agent": "unknown"}])["success"] is False


def test_collaboration_authorizes_every_exact_task_before_dispatch(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    import app.routes.agents as route
    seen = []
    dispatched = []
    def authorize(message, **kwargs):
        seen.append(message)
        return {"authorized": len(seen) == 1, "brain": {}}
    monkeypatch.setattr(route, "run_through_main_brain", authorize)
    monkeypatch.setattr(route.AgentCollaborationService, "collaborate", lambda self, tasks: dispatched.append(tasks))
    tasks = [{"agent": "planner_agent", "task": "  Plan task  "}, {"agent": "code_agent", "task": "Review task"}]
    response = TestClient(app).post("/agents/collaborate", json={"tasks": tasks})
    assert response.status_code == 409
    assert response.json()["detail"]["task_index"] == 1
    assert seen == ["Plan task", "Review task"]
    assert dispatched == []


def test_research_and_search_plans_do_not_require_a_software_stack():
    from app.services.brain.brain_state import BrainState
    from app.services.constraints.constraint_module import ConstraintModule
    from app.services.decision.decision_models import DecisionState
    from app.services.planner.planner_module import PlannerModule
    for request, expected in (
        ("Research a reliable source", "authorize_provider"),
        ("Find information about saved notes", "retrieve_saved_knowledge"),
        ("Compare two research reports", "compare_evidence"),
        ("Search saved notes", "search"),
    ):
        state = ConstraintModule().execute(BrainState(user_input=request))
        assert state.constraints.missing_information == []
        state.decision = DecisionState(next_action="Proceed to planning.", selected_option="Research evidence")
        state = PlannerModule().execute(state)
        assert expected in state.planner.execution_steps
        assert not state.planner.blocked_tasks
        state.decision = DecisionState(next_action="Collect missing information.")
        state = PlannerModule().execute(state)
        assert state.planner.blocked_tasks
        assert state.planner.execution_steps == ["collect_missing_information"]
