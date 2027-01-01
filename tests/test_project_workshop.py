from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.project_workshop_service import ComponentInventory,ProjectResume
from app.services.recovery.recovery_checkpoint_service import RecoveryCheckpointService

def test_inventory_manual_crud_and_stale_revision(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    url="/project-workshop/components"
    payload={"name":"Resistor","model":"1k ohm","quantity":4,"specifications":"Recorded 1k ohm","location":"Parts box","projects":["Revision"],"revision":None,"confirmed":True}
    assert c.post(url,json={**payload,"confirmed":False}).status_code==409
    assert c.post(url,json={**payload,"quantity":True}).status_code==422
    r=c.post(url,json=payload)
    assert r.status_code==200,r.text
    row=r.json()["item"]
    assert row["quantity"]==4 and row["revision"]==1
    assert c.get(url,params={"project":"revision"}).json()["items"]==[row]
    assert c.get(url,params={"project":"other"}).json()["items"]==[]
    assert c.get(url,params={"q":"resistor 1k"}).json()["items"]==[row]
    update=url+"/"+row["id"]+"/update"
    body={**payload,"quantity":0,"revision":1}
    updated=c.post(update,json=body)
    assert updated.status_code==200,updated.text
    assert updated.json()["item"]["availability"]=="recorded_out_of_stock"
    assert c.post(update,json=body).status_code==422
    assert ComponentInventory().list()[0]["revision"]==2
    remove=url+"/"+row["id"]+"/remove"
    assert c.post(remove,json={"confirmed":True,"revision":1}).status_code==422
    assert c.post(remove,json={"confirmed":True,"revision":2}).status_code==200
    assert c.get(url).json()["items"]==[]

def test_project_handoff_persistence_isolated_and_revision_checked(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    original=RecoveryCheckpointService().save("existing","paused",{"note":"Existing workflow"})
    url="/project-workshop/handoff"
    payload={"project":"Lumira","objective":"Build dashboard","completed":["Inspect repo"],"remaining":["Validate UI","Document tests"],"files":["src/example.tsx"],"errors":["Example failure"],"decisions":["Reuse existing data"],"revision":None,"confirmed":True}
    assert c.get(url,params={"project":"other"}).status_code==404
    assert c.post(url,json={**payload,"confirmed":False}).status_code==409
    response=c.post(url,json=payload)
    assert response.status_code==200,response.text
    state=response.json()["checkpoint"]["state"]
    assert state["revision"]==1
    recovered=ProjectResume().get("lumira")
    assert recovered["next_step"]=="Validate UI"
    assert recovered["checkpoint"]["state"]==state
    assert c.post(url,json=payload).status_code==422
    assert c.post(url,json={**payload,"revision":1,"completed":["Validate UI"]}).status_code==422
    response=c.post(url,json={**payload,"revision":1,"completed":["Inspect repo","Validate UI","Document tests"],"remaining":[]})
    assert response.status_code==200,response.text
    assert response.json()["checkpoint"]["stage"]=="recorded_complete"
    assert c.get(url,params={"project":"Lumira"}).json()["next_step"] is None
    assert RecoveryCheckpointService().resume("existing")==original

def test_six_approaches_have_distinct_methods_and_constraints(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    payload={"objective":"Study algebra","task_kind":"study","priority":"cost","offline":True,"tools":["local notes"]}
    result=c.post("/project-workshop/approaches",json=payload)
    assert result.status_code==200,result.text
    data=result.json()
    options=data["approaches"]
    assert len(options)==len({x["id"] for x in options})==len({x["method"] for x in options})==6
    assert data["recommendation"]=="lowest_cost"
    assert all("Offline-only" in x["limitations"] and x["required_tools"]==["local notes"] for x in options)
    assert all("topic" in x["steps"][0] for x in options)
    assert c.post("/project-workshop/approaches",json={**payload,"priority":"quality"}).json()["recommendation"]=="highest_quality"
    assert c.post("/project-workshop/approaches",json={**payload,"priority":"balanced"}).json()["recommendation"]=="balanced"
    assert c.post("/project-workshop/approaches",json={**payload,"task_kind":"unknown"}).status_code==422
