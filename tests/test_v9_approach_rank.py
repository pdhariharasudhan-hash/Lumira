from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.project_workshop_service import PROFILES

def test_ranking_excludes_unconfirmed_tools_and_budget(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    rows=[{"id":p[0],"method":p[2],"minutes":20,"cost":0,"quality":3,"reusability":3,"automation":1,"complexity":2,"tools":["Notes"]} for p in PROFILES]
    rows[0]["minutes"]=5;rows[0]["tools"]=["Unavailable tool"]
    rows[1]["minutes"]=10
    rows[2]["cost"]=100
    rows[3]["quality"]=5
    payload={"objective":"Review school notes","priority":"speed","available_tools":["notes"],"max_minutes":30,"max_cost":0,"candidates":rows,"confirmed":True}
    url="/v9-tools/rank-approaches"
    assert c.post(url,json={**payload,"confirmed":False}).status_code==409
    r=c.post(url,json=payload);assert r.status_code==200,r.text
    result=r.json()
    assert result["recommendation"]=="efficient"
    assert not result["approaches"][0]["eligible"] and not result["approaches"][2]["eligible"]
    assert c.post(url,json={**payload,"priority":"quality"}).json()["recommendation"]=="highest_quality"
    assert c.post(url,json={**payload,"max_minutes":1}).json()["recommendation"] is None
    assert c.post(url,json={**payload,"candidates":[rows[0]]*6}).status_code==422
