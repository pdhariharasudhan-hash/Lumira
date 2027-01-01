from fastapi.testclient import TestClient
from app.main import app
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.personal.v9_skills_service import LocalSkills
from app.services.personal.project_workshop_service import ComponentInventory
def test_milestone_revision_scope_and_receipt(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);url="/v9-portfolio"
    skill=LocalSkills().register("Shape","geometry")
    receipt=LocalSkills().execute(skill["id"],{"shape":"cuboid","width":2,"depth":3,"height":4})["receipt"]
    payload={"project":"Study","phase":"Review","title":"Geometry","acceptance":"Compare volume","status":"planned","note":"Check units","receipt_id":None,"revision":None,"confirmed":True}
    assert c.post(url+"/milestones",json={**payload,"confirmed":False}).status_code==409
    r=c.post(url+"/milestones",json=payload);assert r.status_code==200,r.text
    row=r.json()["item"];path=url+"/milestones/"+row["id"]
    assert c.get(url,params={"project":"other"}).json()["milestones"]==[]
    updated={**payload,"status":"reviewed_complete","revision":1,"receipt_id":receipt["id"]}
    assert c.post(path+"/update",json={**updated,"project":"other"}).status_code==422
    r=c.post(path+"/update",json=updated);assert r.status_code==200,r.text
    assert c.post(path+"/update",json=updated).status_code==422
    report=c.get(url,params={"project":"study"}).json()
    assert report["reviewed_progress"]==100 and report["milestones"][0]["receipt_state"]=="passed"
    assert c.post(path+"/remove",json={"confirmed":True,"revision":2}).status_code==200

def test_selected_document_excerpts_are_grounded(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);lib=PersonalLibraryService()
    a=lib.add("Angles","document","A triangle has three angles.\n\nA square has four sides.",source="Notes A")
    b=lib.add("Geometry","document","Angles can be measured in degrees.",source="Notes B")
    lib.add("Other","document","Private unselected angles")
    body={"query":"angles","identifiers":[a["item_id"],b["item_id"]],"confirmed":True}
    assert c.post("/v9-portfolio/research",json={**body,"confirmed":False}).status_code==409
    r=c.post("/v9-portfolio/research",json=body);assert r.status_code==200,r.text
    assert [x["citation"] for x in r.json()["sources"]]==["S1","S2"]
    assert r.json()["sources"][0]["excerpts"][0]["text"]=="A triangle has three angles."
    assert "Private unselected" not in r.text
    assert c.post("/v9-portfolio/research",json={**body,"identifiers":[a["item_id"],a["item_id"]]}).status_code==422
