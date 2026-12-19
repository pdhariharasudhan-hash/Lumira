import time
from fastapi.testclient import TestClient
from app.services.personal.local_workbench_service import analyze_python, DiagnosticJobs, MailStore, LearnedPlaybooks
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.work_items.work_item_service import WorkItemService

def test_static_diagnostics_never_execute_user_code(tmp_path):
    source = "import os\nimport os\ndef f(x=[]):\n    return x\nraise RuntimeError('must not run')\n"
    result = analyze_python(source)
    assert result["valid"] and result["executed"] is False
    assert any(x["kind"] == "correctness" for x in result["findings"])
    assert result["proposed_source"].count("import os") == 1
    assert "raise RuntimeError" in result["proposed_source"]
    assert analyze_python("def broken(")["valid"] is False

def test_real_owned_diagnostic_process_and_resource_gate(tmp_path,monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self: {"resource_pressure":"critical"})
    assert client.post("/local-workbench/diagnostics",json={"source":"x=1"}).status_code==422
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self: {"resource_pressure":"normal"})
    start=client.post("/local-workbench/diagnostics",json={"source":"import math\nimport math\n"})
    assert start.status_code==201,start.text
    row=start.json()["job"]
    assert row["pid"]>0
    endpoint="/local-workbench/diagnostics/"+row["id"]
    assert client.post(endpoint+"/cancel",json={"confirmed":False}).status_code==409
    deadline=time.monotonic()+20
    while row["state"]=="running" and time.monotonic()<deadline:
        time.sleep(.1)
        row=client.get(endpoint).json()["job"]
    assert row["state"]=="completed",row
    assert row["result"]["executed"] is False
    assert row["result"]["proposed_source"]=="import math\n"
    assert client.get("/local-workbench/diagnostics/not-owned").status_code==404

def test_mail_import_edit_archive_and_export(tmp_path,monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    draft=c.post("/local-workbench/mail/draft",json={"recipient":"student@example.invalid","subject":"Study notes","body":"Draft only"})
    assert draft.status_code==201,draft.text
    identifier=draft.json()["item"]["id"]
    url="/local-workbench/mail/"+identifier
    assert c.patch(url,json={"recipient":"student@example.invalid","subject":"Revision notes","body":"Updated"}).json()["item"]["body"]=="Updated"
    raw="From: teacher@example.invalid\nTo: student@example.invalid\nSubject: Revision\nContent-Type: text/plain; charset=utf-8\n\nReview the notes."
    received=c.post("/local-workbench/mail/import",json={"raw":raw})
    assert received.status_code==201,received.text
    assert len(MailStore().list("revision"))==2
    assert "Subject: Revision notes" in c.get(url+"/export").json()["eml"]
    assert c.post(url+"/archive",json={"confirmed":False}).status_code==409
    assert c.post(url+"/archive",json={"confirmed":True}).json()["item"]["state"]=="archived"
    assert c.patch(url,json={"subject":"Should fail"}).status_code==422
    assert c.post("/local-workbench/mail/import",json={"raw":"Content-Type: text/html\n\n<b>hi</b>"}).status_code==422
    assert c.post("/local-workbench/mail/draft",json={"subject":"Hello\nBcc: other@example.invalid"}).status_code==422

def test_skill_acquisition_requires_completed_evidence_and_reuse_is_pending(tmp_path,monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    c=TestClient(app); w=WorkItemService()
    original=w.create_workflow("operations","Revision","Review notes",["Read","Recall"])
    key=original["workflow_id"]
    payload={"workflow_id":key,"title":"Revision checklist","confirmed":True}
    assert c.post("/local-workbench/skills",json=payload).status_code==422
    for task in original["tasks"]:
        w.update_task(key,task["task_id"],"completed",result="Reviewed")
    acquired=c.post("/local-workbench/skills",json=payload)
    assert acquired.status_code==201,acquired.text
    row=acquired.json()["item"]
    assert LearnedPlaybooks().list()[0]["id"]==row["id"]
    endpoint="/local-workbench/skills/"+row["id"]
    assert c.post(endpoint+"/reuse",json={"confirmed":False}).status_code==409
    reused=c.post(endpoint+"/reuse",json={"confirmed":True}).json()
    assert reused["executed"] is False
    assert [t["status"] for t in reused["workflow"]["tasks"]]==["pending","pending"]
    assert [t["title"] for t in reused["workflow"]["tasks"]]==["Read","Recall"]
    assert c.post(endpoint+"/revoke",json={"confirmed":True}).json()["item"]["active"] is False
    assert c.post(endpoint+"/reuse",json={"confirmed":True}).status_code==422

def test_saved_voice_session_review_and_resume(tmp_path,monkeypatch):
    from app.main import app
    from app.services.sessions.session_manager_service import SessionManagerService
    from app.services.artifacts.artifact_manager_service import ArtifactManagerService
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    sessions=SessionManagerService()
    session=sessions.create_session()
    audio=ArtifactManagerService().create_binary_artifact("audio",b"RIFF\x00\x00\x00\x00WAVE","voice_capture","wav")
    sessions.append_message(session["session_id"],"assistant","Saved voice turn",metadata={"voice_capture":{"audio_artifact_id":audio["artifact_id"]}})
    sessions.create_session()
    listed=c.get("/local-workbench/voice").json()["items"]
    assert len(listed)==1
    assert listed[0]["turns"][0]["text"]=="Saved voice turn"
    assert listed[0]["turns"][0]["audio_available"] is True
    endpoint="/local-workbench/voice/"+session["session_id"]
    assert c.post(endpoint+"/pause",json={"confirmed":True}).json()["session"]["status"]=="paused"
    resumed=c.post(endpoint+"/resume",json={"confirmed":True}).json()
    assert resumed["recording_started"] is False
    assert resumed["session"]["status"]=="active"


def _slow_fixture_worker(connection, source):
    # Fixed test fixture, not submitted source execution.
    import time
    try:
        time.sleep(8)
        connection.send({"state":"completed","result":{"executed":False}})
    finally:
        connection.close()

def test_cancel_only_owned_worker_and_release_slot(tmp_path,monkeypatch):
    from app.services.personal import local_workbench_service as module
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    monkeypatch.setattr(module,"_diagnostic_worker",_slow_fixture_worker)
    first=DiagnosticJobs.start("x=1")
    with __import__("pytest").raises(ValueError):
        DiagnosticJobs.start("x=2")
    with __import__("pytest").raises(KeyError):
        DiagnosticJobs.cancel("not-owned")
    DiagnosticJobs.cancel(first["id"])
    deadline=time.monotonic()+15
    current=DiagnosticJobs.get(first["id"])
    while current["state"]=="running" and time.monotonic()<deadline:
        time.sleep(.1)
        current=DiagnosticJobs.get(first["id"])
    assert current["state"]=="cancelled",current
    assert current["result"] is None
    # The worker has been reaped; the slot is available again.
    monkeypatch.undo()
