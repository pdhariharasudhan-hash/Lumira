from app.services.memory.memory_service import MemoryService, MemoryValidationError
from app.routes.goals import GoalCreateRequest, GoalUpdateRequest


def test_memory_lifecycle_search_link_summarize_archive(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    goal = service.create_goal("Build Lumira memory", "Expand deterministic memory lifecycle", project_id="lumira")
    decision = service.record_decision("Use deterministic ranking", project_id="lumira", goal_id=goal["goal_id"])
    experience = service.record_experience(
        "success",
        "Memory lifecycle implementation passed validation",
        "The new lifecycle is available",
        project_id="lumira",
        goal_id=goal["goal_id"],
        lessons=["Keep cognitive memory operations deterministic and auditable"],
        verified=True,
    )
    learning = service.consolidate_learning(experience)
    repeated_learning = service.consolidate_learning(experience)

    assert repeated_learning["learning_id"] == learning["learning_id"]
    assert service.summarize(project_id="lumira")["counts"]["learning_records"] == 1
    results = service.search("deterministic memory", project_id="lumira")
    assert results["goals"]
    assert results["decisions"]
    assert results["experiences"]
    assert learning is not None
    assert results["learning_records"]

    link = service.link(goal["goal_id"], decision["decision_id"], "supported_by")
    assert link["source_id"] == goal["goal_id"]
    assert link["target_id"] == decision["decision_id"]

    summary = service.summarize(project_id="lumira")
    assert summary["counts"]["goals"] == 1
    assert summary["counts"]["decisions"] == 1
    assert summary["counts"]["experiences"] == 1
    assert summary["counts"]["learning_records"] == 1

    assert service.archive("goals", goal["goal_id"]) is True
    archived = service.get_all()["goals"][0]
    assert archived["archived"] is True
    assert "archived_at" in archived


def test_memory_evolution_preserves_original_and_supports_controlled_forgetting(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    experience = service.record_experience(
        "success", "Original verified memory", "Original outcome",
        lessons=["A sufficiently long lesson is retained for audited evolution"],
        verified=True,
    )
    corrected = service.evolve(
        "experiences", experience["experience_id"],
        correction={"outcome": "Corrected outcome"}, reason="user correction",
    )
    assert corrected["outcome"] == "Corrected outcome"
    assert corrected["superseded_record"]["outcome"] == "Original outcome"
    forgotten = service.evolve("experiences", experience["experience_id"], forget=True)
    assert forgotten["archived"] is True
    assert forgotten["evolution_reason"] == "controlled_forgetting"


def test_memory_pipeline_history_corruption_is_rejected_without_rewriting(tmp_path):
    import json
    import pytest

    path = tmp_path / "memory.json"
    service = MemoryService(str(path))
    original = json.loads(path.read_text(encoding="utf-8"))
    original["pipeline_runs"] = "not-a-list"
    path.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(MemoryValidationError, match="pipeline_runs must be a list"):
        service.get_all()
    assert json.loads(path.read_text(encoding="utf-8"))["pipeline_runs"] == "not-a-list"

    original["pipeline_runs"] = ["not-a-record"]
    path.write_text(json.dumps(original), encoding="utf-8")
    with pytest.raises(MemoryValidationError, match="invalid record"):
        service.get_all()
    assert json.loads(path.read_text(encoding="utf-8"))["pipeline_runs"] == ["not-a-record"]


def test_memory_search_is_bounded(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    try:
        service.search("x" * 501)
    except MemoryValidationError as exc:
        assert "500" in str(exc)
    else:
        raise AssertionError("oversized memory query must be rejected")

    import pytest
    for invalid_limit in (True, False, "10", 1.5, None):
        with pytest.raises(MemoryValidationError, match="limit must be an integer"):
            service.search("memory", limit=invalid_limit)

    # Preserve the existing bounded behavior for integer limits.
    assert service.search("memory", limit=-1)["goals"] == []
    assert service.search("memory", limit=101) is not None



def test_non_boolean_verification_cannot_create_learning(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    experience = service.record_experience(
        "success",
        "This experience must not be trusted by a truthy string",
        "Unverified input should not become a learning record",
        lessons=["Only explicitly verified experiences may be consolidated into learning"],
        verified="false",
    )

    assert experience["verified"] is False
    assert service.consolidate_learning(experience) is None
    assert service.summarize()["counts"]["learning_records"] == 0



def test_fabricated_experience_cannot_be_consolidated(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    fabricated = {
        "experience_id": "not-persisted",
        "type": "success",
        "summary": "Fabricated success",
        "outcome": "This was never recorded in durable memory",
        "lessons": ["Only durable verified experiences may produce learning records"],
        "verified": True,
    }

    assert service.consolidate_learning(fabricated) is None
    assert service.summarize()["counts"]["learning_records"] == 0



def test_goal_creation_rejects_invalid_fields_before_persistence(tmp_path):
    import pytest

    service = MemoryService(str(tmp_path / "memory.json"))
    with pytest.raises(MemoryValidationError, match="title must not be empty"):
        service.create_goal("   ")
    with pytest.raises(MemoryValidationError, match="invalid goal status"):
        service.create_goal("Build Lumira", status="done-ish")
    with pytest.raises(MemoryValidationError, match="priority must be"):
        service.create_goal("Build Lumira", priority="critical")
    with pytest.raises(MemoryValidationError, match="blockers contains an invalid item"):
        service.create_goal("Build Lumira", blockers=["valid", 7])

    assert service.summarize()["counts"]["goals"] == 0


def test_goal_updates_reject_invalid_progress_and_unbounded_lists(tmp_path):
    import math
    import pytest

    service = MemoryService(str(tmp_path / "memory.json"))
    goal = service.create_goal("Build Lumira")
    goal_id = goal["goal_id"]

    for invalid_progress in (-1, 101, True, math.nan, math.inf, "50"):
        with pytest.raises(MemoryValidationError, match="progress must be"):
            service.update_goal(goal_id, progress=invalid_progress)

    with pytest.raises(MemoryValidationError, match="dependencies must be a list"):
        service.update_goal(goal_id, dependencies=None)
    with pytest.raises(MemoryValidationError, match="dependencies must be a list"):
        service.update_goal(goal_id, dependencies=["dep"] * 51)
    with pytest.raises(MemoryValidationError, match="invalid goal status"):
        service.update_goal(goal_id, status=["completed"])
    with pytest.raises(MemoryValidationError, match="at least one goal field"):
        service.update_goal(goal_id)

    unchanged = service.get_all()["goals"][0]
    assert unchanged["progress"] == 0.0
    assert unchanged["status"] == "active"
    assert unchanged["dependencies"] == []



def test_goal_updates_bound_nested_payloads_and_require_json_data(tmp_path):
    import pytest

    service = MemoryService(str(tmp_path / "memory.json"))
    goal = service.create_goal("Build Lumira")

    with pytest.raises(MemoryValidationError, match="100000-character limit"):
        service.update_goal(goal["goal_id"], milestones=[{"notes": "x" * 100_001}])
    with pytest.raises(MemoryValidationError, match="JSON-compatible"):
        service.update_goal(goal["goal_id"], milestones=[{"not_json": {1, 2}}])

    assert service.get_all()["goals"][0]["milestones"] == []



def test_goal_api_schemas_reject_invalid_values_and_normalize_titles():
    import pytest
    from pydantic import ValidationError

    assert GoalCreateRequest(title="  Build Lumira  ").title == "Build Lumira"
    with pytest.raises(ValidationError):
        GoalCreateRequest(title="   ")
    with pytest.raises(ValidationError):
        GoalCreateRequest(title="Build Lumira", priority="critical")
    with pytest.raises(ValidationError):
        GoalUpdateRequest(status="done")
    with pytest.raises(ValidationError):
        GoalUpdateRequest(title="   ")


def test_decision_writes_reject_malformed_or_unbounded_fields(tmp_path):
    import math
    import pytest

    service = MemoryService(str(tmp_path / "memory.json"))
    with pytest.raises(MemoryValidationError, match="alternatives must be a list"):
        service.record_decision("A valid decision", alternatives="not-a-list")
    with pytest.raises(MemoryValidationError, match="confidence must be"):
        service.record_decision("A valid decision", confidence=math.nan)
    with pytest.raises(MemoryValidationError, match="constraints must be a list"):
        service.record_decision("A valid decision", constraints=[f"item-{i}" for i in range(51)])
    with pytest.raises(MemoryValidationError, match="decision must be"):
        service.record_decision("x" * 2001)
    assert service.summarize()["counts"]["decisions"] == 0


def test_experience_writes_reject_malformed_or_unbounded_fields(tmp_path):
    import pytest

    service = MemoryService(str(tmp_path / "memory.json"))
    with pytest.raises(MemoryValidationError, match="lessons must be a list"):
        service.record_experience("success", "Valid summary", "Valid outcome", lessons="not-a-list")
    with pytest.raises(MemoryValidationError, match="summary must be"):
        service.record_experience("success", "x" * 4001, "Valid outcome")
    with pytest.raises(MemoryValidationError, match="artifact_ids contains"):
        service.record_experience("success", "Valid summary", "Valid outcome", artifact_ids=[7])
    with pytest.raises(MemoryValidationError, match="outcome must be"):
        service.record_experience("success", "Valid summary", " ")
    assert service.summarize()["counts"]["experiences"] == 0


def test_concurrent_learning_consolidation_is_idempotent(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path = tmp_path / "memory.json"
    service = MemoryService(str(path))
    experience = service.record_experience(
        "success", "Verified stable workflow", "Success confirmed",
        lessons=["Every recorded lesson must reference verified evidence"],
        verified=True,
    )
    def consolidate(_):
        return MemoryService(str(path)).consolidate_learning(experience)["learning_id"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(consolidate, range(18)))
    assert len(set(ids)) == 1
    assert len(service.get_all()["learning_records"]) == 1


def test_correcting_experience_invalidates_learning_until_reverified(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    original = service.record_experience(
        "success", "Obsolete phrase xyzold", "Original outcome",
        lessons=["Verify durable evidence before consolidating a learning record"],
        verified=True,
    )
    old_learning = service.consolidate_learning(original)
    corrected = service.evolve("experiences", original["experience_id"], correction={
        "summary": "Corrected phrase xyznew", "outcome": "Corrected outcome",
    })
    assert corrected["verified"] is False
    assert service.consolidate_learning(original) is None
    assert service.search("xyzold")["experiences"] == []
    active = service.search("xyznew")["experiences"][0]
    assert "superseded_record" not in active
    assert service.search("xyzold")["learning_records"] == []
    reverified = service.verify_experience(original["experience_id"])
    assert reverified["learning"]["learning_id"] != old_learning["learning_id"]
    assert reverified["learning"]["outcome"] == "Corrected outcome"
    all_learning = service.get_all()["learning_records"]
    assert all_learning[0]["archived"] is True
    assert service.archive("experiences", original["experience_id"])
    assert service.search("xyznew")["learning_records"] == []
    assert service.consolidate_learning(original) is None


def test_memory_evolution_route_cannot_forge_verification_or_identity(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.chdir(tmp_path)
    service = MemoryService()
    record = service.record_experience("success", "Unverified", "Pending")
    payload = {"collection": "experiences", "record_id": record["experience_id"]}
    client = TestClient(app)
    for correction in ({"verified": True}, {"experience_id": "changed"}, {"owner_id": "other"}, {"summary": "x" * 4001}):
        assert client.post("/memory/evolve", json={**payload, "correction": correction}).status_code == 422
    assert client.post("/memory/evolve", json={**payload, "forget": "false"}).status_code == 422
    result = client.post("/memory/evolve", json={**payload, "correction": {"outcome": "Updated"}})
    assert result.status_code == 200
    assert result.json()["data"]["verified"] is False
    assert MemoryService().get_all()["experiences"][0]["outcome"] == "Updated"
    assert client.post("/memory/evolve", json={**payload, "record_id": "missing", "forget": True}).status_code == 404


def test_legacy_memory_migration_rejects_corrupt_collection_without_replacing(tmp_path):
    import pytest
    path = tmp_path / "memory.json"
    original = b'{"schema_version":0,"artifacts":"invalid"}'
    path.write_bytes(original)
    with pytest.raises(MemoryValidationError, match="artifacts must be a list"):
        MemoryService(str(path)).get_all()
    assert path.read_bytes() == original


def test_concurrent_memory_initialization_preserves_all_writes(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path = tmp_path / "memory.json"
    def append(i):
        MemoryService(str(path)).update(f"preference_{i}", i)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(append, range(32)))
    all_memory = MemoryService(str(path)).get_all()
    assert all(all_memory[f"preference_{i}"] == i for i in range(32))


def test_memory_evolution_full_app_persists_correction_and_revokes_learning(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import memory as route
    from app.routes import outcome_learning
    from app.services.learning.learning_evolution_service import LearningEvolutionService

    monkeypatch.chdir(tmp_path)
    memory = MemoryService(str(tmp_path / "memory.json"))
    monkeypatch.setattr(route, "memory_service", memory)
    monkeypatch.setattr(outcome_learning, "_evolution", LearningEvolutionService(tmp_path / "registry.json", memory_service=memory))
    exp = memory.record_experience("success", "Original observation", "Passed", lessons=["Preserve original observations during an audited correction"], verified=True)
    lesson = memory.consolidate_learning(exp)
    client = TestClient(app)
    proposal = client.post("/system/learning/knowledge", json={
        "topic": "Planning", "observation": "Original observation", "source": "Local experience",
        "source_experience_ids": [exp["experience_id"]]
    })
    assert proposal.status_code == 200
    assert proposal.json()["knowledge"]["evidence_status"] == "verified_memory_sources"
    corrected = client.post("/memory/evolve", json={
        "collection": "experiences", "record_id": exp["experience_id"],
        "correction": {"summary": "Corrected observation"}, "reason": "reviewed"
    })
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["status"] == "ok"
    saved = MemoryService(str(tmp_path / "memory.json")).get_all()
    record = next(x for x in saved["experiences"] if x["experience_id"] == exp["experience_id"])
    assert record["summary"] == "Corrected observation"
    assert record["superseded_record"]["summary"] == "Original observation"
    assert record["verified"] is False
    assert next(x for x in saved["learning_records"] if x["learning_id"] == lesson["learning_id"])["archived"] is True
    registry = client.get("/system/learning/registry").json()
    assert registry["knowledge_updates"][0]["evidence_status"] == "source_changed_or_unavailable"
    assert registry["knowledge_updates"][0]["approved"] is False
    assert client.post("/memory/evolve", json={"collection": "experiences", "record_id": exp["experience_id"], "correction": {"verified": True}}).status_code == 422

def test_memory_search_uses_unicode_tokens_punctuation_and_exact_phrase_ranking(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    phrase = service.record_experience(
        "success",
        "Deterministic memory retrieval handles Unicode.",
        "The ranked result preserves an exact multi-term phrase.",
    )
    split = service.record_experience(
        "success",
        "Memory retrieval remains predictable.",
        "A separate deterministic result supports auditability.",
    )

    results = service.search("DETERMINISTIC, MEMORY!")["experiences"]

    assert [item["experience_id"] for item in results] == [
        phrase["experience_id"],
        split["experience_id"],
    ]


def test_memory_search_preserves_short_technical_terms_and_tamil_text(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    ai_record = service.record_experience(
        "success",
        "AI assistant memory is stored locally.",
        "The short technical acronym remains searchable.",
    )
    tamil_record = service.record_experience(
        "success",
        "விழிப்புணர்வு நினைவகம் சேவை",
        "தமிழ் பதிவை நினைவக தேடல் கண்டுபிடிக்கிறது",
    )

    assert service.search("AI")["experiences"][0]["experience_id"] == ai_record["experience_id"]
    assert service.search("நினைவகம்")["experiences"][0]["experience_id"] == tamil_record["experience_id"]


def test_memory_search_does_not_match_inside_unrelated_words(tmp_path):
    service = MemoryService(str(tmp_path / "memory.json"))
    service.record_experience(
        "success",
        "The startup service begins with a secure start-up sequence.",
        "No matching standalone token is present in this record.",
    )

    assert service.search("art")["experiences"] == []
