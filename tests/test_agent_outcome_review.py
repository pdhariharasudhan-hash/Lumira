from fastapi.testclient import TestClient
from app.agents.agent_outcome_review_service import AgentOutcomeReviewService
from app.agents.agent_manager import AgentManager


def test_actual_local_dispatch_records_review_without_prompt(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    manager = AgentManager(timeout_seconds=60)
    result = manager.run("planner_agent", "Plan a school study schedule")
    assert result["success"] is True, result.get("code")
    assert result["outcome_review_storage"] == "stored"
    rejected = manager.run("planner_agent", " ")
    assert rejected["success"] is False
    client = TestClient(app)
    review = client.get("/agents/outcome-review").json()
    assert review["total"] == 2 and review["policy_changed"] is False
    assert review["metrics"]["planner_agent"] == {"attempts": 2, "accepted": 1, "not_accepted": 1}
    assert review["recommendations"][0]["recommendation"] == "review_nonaccepted_outcomes"
    assert result["outcome_review_id"] in {row["id"] for row in review["recent"]}
    assert "study schedule" not in AgentOutcomeReviewService().store.path.read_text(encoding="utf-8")
    assert AgentOutcomeReviewService().review()["metrics"] == review["metrics"]


def test_conflicting_outcomes_are_not_accepted(tmp_path):
    service = AgentOutcomeReviewService(tmp_path / "outcomes.json")
    service.record("planner_agent", {"success": True, "state": "completed", "final_status": "failed"})
    service.record("planner_agent", {"success": True, "state": "completed", "result": {"status": "running"}})
    service.record("planner_agent", {"success": True, "state": "completed"})
    review = service.review()
    assert review["metrics"]["planner_agent"]["accepted"] == 1
    assert review["recommendations"][0]["acceptance_rate"] == 0.333
    assert review["policy_changed"] is False


def test_corrupt_outcome_store_does_not_claim_review(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    service = AgentOutcomeReviewService()
    service.store.path.parent.mkdir(exist_ok=True)
    raw = '{"schema_version":1,"outcomes":[false]}'
    service.store.path.write_text(raw, encoding="utf-8")
    result = AgentManager().run("planner_agent", " ")
    assert result["success"] is False
    assert result["outcome_review_storage"] == "unavailable"
    assert TestClient(app).get("/agents/outcome-review").status_code == 503
    assert service.store.path.read_text(encoding="utf-8") == raw
