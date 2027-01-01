from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.personal_os_service import PersonalMemory
from app.services.tasks.personal_todo_service import PersonalTodoService

def test_context_preview_is_nonpersistent_and_reviewed_commit(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    legacy=PersonalMemory().add("preference","Legacy","Likes diagrams",[],True)
    payload={"project":"Revision","source":"Approved notes","records":[
        {"kind":"project","title":"Plan","text":"Review fractions","historical":True},
        {"kind":"study","title":"Topic","text":"Study geometry","historical":False}]}
    prefix="/command-center"
    preview=c.post(prefix+"/import/preview",json=payload)
    assert preview.status_code==200,preview.text
    data=preview.json()
    assert [x["status"] for x in data["items"]]==["ready","ready"]
    assert len(PersonalMemory().list())==1
    apply={**payload,"preview_token":data["preview_token"],"selected":[0],"confirmed":False}
    assert c.post(prefix+"/import/apply",json=apply).status_code==409
    result=c.post(prefix+"/import/apply",json={**apply,"confirmed":True})
    assert result.status_code==200,result.text
    saved=result.json()["items"][0]
    assert saved["historical"] and saved["recall"] is False and saved["source"]=="Approved notes"
    assert c.get(prefix+"/memory",params={"project":"revision"}).json()["items"]==[saved]
    assert c.get(prefix+"/memory",params={"project":"other"}).json()["items"]==[]
    assert [r["id"] for r in PersonalMemory().list(recall_only=True)]==[legacy["id"]]
    assert c.post(prefix+"/import/apply",json={**apply,"confirmed":True}).status_code==422
    changed={**payload,"records":[{**payload["records"][0],"text":"Changed plan"}]}
    assert c.post(prefix+"/import/preview",json=changed).json()["items"][0]["status"]=="conflict"
    correct=prefix+"/memory/"+saved["id"]+"/correct"
    assert c.post(correct,json={"title":"Plan","text":"Updated plan","historical":False,"confirmed":False}).status_code==409
    fixed=c.post(correct,json={"title":"Plan","text":"Updated plan","historical":False,"confirmed":True})
    assert fixed.status_code==200,fixed.text
    assert fixed.json()["item"]["text"]=="Updated plan"
    assert fixed.json()["item"]["source"].startswith("User correction")
    assert c.post("/personal-os/memory/"+saved["id"]+"/remove",json={"confirmed":True}).status_code==200
    assert c.get(prefix+"/memory",params={"project":"revision"}).json()["items"]==[]

def test_dashboard_partial_results_and_no_memory_text(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    PersonalMemory().add("preference","Local record","private fixture content",[],False)
    c=TestClient(app)
    response=c.get("/command-center")
    assert response.status_code==200,response.text
    data=response.json()["sections"]
    assert {"tasks","projects","workflows","models","providers","notifications","activity","memory","health","resources"}==set(data)
    assert data["memory"]["data"]["count"]==1
    assert "private fixture content" not in response.text
    def broken(*args,**kwargs):raise OSError("test")
    monkeypatch.setattr(PersonalTodoService,"list",broken)
    changed=c.get("/command-center").json()["sections"]
    assert changed["tasks"]["status"]=="unavailable"
    assert changed["memory"]["status"]=="available"

def test_duplicate_content_under_different_title_is_flagged(tmp_path,monkeypatch):
    from app.services.personal.context_import_service import ContextImport
    monkeypatch.chdir(tmp_path)
    svc=ContextImport()
    body={"project":"Example","source":"Notes","records":[{"kind":"project","title":"Initial","text":"Review fractions","historical":True}]}
    p=svc.preview(**body)
    svc.apply(**body,preview_token=p["preview_token"],selected=[0])
    r=svc.preview("Example","Other notes",[{"kind":"project","title":"Renamed","text":"review  fractions","historical":True}])
    assert r["items"][0]["status"]=="duplicate"
    r=svc.preview("Different project","Other notes",[{"kind":"project","title":"Renamed","text":"review fractions","historical":True}])
    assert r["items"][0]["status"]=="ready"
