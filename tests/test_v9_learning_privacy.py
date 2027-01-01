from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import ContextImport
from app.services.personal.project_workshop_service import ComponentInventory

def test_study_review_and_stale_attempt(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app);base="/v9-tools/study"
    payload={"subject":"Math","question":"6 times 7","answer":"42","confirmed":True}
    assert c.post(base,json={**payload,"confirmed":False}).status_code==409
    r=c.post(base,json=payload);assert r.status_code==200,r.text
    card=r.json()["card"];assert "answer" not in card
    assert c.post(base,json=payload).status_code==422
    path=base+"/"+card["id"]
    attempt=c.post(path+"/attempt",json={"response":"41","revision":1,"confirmed":True}).json()
    assert not attempt["matched"] and attempt["reference_answer"]=="42"
    assert c.post(path+"/attempt",json={"response":"42","revision":1,"confirmed":True}).status_code==422
    attempt=c.post(path+"/attempt",json={"response":"42","revision":2,"confirmed":True}).json()
    assert attempt["matched"] and attempt["card"]["streak"]==1
    overview=c.get(base).json();assert overview["subjects"][0]["attempts"]==2 and overview["subjects"][0]["correct"]==1
    assert "answer" not in overview["cards"][0]
    assert c.post(path+"/remove",json={"revision":3,"confirmed":True}).status_code==200
    assert c.get(base).json()["cards"]==[]

def test_privacy_export_and_recall_isolation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);base="/v9-tools/privacy"
    r=PersonalMemory().add("study","Topic","Fractions",[],True)
    other=PersonalMemory().add("project","Other","Private unrelated",[],False)
    data={"project":"Study","source":"Notes","records":[{"kind":"study","title":"Historical","text":"Old lesson","historical":True}]}
    p=ContextImport().preview(**data)
    scoped=ContextImport().apply(**data,preview_token=p["preview_token"],selected=[0])["items"][0]
    overview=c.get(base);assert "Private unrelated" not in overview.text
    assert c.post(base+"/"+r["id"]+"/recall",json={"enabled":False,"confirmed":True}).status_code==200
    assert PersonalMemory().list(recall_only=True)==[]
    assert c.post(base+"/"+scoped["id"]+"/recall",json={"enabled":True,"confirmed":True}).status_code==422
    assert c.post(base+"/export",json={"ids":[r["id"]],"confirmed":False}).status_code==409
    exported=c.post(base+"/export",json={"ids":[r["id"]],"confirmed":True})
    assert exported.status_code==200 and exported.headers["cache-control"]=="no-store"
    assert [x["id"] for x in exported.json()["items"]]==[r["id"]]
    assert other["text"] not in exported.text

def test_recorded_stock_comparison(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app)
    row=ComponentInventory().save(None,None,name="Paper",model="A4",quantity=3,specifications="White",location="Shelf",projects=[])
    req={"component_id":row["id"],"quantity":2}
    payload={"ideas":[{"title":"Study cards","requirements":[req]},{"title":"More cards","requirements":[req,req]}]}
    r=c.post("/v9-tools/idea-stock",json=payload)
    assert r.status_code==200,r.text
    assert r.json()["ideas"][0]["stock_match"] is True
    assert r.json()["ideas"][1]["requirements"][0]["shortfall"]==1
    assert ComponentInventory().list()[0]["quantity"]==3
