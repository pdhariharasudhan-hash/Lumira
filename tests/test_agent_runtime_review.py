from fastapi.testclient import TestClient
from app.agents.agent_manager import AgentManager
from app.agents.agent_outcome_review_service import AgentOutcomeReviewService


def test_actual_agent_dispatch_records_bounded_runtime_evidence(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    task = "Research local workspace documents"
    response = client.post("/agents/dispatch", json={"task": task, "agent_name": "research_agent"}).json()
    assert response["success"] is True, response
    assert response["outcome_review_storage"] == "stored"
    manager = AgentManager()
    failed = manager.run("research_agent", " ")
    assert failed["success"] is False
    assert failed["outcome_review_storage"] == "stored"
    review = client.get("/agents/outcome-review").json()
    assert review["total"] == 2
    assert review["metrics"]["research_agent"] == {"attempts": 2, "accepted": 1, "not_accepted": 1}
    assert review["recommendations"] == [{"agent": "research_agent", "sample_count": 2, "acceptance_rate": .5, "recommendation": "review_nonaccepted_outcomes"}]
    assert review["policy_changed"] is False
    assert task.encode() not in AgentOutcomeReviewService().store.path.read_bytes()
    assert {item["id"] for item in review["recent"]} == {response["outcome_review_id"], failed["outcome_review_id"]}


def test_review_does_not_claim_missing_or_corrupt_evidence(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    assert client.get("/agents/outcome-review").json()["total"] == 0
    path = AgentOutcomeReviewService().store.path
    path.parent.mkdir(exist_ok=True)
    raw = '{"schema_version":1,"outcomes":[false]}'
    path.write_text(raw, encoding="utf-8")
    assert client.get("/agents/outcome-review").status_code == 503
    result = AgentManager().run("planner_agent", "")
    assert result["success"] is False and result["outcome_review_storage"] == "unavailable"
    assert path.read_text(encoding="utf-8") == raw
