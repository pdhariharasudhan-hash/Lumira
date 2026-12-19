from fastapi.testclient import TestClient
from app.agents.agent_outcome_review_service import AgentOutcomeReviewService


def test_real_brain_and_two_local_workers_collaborate(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    tasks = [
        {"agent": "planner_agent", "task": "Plan the implementation steps for a Python FastAPI study notes project"},
        {"agent": "research_agent", "task": "Research local workspace documents"},
    ]
    response = TestClient(app).post("/agents/collaborate", json={"tasks": tasks})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True, body
    assert body["remaining_tasks"] == 0
    assert [x["agent"] for x in body["results"]] == [x["agent"] for x in tasks]
    ids = [x["result"]["outcome_review_id"] for x in body["results"]]
    review = AgentOutcomeReviewService().review()
    assert len(ids) == len(set(ids)) == 2
    assert {x["id"] for x in review["recent"]} == set(ids)
    assert all(x["assessment"] == "accepted" for x in review["recent"])

    from app.agents.agent_mailbox_service import AgentMailboxService
    handoff = body["results"][0]["handoff"]
    assert handoff["stored"] is True and handoff["executed"] is False
    messages = AgentMailboxService().inbox("research_agent")["messages"]
    receipt = next(x for x in messages if x["id"] == handoff["message_id"])
    assert receipt["origin"] == "dispatcher_receipt"
    assert receipt["sender"] == "planner_agent"
    assert ids[0] in receipt["content"]
