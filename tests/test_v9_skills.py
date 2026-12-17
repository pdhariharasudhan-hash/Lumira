from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.context_import_service import ContextImport
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.project_workshop_service import ProjectResume
from app.services.personal.v9_skills_service import LocalSkills

def test_reusable_skills_and_real_receipts(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app);url="/v9-skills"
    assert len(c.get(url).json()["operations"])==4
    body={"name":"My geometry","operation":"geometry","confirmed":True}
    assert c.post(url+"/register",json={**body,"confirmed":False}).status_code==409
    assert c.post(url+"/register",json={**body,"operation":"shell"}).status_code==422
    r=c.post(url+"/register",json=body);assert r.status_code==200,r.text
    identifier=r.json()["skill"]["id"]
    path=url+"/"+identifier+"/run"
    inputs={"shape":"cuboid","width":3,"depth":4,"height":5}
    assert c.post(path,json={"inputs":inputs,"confirmed":False}).status_code==409
    assert c.post(path,json={"inputs":{**inputs,"extra":"no"},"confirmed":True}).status_code==422
    r=c.post(path,json={"inputs":inputs,"confirmed":True});assert r.status_code==200,r.text
    assert r.json()["result"]["volume"]==60 and r.json()["receipt"]["state"]=="passed"
    fail=c.post(path,json={"inputs":{**inputs,"shape":"unsupported"},"confirmed":True}).json()
    assert not fail["success"] and fail["receipt"]["state"]=="failed"
    receipt=LocalSkills().overview()["receipts"][0]
    assert receipt["error"]=="operation_failed" and "inputs" not in receipt
    assert c.post(url+"/"+identifier+"/remove",json={"confirmed":True}).status_code==200
    assert c.get(url).json()["skills"]==[]

def test_selected_project_retrieval_and_handoff_index(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);url="/v9-skills"
    PersonalMemory().add("study","General","Private geometry",[],True)
    for project in ("Alpha","Beta","Other"):
        data={"project":project,"source":"Reviewed notes","records":[{"kind":"study","title":"Geometry","text":"Geometry review","historical":True}]}
        p=ContextImport().preview(**data)
        ContextImport().apply(**data,preview_token=p["preview_token"],selected=[0])
    assert c.get(url+"/project-spaces").json()["projects"]==["alpha","beta","other"]
    body={"projects":["Alpha","Beta"],"query":"geometry","confirmed":True}
    assert c.post(url+"/project-search",json={**body,"confirmed":False}).status_code==409
    r=c.post(url+"/project-search",json=body);assert r.status_code==200,r.text
    assert {x["project_id"] for x in r.json()["items"]}=={"alpha","beta"}
    assert all(x["historical"] and not x["recall"] for x in r.json()["items"])
    assert "Private geometry" not in r.text
    ProjectResume().save(None,project="Alpha",objective="Study",completed=["Read"],remaining=["Review"],files=[],errors=[],decisions=[])
    h=c.get(url+"/handoffs").json()["items"]
    assert h[0]["project"]=="alpha" and h[0]["remaining_count"]==1 and h[0]["stage"]=="interrupted"
