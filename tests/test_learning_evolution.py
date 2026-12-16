from app.services.learning.learning_evolution_service import LearningEvolutionService


def test_learning_evolution_persists_approved_skill_and_knowledge_evidence(tmp_path):
    service = LearningEvolutionService(tmp_path / "learning.json")
    skill = service.register_skill("bounded planning", ["verified workflow run"], approved=True)
    knowledge = service.improve_knowledge(
        "workflow", "Dependency ordering is required", "verified workflow run", approved=True
    )
    assert skill["approved"] is True
    assert knowledge["approved"] is True


def test_learning_evolution_rejects_unapproved_or_duplicate_skill(tmp_path):
    service = LearningEvolutionService(tmp_path / "learning.json")
    service.register_skill("bounded planning", ["test evidence"])
    try:
        service.register_skill("bounded planning", ["new evidence"])
    except ValueError as exc:
        assert "already exists" in str(exc)
    else:
        raise AssertionError("duplicate skills must be rejected")
    assert service.improve_knowledge("topic", "observation", "source", approved=False)["approved"] is False


def test_registry_sources_are_revocable_and_approval_is_not_execution(tmp_path):
    import pytest
    from app.services.memory.memory_service import MemoryService

    memory = MemoryService(str(tmp_path / "memory.json"))
    exp = memory.record_experience("success", "Test source", "Passed", verified=True)
    service = LearningEvolutionService(tmp_path / "learning.json", memory_service=memory)
    skill = service.register_skill("Planning", ["test evidence"], True, [exp["experience_id"]])
    assert skill["evidence_status"] == "verified_memory_sources"
    assert skill["executable_skill_verified"] is False
    with pytest.raises(ValueError, match="already exists"):
        service.register_skill("PLANNING", ["other"])
    with pytest.raises(ValueError, match="active verified"):
        service.register_skill("Fabricated", ["claim"], True, ["missing"])
    claim = service.improve_knowledge("topic", "claim", "user", True)
    assert claim["evidence_status"] == "unverified_claim"
    assert service.improve_knowledge("topic", "claim", "user", True)["update_id"] == claim["update_id"]
    memory.evolve("experiences", exp["experience_id"], correction={"outcome": "Corrected"}, reason="test")
    assert service.registry()["skills"][0]["evidence_status"] == "source_changed_or_unavailable"
    assert service.registry()["totals"] == {"skills": 1, "knowledge_updates": 1}


def test_corrupt_learning_registry_remains_unchanged(tmp_path):
    import pytest
    from app.services.learning.learning_evolution_service import LearningRegistryIntegrityError

    path = tmp_path / "learning.json"
    raw = '{"schema_version":1,"skills":[false],"knowledge_updates":[]}'
    path.write_text(raw, encoding="utf-8")
    service = LearningEvolutionService(path)
    with pytest.raises(LearningRegistryIntegrityError):
        service.register_skill("Planning", ["test"])
    assert path.read_text(encoding="utf-8") == raw


def test_learning_registry_route_rejects_missing_sources(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.routes import outcome_learning

    monkeypatch.setattr(outcome_learning, "_evolution", LearningEvolutionService(tmp_path / "learning.json"))
    app = FastAPI()
    app.include_router(outcome_learning.router)
    client = TestClient(app)
    response = client.post("/system/learning/skills", json={"name": "Planning", "evidence": ["proposal"], "approved": True})
    assert response.status_code == 200
    assert response.json()["skill"]["evidence_status"] == "unverified_claim"
    assert client.get("/system/learning/registry").json()["totals"]["skills"] == 1
    assert client.get("/system/learning/registry?limit=201").status_code == 422
    assert client.post("/system/learning/skills", json={"name": "Duplicate", "evidence": []}).status_code == 422
