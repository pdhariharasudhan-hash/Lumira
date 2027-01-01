from fastapi.testclient import TestClient
from app.main import app
from app.agents.agent_manager import AgentManager
from app.agents.agent_outcome_review_service import AgentOutcomeReviewService
from app.services.personal.local_operations_service import LocalResourceControl
from app.services.resources.local_inference_gate import LocalInferenceGate, LocalInferenceDeferred
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.learning.learning_evolution_service import LearningEvolutionService
from app.services.memory.memory_service import MemoryService
from app.services.sessions.session_manager_service import SessionManagerService
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
import pytest

def test_static_python_review_never_executes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    result=client.post("/local-operations/python-review",json={"source":"open('unexpected.txt','w').write('never')\ntry:\n    x=list([1,2])\nexcept:\n    pass\n"}).json()
    assert result["valid"] and not result["executed"]
    assert {r["kind"] for r in result["diagnostics"]}=={"debugging","optimization"}
    assert not (tmp_path/"unexpected.txt").exists()
    assert client.post("/local-operations/python-review",json={"source":"return 1"}).json()["valid"] is False

def test_resource_pause_persisted_and_enforced(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    assert client.get("/local-operations/resources").json()["pid"]>0
    assert client.post("/local-operations/resources",json={"paused":True}).json()["paused"] is True
    assert LocalResourceControl().paused()
    with pytest.raises(LocalInferenceDeferred,match="paused"):
        LocalInferenceGate.run("test","local",lambda:pytest.fail("paused operation ran"))
    assert client.post("/local-operations/resources",json={"paused":"false"}).status_code==422
    assert client.post("/local-operations/resources",json={"paused":False}).json()["paused"] is False
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    assert LocalInferenceGate.run("test","local",lambda:"resumed")=="resumed"
    LocalResourceControl().store.path.write_text("{bad",encoding="utf-8")
    with pytest.raises(LocalInferenceDeferred,match="unavailable"):
        LocalInferenceGate.run("test","local",lambda:pytest.fail("corrupt control allowed operation"))

def test_agent_plan_uses_actual_outcome_records(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    tasks=[{"agent":"planner_agent","task":"Plan a study session"},{"agent":"research_agent","task":"Research a topic"}]
    payload={"tasks":tasks,"independent":True}
    assert client.post("/local-operations/agent-plan",json={**payload,"independent":False}).status_code==409
    assert client.post("/local-operations/agent-plan",json=payload).json()["state"]=="insufficient_evidence"
    # Actual worker execution, with real runtime durations persisted by the dispatcher.
    manager=AgentManager()
    for i in range(3):
        assert manager.run("planner_agent",f"Create a study plan for chapter {i}")["success"]
        assert manager.run("research_agent","Research local workspace documents")["success"]
    plan=client.post("/local-operations/agent-plan",json=payload).json()
    assert plan["state"]=="preview",plan
    assert sorted(plan["order"])==[0,1]
    assert plan["proposed_mean_completion_ms"]<=plan["baseline_mean_completion_ms"]
    assert plan["policy_changed"] is False and plan["executed"] is False

def test_reviewed_skill_reuse_and_revocation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    exp=MemoryService().record_experience("success","Reviewed study procedure","Completed",verified=True)
    reg=LearningEvolutionService()
    skill=reg.register_skill("Algebra procedure",["Review worked examples"],False,[exp["experience_id"]])
    url="/local-operations/skills/"+skill["skill_id"]+"/review"
    assert client.get("/local-operations/skills?q=algebra").json()["items"]==[]
    assert client.post(url,json={"approved":True}).json()["skill"]["approved"]
    items=client.get("/local-operations/skills?q=algebra").json()["items"]
    assert items[0]["skill_id"]==skill["skill_id"]
    assert items[0]["executable_skill_verified"] is False
    MemoryService().evolve("experiences",exp["experience_id"],correction={"outcome":"Corrected"},reason="test")
    assert client.get("/local-operations/skills?q=algebra").json()["items"]==[]
    assert client.post(url,json={"approved":True}).status_code==422

def test_voice_turn_atomic_repeat_and_history(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    session=SessionManagerService().create_session()
    artifacts=ArtifactManagerService()
    audio=artifacts.create_binary_artifact("audio",b"RIFF\x00\x00\x00\x00WAVE","voice_capture","wav")
    transcript=artifacts.create_artifact("transcripts","Study algebra",audio["artifact_id"],"txt")
    url="/sessions/"+session["session_id"]+"/voice-result"
    payload={"audio_artifact_id":audio["artifact_id"],"transcript_artifact_id":transcript["artifact_id"]}
    # Real Main Brain authorization, not a mock.
    first=client.post(url,json=payload)
    assert first.status_code==200,first.text
    second=client.post(url,json=payload)
    assert first.json()["message_id"]==second.json()["message_id"]
    history=client.get("/sessions/"+session["session_id"]+"/voice-results").json()
    assert len(history["items"])==1
    assert history["items"][0]["artifacts"]["transcript_artifact_id"]["available"] is True
    restored=SessionManagerService().get_session(session["session_id"])
    assert len([m for m in restored["recent_messages"] if m.get("metadata",{}).get("voice_capture")])==1
    assert transcript["artifact_id"] in restored["recent_artifact_ids"]
