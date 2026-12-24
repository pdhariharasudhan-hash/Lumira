from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.v9_workspace_improvements import WorkspaceImprovements,DEFAULT
from app.services.personal.v9_assurance_service import backup_rehearsal
import pytest

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)

def test_review_apply_and_rollback(client):
    root="/v9-tools/workspace-improvements"
    original=client.get(root).json()
    assert original["current"]["settings"]==DEFAULT
    assert not WorkspaceImprovements().store.path.exists()
    body={"settings":{"width":75,"lightweight":True,"swipe":True,"swipe_threshold":100}}
    review=client.post(root+"/preview",json=body).json()
    assert review["can_apply"] and len(review["diff"])==4 and all(review["checks"].values())
    assert not WorkspaceImprovements().store.path.exists()
    apply={**body,"preview_token":review["preview_token"],"confirmed":True}
    assert client.post(root+"/apply",json={**apply,"confirmed":False}).status_code==409
    r=client.post(root+"/apply",json=apply);assert r.status_code==200,r.text
    assert r.json()["current"]["revision"]==2 and r.json()["current"]["settings"]==body["settings"]
    assert client.post(root+"/apply",json=apply).status_code==422
    rollback=client.post(root+"/preview",json={"restore":1}).json()
    r=client.post(root+"/apply",json={"restore":1,"preview_token":rollback["preview_token"],"confirmed":True})
    assert r.status_code==200,r.text
    assert r.json()["current"]["settings"]==DEFAULT and r.json()["current"]["revision"]==3
    assert len(client.get(root).json()["history"])==3

def test_invalid_and_stale_preview(client):
    root="/v9-tools/workspace-improvements"
    assert client.post(root+"/preview",json={"settings":{**DEFAULT,"width":73}}).status_code==422
    assert client.post(root+"/preview",json={"settings":{**DEFAULT,"shell":"arbitrary"}}).status_code==422
    assert client.post(root+"/preview",json={"restore":2}).status_code==422
    assert not client.post(root+"/preview",json={"settings":DEFAULT}).json()["can_apply"]
    body={"settings":{**DEFAULT,"width":80}}
    r=client.post(root+"/preview",json=body).json()
    assert client.post(root+"/apply",json={"settings":{**DEFAULT,"width":85},"preview_token":r["preview_token"],"confirmed":True}).status_code==422

def test_reviewed_store_backup(client):
    root="/v9-tools/workspace-improvements";body={"settings":{**DEFAULT,"width":90}}
    p=client.post(root+"/preview",json=body).json()
    assert client.post(root+"/apply",json={**body,"preview_token":p["preview_token"],"confirmed":True}).status_code==200
    name="v9_workspace_improvements.json"
    result=client.post("/v9-assurance/selected-backup",json={"stores":[name],"confirmed":True})
    assert result.status_code==200,result.text
    assert backup_rehearsal(result.content)["schema_checked"]==1
