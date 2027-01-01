from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.project_workshop_service import PROFILES
import pytest

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)

def test_goal_review(client):
    body={"objective":"Review notes","constraints":["Local only"],"criteria":[{"description":"Check headings","status":"accepted","evidence":"User reviewed"},{"description":"Check figures","status":"pending","evidence":""}],"confirmed":True}
    url="/v9-tools/goal-review"
    assert client.post(url,json={**body,"confirmed":False}).status_code==409
    r=client.post(url,json=body);assert r.status_code==200,r.text
    assert r.json()["accepted_count"]==1 and not r.json()["independently_verified"]
    body["criteria"][0]["evidence"]=" "
    assert client.post(url,json=body).status_code==422
    body["criteria"][0]["evidence"]="Reviewed"
    body["criteria"][1]["description"]=" check headings "
    assert client.post(url,json=body).status_code==422

def test_handoff_rechecks_constraints(client):
    rows=[{"id":p[0],"method":p[2],"minutes":20,"cost":0,"quality":3,"reusability":3,"automation":1,"complexity":2,"tools":["notes"]} for p in PROFILES]
    rows[0]["tools"]=["missing"]
    comparison={"objective":"Review notes","priority":"balanced","available_tools":["notes"],"max_minutes":30,"max_cost":0,"candidates":rows,"confirmed":True}
    body={"comparison":comparison,"selected":"balanced","milestones":[{"title":"Review","acceptance":"Check notes"},{"title":"Summarize","acceptance":"Review summary"}],"confirmed":True}
    url="/v9-tools/approach-handoff"
    r=client.post(url,json=body);assert r.status_code==200,r.text
    assert r.json()["milestones"][1]["depends_on"]==["M1"] and not r.json()["execution_started"]
    assert client.post(url,json={**body,"selected":rows[0]["id"]}).status_code==422
    assert client.post(url,json={**body,"confirmed":False}).status_code==409
    check=client.post("/v9-tools/approach-check",json={**body,"check_id":"geometry"})
    assert check.status_code==200,check.text
    assert check.json()["check"]["status"]=="passed" and check.json()["duration_within_limit"]
    assert not check.json()["draft"]["feasibility_independently_verified"]
    assert client.post("/v9-tools/approach-check",json={**body,"selected":rows[0]["id"],"check_id":"geometry"}).status_code==422
    plan=client.post("/v9-tools/approach-check-plan",json={**body,"check_ids":["geometry","study"]})
    assert plan.status_code==200,plan.text
    assert plan.json()["all_checks_passed"] and plan.json()["remaining_checks"]==[]
    assert [r["id"] for r in plan.json()["checks"]]==["geometry","study"]
    assert client.post("/v9-tools/approach-check-plan",json={**body,"check_ids":["geometry","geometry"]}).status_code==422
    assert client.post("/v9-tools/approach-check-plan",json={**body,"check_ids":["untrusted"]}).status_code==422

@pytest.mark.parametrize("language,source,valid",[("python","x = 1",True),("python","def broken(",False),("python","return 1",False),("json",'{"a":1}',True),("json",'{"a":1,"a":2}',False),("json",'NaN',False),("json",'[}',False)])
def test_static_review(client,language,source,valid):
    r=client.post("/v9-tools/static-review",json={"language":language,"source":source,"confirmed":True})
    assert r.status_code==200,r.text
    assert r.json()["syntax_valid"] is valid and r.json()["executed"] is False
