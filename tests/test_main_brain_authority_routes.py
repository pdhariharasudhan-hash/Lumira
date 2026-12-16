from app.schemas.common import GenericInput
from app.routes.execute import ExecuteRequest
from app.routes.code import CodeRequest


def reject_authority(monkeypatch, route_module):
    monkeypatch.setattr(
        f"{route_module}.run_through_main_brain",
        lambda *args, **kwargs: {
            "authorized": False,
            "brain": {"state": {"current_stage": "verification"}, "error": "rejected"},
        },
    )


def test_builder_rejection_prevents_builder_service(monkeypatch):
    import app.routes.builder as route

    reject_authority(monkeypatch, "app.routes.builder")

    class UnexpectedBuilder:
        def build(self, *args, **kwargs):
            raise AssertionError("builder executed after Brain rejection")

    monkeypatch.setattr(route, "builder_service", UnexpectedBuilder())
    result = route.builder_endpoint(GenericInput(input="Build an API"))

    assert result["status"] == "blocked"
    assert result["data"]["result"]["final_status"] == "rejected"


def test_execute_rejection_prevents_execute_service(monkeypatch):
    import app.routes.execute as route

    reject_authority(monkeypatch, "app.routes.execute")

    class UnexpectedExecutor:
        def execute(self, *args, **kwargs):
            raise AssertionError("execute service ran after Brain rejection")

    monkeypatch.setattr(route, "execute_service", UnexpectedExecutor())
    result = route.execute_endpoint(
        ExecuteRequest(input="Plan work", builder={"status": "accept"})
    )

    assert result["status"] == "blocked"
    assert result["data"]["result"]["final_status"] == "rejected"


def test_code_rejection_prevents_code_generation(monkeypatch):
    import app.routes.code as route

    reject_authority(monkeypatch, "app.routes.code")

    class UnexpectedCoder:
        def generate(self, *args, **kwargs):
            raise AssertionError("code service ran after Brain rejection")

    monkeypatch.setattr(route, "code_service", UnexpectedCoder())
    result = route.code_endpoint(
        CodeRequest(
            input="Create a project",
            execute={"status": "accept", "execution_order": ["step"]},
        )
    )

    assert result["status"] == "blocked"
    assert result["data"]["result"]["final_status"] == "rejected"


def test_workflow_route_rejection_prevents_ready_tasks(monkeypatch):
    import app.routes.workflows as route

    reject_authority(monkeypatch, "app.routes.workflows")
    monkeypatch.setattr(
        route.WorkItemService,
        "get_workflow",
        lambda self, workflow_id: {
            "workflow_id": workflow_id,
            "session_id": "session-1",
            "project_id": "project-1",
        },
    )

    result = route.run_ready_workflow_tasks(
        "workflow-1",
        route.WorkflowAgentRunRequest(),
    )

    assert result["success"] is False
    assert result["final_status"] == "rejected"
    assert result["executed_count"] == 0


def test_run_route_accepts_missing_optional_session(monkeypatch):
    import app.routes.run as route

    def reject(message, **kwargs):
        assert kwargs["session_id"] is None
        return {"authorized": False, "brain": {"error": "rejected"}}

    monkeypatch.setattr(route, "run_through_main_brain", reject)
    result = route.run_pipeline(GenericInput(input="Build it"))

    assert result["data"]["final_status"] == "rejected"


def test_run_route_uses_one_main_brain_pass_before_workflow_execution(monkeypatch):
    import app.routes.run as route

    calls = {"brain": 0, "workflow": 0}

    def authorize(message, **kwargs):
        calls["brain"] += 1
        assert message == "Build a bounded feature"
        assert kwargs["session_id"] == "session-1"
        return {"authorized": True, "brain": {}}

    class Workflow:
        def execute(self, goal, session_id=None):
            calls["workflow"] += 1
            assert goal == "Build a bounded feature"
            assert session_id == "session-1"
            return {"success": True, "state": "completed"}

    monkeypatch.setattr(route, "run_through_main_brain", authorize)
    monkeypatch.setattr(route, "WorkflowEngine", Workflow)
    result = route.run_pipeline(GenericInput(
        input="Build a bounded feature",
        session_id="session-1",
    ))

    assert result["success"] is True
    assert calls == {"brain": 1, "workflow": 1}


def test_lumira_core_public_run_rejects_before_builder(monkeypatch):
    from app.core.lumira_core import LumiraCore

    calls = []

    class Registry:
        def get(self, name):
            calls.append(name)
            return object()

    def rejecting_gate(goal):
        calls.append(("brain", goal))
        return {"authorized": False, "brain": {"error": "rejected"}}

    core = LumiraCore(brain_gate=rejecting_gate)
    core.registry = Registry()
    result = core.run("Build an API")

    assert result["final_status"] == "rejected"
    assert calls == [("brain", "Build an API")]


def test_lumira_core_generate_validates_input_before_brain_authorization():
    from app.core.lumira_core import LumiraCore

    authorized_goals = []

    def authorize(goal):
        authorized_goals.append(goal)
        return {"authorized": True}

    core = LumiraCore(brain_gate=authorize)
    invalid_goals = ["  ", None, "x" * (core.MAX_GOAL_LENGTH + 1)]

    for goal in invalid_goals:
        result = core.generate(goal)
        assert result["error"]["code"] == "invalid_input"

    assert authorized_goals == []


def test_lumira_core_rejects_malformed_brain_authority_results():
    from app.core.lumira_core import LumiraCore

    class UnexpectedRegistry:
        def get(self, name):
            raise AssertionError("capability lookup ran without verified Brain authority")

    malformed_results = [None, {}, {"authorized": "true"}, {"authorized": 1}]
    for malformed in malformed_results:
        core = LumiraCore(brain_gate=lambda goal: malformed)
        core.registry = UnexpectedRegistry()

        result = core.run("Build an API")

        assert result["final_status"] == "rejected"


def test_shared_authority_preserves_success_context(monkeypatch):
    import app.services.brain.brain_authority as authority
    from app.services.brain.brain_response import BrainResponse
    from app.services.brain.brain_state import BrainState

    class AcceptedBrain:
        def execute(self, request):
            assert request.session_id == "session-42"
            assert request.project == "demo"
            assert request.workspace == "desktop"
            assert request.metadata["operation"] == "image.generate"
            assert request.metadata["require_execution_ready"] is True
            state = BrainState()
            state.status = "completed"
            state.verification_result = {"ready_for_execution": True}
            return BrainResponse(success=True, state=state)

    monkeypatch.setattr(authority, "BrainService", lambda: AcceptedBrain())

    result = authority.run_through_main_brain(
        "Generate a diagram",
        session_id="session-42",
        workspace="desktop",
        project_id="demo",
        metadata={"operation": "image.generate"},
    )

    assert result["authorized"] is True


def test_shared_authority_rejects_malformed_brain_responses(monkeypatch):
    import app.services.brain.brain_authority as authority
    from app.services.brain.brain_response import BrainResponse
    from app.services.brain.brain_state import BrainState

    malformed = [
        None,
        {"success": True},
        BrainResponse(success="true", state=BrainState()),
        BrainResponse(success=True),
    ]
    not_ready = BrainState()
    not_ready.status = "completed"
    not_ready.verification_result = {"ready_for_execution": "true"}
    malformed.append(BrainResponse(success=True, state=not_ready))
    for response in malformed:
        monkeypatch.setattr(
            authority,
            "BrainService",
            lambda response=response: type(
                "Service",
                (),
                {"execute": lambda self, request: response},
            )(),
        )
        result = authority.run_through_main_brain("perform a protected action")
        assert result["authorized"] is False
        assert result["brain"]["code"] == "main_brain_validation_failed"


def test_shared_authority_fails_closed_when_brain_raises(monkeypatch):
    import app.services.brain.brain_authority as authority

    class BrokenBrain:
        def execute(self, request):
            raise RuntimeError("private Brain internals")

    monkeypatch.setattr(authority, "BrainService", lambda: BrokenBrain())
    result = authority.run_through_main_brain("perform a protected action")

    assert result["authorized"] is False
    assert result["brain"]["code"] == "main_brain_unavailable"
    assert result["brain"]["error_type"] == "RuntimeError"
    assert "private Brain internals" not in str(result)
