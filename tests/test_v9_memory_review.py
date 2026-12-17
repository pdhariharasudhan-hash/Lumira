from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import ContextImport
from app.services.personal.v9_learning_privacy_service import StudyReview

def test_review_correction_and_revocation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    m=PersonalMemory()
    a=m.add("study","Angles","Original",["math"],True)
    b=m.add("goal","Read","Next",[],True)
    s=ContextImport();body={"project":"Geometry","source":"Notes","records":[{"kind":"study","title":"Historical","text":"Imported","historical":True}]}
    r=s.preview(**body);s.apply(**body,preview_token=r["preview_token"],selected=[0])
    StudyReview().add("Math","2+2","4")
    c=TestClient(app);base="/v9-tools"
    rows=c.get(base+"/memory-review?kind=study").json()["items"]
    row=next(x for x in rows if x["id"]==a["id"])
    payload={"revision_token":row["revision_token"],"title":"Updated angles","content":"Reviewed","tags":["geometry"],"confirmed":True}
    path=base+"/memory-review/"+a["id"]+"/correct"
    assert c.post(path,json={**payload,"confirmed":False}).status_code==409
    assert c.post(path,json=payload).status_code==200
    assert c.post(path,json=payload).status_code==422
    assert m.list("Reviewed")[0]["recall"] is False
    p=c.get(base+"/recall-revoke").json()
    assert p["count"]==1
    m.add("event","New","Record",[],True)
    assert c.post(base+"/recall-revoke",json={"preview_token":p["preview_token"],"confirmed":True}).status_code==422
    p=c.get(base+"/recall-revoke").json()
    r=c.post(base+"/recall-revoke",json={"preview_token":p["preview_token"],"confirmed":True})
    assert r.status_code==200,r.text
    assert r.json()["changed"]==2 and all(not x["recall"] for x in m.list())
    result=c.get(base+"/privacy-inventory").json()
    assert result["personal_memory"]["count"]==4 and result["personal_memory"]["scoped"]==1
    assert result["study_cards"]["count"]==1
    assert "Imported" not in str(result)
