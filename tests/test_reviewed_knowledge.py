from fastapi.testclient import TestClient
from app.services.memory.memory_service import MemoryService
from app.services.learning.learning_evolution_service import LearningEvolutionService


def test_actual_app_reviewed_knowledge_retrieval_and_revocation(tmp_path, monkeypatch):
    from app.main import app
    from app.routes import outcome_learning
    monkeypatch.chdir(tmp_path)
    memory = MemoryService(str(tmp_path / "memory.json"))
    service = LearningEvolutionService(tmp_path / "registry.json", memory_service=memory)
    monkeypatch.setattr(outcome_learning, "_evolution", service)
    experience = memory.record_experience("success", "Verified observation", "Review completed", verified=True)
    client = TestClient(app)
    payload = {"topic": "Study planning", "observation": "Use shorter study notes", "source": "Local experience", "source_experience_ids": [experience["experience_id"]]}
    record = client.post("/system/learning/knowledge", json=payload).json()["knowledge"]
    url = "/system/learning/knowledge/" + record["update_id"] + "/review"
    search = "/system/learning/knowledge/reviewed?q=study"
    assert client.get(search).json()["items"] == []
    assert client.post(url, json={"approved": True}).json()["knowledge"]["approved"] is True
    assert client.get(search).json()["items"][0]["update_id"] == record["update_id"]
    assert client.post(url, json={"approved": False}).json()["knowledge"]["approved"] is False
    assert client.get(search).json()["items"] == []
    assert client.post(url, json={"approved": True}).status_code == 200
    memory.evolve("experiences", experience["experience_id"], correction={"summary": "Corrected source"})
    assert client.get(search).json()["items"] == []
    assert client.post(url, json={"approved": True}).status_code == 422
    assert client.post(url, json={"approved": False}).status_code == 200
    unsupported = client.post("/system/learning/knowledge", json={"topic": "Study", "observation": "Unverified claim", "source": "User"}).json()["knowledge"]
    assert client.post("/system/learning/knowledge/" + unsupported["update_id"] + "/review", json={"approved": True}).status_code == 422
    assert client.get(search).json()["items"] == []
