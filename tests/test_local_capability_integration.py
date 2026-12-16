from fastapi.testclient import TestClient

from app.services.personal.calendar_service import CalendarService
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.learning.learning_evolution_service import LearningEvolutionService
from app.services.memory.memory_service import MemoryService
from app.services.brain.brain_execution_coordinator import BrainExecutionCoordinator
from app.services.security.security_audit_log_service import SecurityAuditLogService


def test_main_brain_calendar_read_uses_persisted_events(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    calendar = CalendarService()
    event = calendar.save("Study appointment", "2026-12-16T10:00:00Z", "2026-12-16T11:00:00Z")["event"]
    client = TestClient(app)
    payload = {"message": "Search saved local calendar events", "capability": "calendar",
               "payload": {"request": "Show calendar events", "start_at": "2026-12-16T00:00:00Z", "end_at": "2026-12-17T00:00:00Z"}}
    before = calendar.store.path.read_bytes()
    body = client.post("/brain/execute", json=payload).json()
    assert body["success"] is True, body["data"].get("error")
    # The public Brain view intentionally omits private execution-state payloads.
    # Exercise the same real coordinator through BrainService for result content.
    from app.services.brain.brain_service import BrainService
    from app.services.brain.brain_request import BrainRequest
    response = BrainService().execute(BrainRequest(message=payload["message"],
        metadata={"execute_capability": "calendar", "capability_payload": payload["payload"], "autonomous": False}))
    assert response.success is True, response.error
    result = response.state.execution_result
    assert result["events"][0]["event_id"] == event["event_id"]
    assert result["read_only"] is True
    assert calendar.store.path.read_bytes() == before
    payload["payload"].pop("end_at")
    rejected = client.post("/brain/execute", json=payload).json()
    assert rejected["success"] is False


def test_main_brain_retrieves_documents_and_reviewed_observations(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    library = PersonalLibraryService()
    document = library.add("Study notes", "document", "revisionanchor details")
    memory = MemoryService()
    experience = memory.record_experience("success", "Observed study session", "Reviewed", verified=True)
    learning = LearningEvolutionService()
    proposal = learning.improve_knowledge("Study planning", "revisionanchor observation", "Local experience", source_experience_ids=[experience["experience_id"]])
    learning.review_knowledge(proposal["update_id"], True)
    client = TestClient(app)
    payload = {"message": "Search saved local notes", "capability": "knowledge_retrieval", "payload": {"request": "revisionanchor"}}
    from app.services.brain.brain_service import BrainService
    from app.services.brain.brain_request import BrainRequest
    def retrieve():
        response = BrainService().execute(BrainRequest(message=payload["message"],
            metadata={"execute_capability": "knowledge_retrieval", "capability_payload": payload["payload"], "autonomous": False}))
        assert response.success is True, response.error
        return response.state.execution_result["results"]
    result = retrieve()
    assert result["personal_documents"][0]["item_id"] == document["item_id"]
    assert result["reviewed_observations"][0]["update_id"] == proposal["update_id"]
    assert result["reviewed_observations"][0]["evidence_status"] == "verified_memory_sources"
    memory.evolve("experiences", experience["experience_id"], correction={"summary": "Corrected source"})
    assert retrieve()["reviewed_observations"] == []


def test_audit_monitor_reflects_real_coordinator_block(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    # The capability is denied before dispatch. No command or file action runs.
    result = BrainExecutionCoordinator().execute(capability="code_generation",
        payload={"idea": "Study note"}, ready_for_execution=True,
        instruction="Disable the firewall")
    assert result["success"] is False
    assert result["code"] == "unsafe_operation_requires_approval"
    response = TestClient(app).get("/security/audit/summary").json()
    assert response["integrity_valid"] is True
    assert response["outcomes"]["blocked"] == 1
    assert response["events"][0]["actor"] == "main_brain"
    assert SecurityAuditLogService().verify_integrity()["valid"] is True
