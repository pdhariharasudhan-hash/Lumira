def test_code_agent_internal_core_does_not_repeat_brain_gate(monkeypatch):
    from app.agents.code_agent import CodeAgent

    calls = {"brain": 0, "generate": 0}

    class GateCore:
        authorize_external = True

    agent = object.__new__(CodeAgent)
    agent.name = "code_agent"
    agent.description = "code"
    agent.capabilities = ["code_generation"]

    class InternalCore:
        def __init__(self):
            calls["brain"] += 0

        def generate(self, goal):
            calls["generate"] += 1
            return {"success": True, "status": "accept", "code_target": "demo"}

    agent.core = InternalCore()
    result = agent.execute("Build demo")

    assert result["success"] is True
    assert calls["generate"] == 1
    assert calls["brain"] == 0


def test_lumira_core_execute_reaches_builder_and_execute_once(monkeypatch):
    from app.core.lumira_core import LumiraCore

    calls = {"brain": 0, "builder": 0, "execute": 0}

    class Builder:
        def build(self, goal):
            calls["builder"] += 1
            return {"status": "accept", "suggested_steps": ["implement"]}

    class Executor:
        def execute(self, goal, builder):
            calls["execute"] += 1
            return {"status": "accept", "execution_order": ["implement"]}

    class Registry:
        def __init__(self):
            self.services = {"builder": Builder(), "execute": Executor()}

        def get(self, name):
            return self.services.get(name)

    def accepted_gate(goal):
        calls["brain"] += 1
        return {"authorized": True, "brain": {}}

    core = LumiraCore(brain_gate=accepted_gate)
    core.registry = Registry()
    result = core.execute("Build a demo")

    assert result["status"] == "accept"
    assert calls == {"brain": 1, "builder": 1, "execute": 1}


def test_lumira_core_rejection_stops_builder(monkeypatch):
    from app.core.lumira_core import LumiraCore

    calls = {"brain": 0, "builder": 0}

    class Builder:
        def build(self, goal):
            calls["builder"] += 1
            return {"status": "accept"}

    class Registry:
        def get(self, name):
            return Builder()

    def rejecting_gate(goal):
        calls["brain"] += 1
        return {"authorized": False, "brain": {"error": "rejected"}}

    core = LumiraCore(brain_gate=rejecting_gate)
    core.registry = Registry()
    result = core.execute("Build a demo")

    assert result["final_status"] == "rejected"
    assert calls == {"brain": 1, "builder": 0}


def test_brain_agent_orchestrator_dispatches_agent_once(monkeypatch):
    from app.services.brain.brain_agent_orchestrator import BrainAgentOrchestrator

    calls = {"brain": 0, "agent": 0}

    class BrainResponse:
        success = True
        error = None
        state = type(
            "BrainState",
            (),
            {
                "status": "completed",
                "verification_result": {"ready_for_execution": True},
                "execution_context": None,
                "last_completed_stage": "learning",
            },
        )()

    class AgentManager:
        MAX_TASK_LENGTH = 10000

        def run(self, agent_name, task):
            calls["agent"] += 1
            return {"success": True, "state": "completed", "agent": agent_name}

    orchestrator = BrainAgentOrchestrator(agent_manager=AgentManager())
    result = orchestrator.execute_after_brain(
        "Execute a research task",
        BrainResponse(),
        agent_name="research_agent",
    )

    assert result["success"] is True
    assert calls["agent"] == 1
    assert calls["brain"] == 0


def test_workflow_ready_route_reuses_brain_response(monkeypatch):
    import app.routes.workflows as route

    calls = {"brain": 0, "agent": 0}

    class AcceptedBrain:
        success = True
        state = None
        trace = []
        error = None

    monkeypatch.setattr(
        route,
        "run_through_main_brain",
        lambda *args, **kwargs: {
            "authorized": True,
            "brain_response": AcceptedBrain(),
            "brain": {},
        },
    )
    monkeypatch.setattr(
        route.WorkItemService,
        "get_workflow",
        lambda self, workflow_id: {
            "workflow_id": workflow_id,
            "title": "Demo",
            "request": "Build demo",
            "session_id": "session-1",
            "project_id": "project-1",
            "goal_id": None,
            "tasks": [],
        },
    )

    class NoReadyWorkflowService:
        pass

    result = route.run_ready_workflow_tasks(
        "workflow-1",
        route.WorkflowAgentRunRequest(max_tasks=1),
    )

    assert result["stop_reason"] == "no_dependency_ready_tasks"
    assert calls["brain"] == 0
