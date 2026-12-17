from datetime import UTC,datetime,timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.personal.v9_routines import Routines
import pytest

@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)

def level(client,n,expected=None):
    return client.post("/v9-tools/action-level",json={"level":n,"expected":expected,"confirmed":True})

def create(client,checks,due=None):
    due=due or datetime.now(UTC)-timedelta(seconds=1)
    r=client.post("/v9-tools/routines",json={"title":"Local review","checks":checks,"due_at":due.isoformat(),"confirmed":True})
    assert r.status_code==200,r.text
    return r.json()["item"]

def action(client,row,command,confirmed=True):
    return client.post("/v9-tools/routines/"+row["id"],json={"revision":row["revision"],"action":command,"confirmed":confirmed})

def test_policy_and_routine(client):
    p=AutonomyPermissionService()
    p.set_permission("workflow.run",True)
    assert p.authorize("workflow.run",autonomous=True)["allowed"]
    row=create(client,["geometry","study"])
    assert action(client,row,"run-next").status_code==422
    assert level(client,3).status_code==200
    assert not p.authorize("workflow.run",autonomous=True)["allowed"]
    with pytest.raises(ValueError):p.set_permission("workflow.run",True)
    assert action(client,row,"run-next").status_code==422
    assert level(client,4,3).status_code==200
    assert level(client,5,3).status_code==422
    assert action(client,row,"run-next",False).status_code==409
    r=action(client,row,"run-next");assert r.status_code==200,r.text
    first=r.json()["item"]
    assert first["state"]=="ready" and first["results"][0]["status"]=="passed"
    assert action(client,row,"run-next").status_code==422
    paused=action(client,first,"pause").json()["item"]
    assert action(client,paused,"run-next").status_code==422
    ready=action(client,paused,"resume").json()["item"]
    complete=action(client,ready,"run-next").json()["item"]
    assert complete["state"]=="completed" and len(complete["results"])==2
    assert Routines().list()["items"][0]["state"]=="completed"
    assert level(client,5,4).status_code==200
    assert not p.authorize("workflow.run",autonomous=True)["allowed"]

def test_due_cancel_failure_and_recover(client,monkeypatch):
    assert level(client,3).status_code==200
    future=create(client,["geometry"],datetime.now(UTC)+timedelta(days=1))
    assert action(client,future,"run-next").status_code==422
    cancelled=action(client,future,"cancel").json()["item"]
    assert action(client,cancelled,"run-next").status_code==422
    import app.services.personal.v9_routines as mod
    monkeypatch.setattr(mod,"run_check",lambda k:{"id":k,"status":"failed","duration_ms":1})
    row=create(client,["geometry"])
    failed=action(client,row,"run-next").json()["item"]
    assert failed["state"]=="failed" and failed["results"][0]["status"]=="failed"
    row=create(client,["study"])
    def interrupt(data):
        rec=next(r for r in data["items"] if r["id"]==row["id"])
        rec["state"]="running"
    Routines().store.update(interrupt,Routines.default())
    paused=action(client,row,"recover").json()["item"]
    assert paused["state"]=="paused" and paused["interruptions"]==1 and paused["results"]==[]

def test_explicit_restriction_blocks_review_team(client):
    assert level(client,1).status_code==200
    assert client.post("/v9-tools/review-team",json={"roles":["engineering"],"confirmed":True}).status_code==422
    assert level(client,3,1).status_code==200
    assert client.post("/v9-tools/review-team",json={"roles":["engineering","knowledge"],"confirmed":True}).status_code==422
    assert client.post("/v9-tools/review-team",json={"roles":["knowledge"],"confirmed":True}).status_code==422
    assert client.post("/v9-tools/review-team",json={"roles":["engineering"],"confirmed":True}).status_code==200


def test_restrict_mid_team(client,monkeypatch):
    assert level(client,4).status_code==200
    import app.services.personal.v9_review_team as team
    seen=[]
    def check(k):
        seen.append(k)
        AutonomyPermissionService().set_action_level(3,4)
        return {"id":k,"status":"passed"}
    monkeypatch.setattr(team,"run_check",check)
    r=client.post("/v9-tools/review-team",json={"roles":["knowledge","engineering"],"confirmed":True})
    assert r.status_code==200,r.text
    assert seen==["memory"] and r.json()["reports"][1]["status"]=="not_started"
