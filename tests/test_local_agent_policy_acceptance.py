from fastapi.testclient import TestClient
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.work_items.work_item_service import WorkItemService

def test_workflow_revocation_blocks_next_task(tmp_path, monkeypatch):
    import app.routes.workflows as route
    from app.main import app
    monkeypatch.chdir(tmp_path)
    service = WorkItemService()
    workflow = service.create_workflow(category="operations", title="Study plan",
        request="Review study notes", tasks=["Review notes", "Summarize notes"])
    permission = AutonomyPermissionService()
    permission.set_permission("workflow.run", True, "test fixture")
    monkeypatch.setattr(route, "AutonomyPermissionService", lambda: permission)
    monkeypatch.setattr(route, "run_through_main_brain", lambda *a, **k: {
        "authorized": True, "brain_response": object(), "brain": {}})
    calls = []
    class Agent:
        def execute_after_brain(self, *a, **k):
            calls.append(1)
            permission.set_permission("workflow.run", False)
            return {"success": True, "agent": "planner_agent", "state": "completed", "result": "reviewed"}
    monkeypatch.setattr(route, "BrainAgentOrchestrator", Agent)
    client = TestClient(app)
    endpoint = "/workflows/" + workflow["workflow_id"] + "/run-ready"
    assert client.post(endpoint, json={"autonomous": "true"}).status_code == 422
    result = client.post(endpoint, json={"autonomous": True, "max_tasks": 2}).json()
    assert result["success"] is False, result
    assert result["stop_reason"] == "autonomous_permission_required"
    assert len(calls) == 1
    assert [task["status"] for task in service.get_workflow(workflow["workflow_id"])["tasks"]] == ["completed", "pending"]

def test_coordinator_corrupt_permission_store_fails_closed(tmp_path, monkeypatch):
    from app.services.brain.brain_execution_coordinator import BrainExecutionCoordinator
    monkeypatch.chdir(tmp_path)
    permission = AutonomyPermissionService()
    permission.store.path.write_text("{invalid", encoding="utf-8")
    class Router:
        def execute(self, *a, **k):
            raise AssertionError("blocked permission must never invoke router")
    result = BrainExecutionCoordinator(Router()).execute(capability="execute", payload={},
        ready_for_execution=True, autonomous=True, instruction="Create a read-only study plan")
    assert result["success"] is False
    assert result["code"] == "autonomous_permission_state_unavailable"
