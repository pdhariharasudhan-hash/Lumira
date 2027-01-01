from fastapi.testclient import TestClient
from app.main import app
from app.services.work_items.work_item_service import WorkItemService
from app.services.personal.v9_skills_service import LocalSkills

def test_trace_distinguishes_workflow_records_and_validated_skill_results(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    service=WorkItemService()
    w=service.create_workflow("operations","Study plan","Review notes",["Read","Check","Reflect"])
    identifier=w["workflow_id"];steps=w["tasks"]
    service.update_task(identifier,steps[0]["task_id"],"completed",result="Read notes")
    service.update_task(identifier,steps[1]["task_id"],"in_progress")
    service.update_task(identifier,steps[1]["task_id"],"failed",blocker="Missing reference")
    skills=LocalSkills();s=skills.register("Geometry","geometry")
    receipt=skills.execute(s["id"],{"shape":"cuboid","width":2,"depth":3,"height":4})["receipt"]
    c=TestClient(app);base="/v9-trace"
    index=c.get(base).json();assert index["workflows"][0]["id"]==identifier
    assert index["skills"][0]["id"]==receipt["id"]
    trace=c.get(base+"/workflow/"+identifier).json()
    assert trace["counts"]=={"completed":1,"failed":1,"pending":1}
    assert trace["steps"][0]["result_recorded"] and trace["steps"][0]["tool"]=="not recorded"
    assert trace["steps"][1]["blocker"]=="Missing reference"
    assert trace["steps"][1]["history"][-1]["status"]=="failed"
    result=c.get(base+"/skill/"+receipt["id"]).json()
    assert result["receipt"]["state"]=="passed" and result["steps"][-1]["status"]=="recorded"
    assert c.get(base+"/workflow/missing").status_code==404
