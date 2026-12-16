from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from app.agents.agent_mailbox_service import AgentMailboxService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError


MESSAGE = {"sender": "planner_agent", "recipient": "research_agent", "content": "Review local notes"}


def test_delivery_survives_reopen_and_acknowledgment(tmp_path):
    path = tmp_path / "mailbox.json"
    result = AgentMailboxService(path).deliver([MESSAGE])
    assert result["delivery_status"] == "stored_in_recipient_inbox"
    assert result["executed"] is False
    identifier = result["messages"][0]["id"]
    service = AgentMailboxService(path)
    assert service.inbox("planner_agent")["total"] == 0
    assert service.inbox("research_agent")["messages"][0]["id"] == identifier
    with pytest.raises(KeyError):
        service.acknowledge("planner_agent", identifier)
    first = service.acknowledge("research_agent", identifier)
    assert first["message"]["acknowledged_at"]
    assert service.acknowledge("research_agent", identifier) == first


def test_invalid_batch_and_capacity_preserve_existing_data(tmp_path, monkeypatch):
    service = AgentMailboxService(tmp_path / "mailbox.json")
    service.deliver([MESSAGE])
    original = service.store.path.read_bytes()
    assert service.deliver([MESSAGE, {**MESSAGE, "recipient": "unknown"}])["success"] is False
    monkeypatch.setattr(AgentMailboxService, "MAX_RECORDS", 1)
    with pytest.raises(ValueError):
        service.deliver([MESSAGE])
    assert service.store.path.read_bytes() == original


def test_concurrent_delivery_and_pagination(tmp_path):
    path = tmp_path / "mailbox.json"
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: AgentMailboxService(path).deliver([MESSAGE]), range(12)))
    assert len({r["messages"][0]["id"] for r in results}) == 12
    service = AgentMailboxService(path)
    assert service.inbox("research_agent")["total"] == 12
    assert len(service.inbox("research_agent", limit=5, offset=10)["messages"]) == 2


def test_http_mailbox_is_inert_and_fails_closed(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    def no_dispatch(*args, **kwargs):
        raise AssertionError("Mailbox must not dispatch agents")
    monkeypatch.setattr("app.agents.agent_manager.AgentManager.run", no_dispatch)
    client = TestClient(app)
    result = client.post("/agents/mailbox", json={"messages": [MESSAGE]}).json()
    assert result["executed"] is False
    identifier = result["messages"][0]["id"]
    assert client.get("/agents/mailbox/research_agent").json()["total"] == 1
    assert client.post(f"/agents/mailbox/planner_agent/{identifier}/acknowledge").status_code == 404
    assert client.post(f"/agents/mailbox/research_agent/{identifier}/acknowledge").json()["message"]["acknowledged_at"]
    assert client.get("/agents/mailbox/unknown").status_code == 422
    path = AgentMailboxService().store.path
    path.write_text('{"schema_version":1,"messages":[false]}', encoding="utf-8")
    assert client.get("/agents/mailbox/research_agent").status_code == 503
    assert client.post("/agents/mailbox", json={"messages": [MESSAGE]}).status_code == 503
    assert path.read_text(encoding="utf-8") == '{"schema_version":1,"messages":[false]}'
