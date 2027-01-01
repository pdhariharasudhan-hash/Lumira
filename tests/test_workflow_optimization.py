from app.agents.workflow_engine import WorkflowEngine


def test_workflow_optimizer_orders_prerequisites_and_preserves_steps():
    result = WorkflowEngine.optimize_plan(["save_project", "code", "builder", "validate"])
    assert result["success"] is True
    assert result["steps"] == ["validate", "builder", "code", "save_project"]


def test_workflow_optimizer_rejects_duplicates_and_unknown_stages():
    assert WorkflowEngine.optimize_plan(["validate", "validate"])["code"] == "duplicate_stage"
    assert WorkflowEngine.optimize_plan(["validate", "unknown"])["code"] == "capability_unavailable"


def test_optimizer_reports_missing_dependencies_without_inserting_stages():
    result = WorkflowEngine.optimize_plan(["save_project", "code", "builder", "validate"])
    assert result["steps"] == ["validate", "builder", "code", "save_project"]
    assert result["reordered"] is True
    assert result["missing_prerequisites"] == {"code": ["execute"]}
    assert result["dependency_ready"] is False
    assert WorkflowEngine.optimize_plan(["search", "save_artifact"])["dependency_ready"] is True


def test_optimizer_orders_execution_before_code_and_persists_plan(tmp_path, monkeypatch):
    from app.services.workflow_recovery.run_recovery_service import RunRecoveryService

    monkeypatch.chdir(tmp_path)
    steps = ["save_project", "code", "execute", "builder", "validate"]
    class Planner:
        def execute(self, goal):
            return {"success": True, "steps": steps}
    class Router:
        def __init__(self):
            self.calls = []
        def execute_step(self, step, goal, context):
            self.calls.append(step)
            return {"success": True, "status": "accept"}
    router = Router()
    engine = WorkflowEngine(planner=Planner(), router=router, recovery=RunRecoveryService())
    result = engine.execute("Build a local test project")
    assert result["success"] is True
    expected = ["validate", "builder", "execute", "code", "save_project"]
    assert router.calls == expected
    stored = engine.inspect(result["run_id"])
    assert stored["plan"]["steps"] == expected
    assert stored["plan"]["optimization"]["reordered"] is True
    assert stored["plan"]["optimization"]["dependency_ready"] is True
    assert steps[0] == "save_project"


def test_workflow_preview_route_does_not_dispatch(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.chdir(tmp_path)
    def forbidden(*args, **kwargs):
        raise AssertionError("Preview must not execute a workflow")
    monkeypatch.setattr(WorkflowEngine, "execute", forbidden)
    client = TestClient(app)
    response = client.post("/runs/optimize-plan", json={"steps": ["code", "execute", "builder", "validate"]})
    assert response.status_code == 200
    assert response.json()["steps"] == ["validate", "builder", "execute", "code"]
    assert response.json()["mode"] == "preview_only"
    assert response.json()["dependency_ready"] is True
    assert client.post("/runs/optimize-plan", json={"steps": ["unknown"]}).json()["success"] is False


def test_real_stage_router_requires_accepted_upstream_results():
    from app.agents.workflow_step_router import WorkflowStepRouter
    router = WorkflowStepRouter.__new__(WorkflowStepRouter)
    assert router.execute_step("execute", "Test", {})["code"] == "missing_verified_builder"
    assert router.execute_step("code", "Test", {"execute": {"status": "refine"}})["code"] == "missing_verified_execution"


def test_optimized_local_search_and_artifact_run_persists_real_results(tmp_path, monkeypatch):
    import json
    from pathlib import Path
    from app.services.artifacts.artifact_manager_service import ArtifactManagerService

    monkeypatch.chdir(tmp_path)
    class LocalPlanner:
        def execute(self, goal):
            return {"success": True, "steps": ["save_artifact", "search"]}
    engine = WorkflowEngine(planner=LocalPlanner(), timeout_seconds=60)
    result = engine.execute("Search saved local workflow notes")
    assert result["success"] is True, result.get("failure", result.get("code"))
    assert result["plan"]["steps"] == ["search", "save_artifact"]
    record = result["context"]["save_artifact"]["artifact"]
    stored = ArtifactManagerService().get_artifact(record["artifact_id"])
    payload = json.loads(Path(stored["file"]).read_text(encoding="utf-8"))
    assert "search" in payload["completed_stages"]
    assert engine.inspect(result["run_id"])["status"] == "completed"


def test_optimized_search_run_passes_real_main_brain_route(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.workflow_recovery.run_recovery_service import RunRecoveryService

    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    response = client.post("/run", json={"input": "Search saved local notes"})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True, body.get("data", {}).get("code")
    result = body["data"]
    assert result["plan"]["steps"] == ["search"]
    assert result["plan"]["optimization"]["dependency_ready"] is True
    assert RunRecoveryService().get_run(result["run_id"])["status"] == "completed"
