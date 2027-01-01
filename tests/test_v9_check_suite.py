from fastapi.testclient import TestClient
from app.main import app
from app.services.personal import v9_check_suite as suite

def test_fixed_suite_and_failure_reporting(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    path="/v9-assurance/check-suite"
    r=c.get(path);assert r.status_code==200
    ids=[x["id"] for x in r.json()["checks"]]
    assert set(ids)=={"smoke","geometry","memory","study","backup","dependencies"}
    assert c.post(path+"/smoke",json={"confirmed":False}).status_code==409
    assert c.post(path+"/unknown",json={"confirmed":True}).status_code==404
    for identifier in ids:
        r=c.post(path+"/"+identifier,json={"confirmed":True})
        assert r.status_code==200,r.text
        data=r.json()
        assert data["status"]=="passed",data
        assert data["duration_ms"]>=0 and data["cases"]
    assert not (tmp_path/"memory"/"personal_os_memories.json").exists()
    monkeypatch.setitem(suite.CHECKS,"geometry",("Test failure","unit",lambda:[{"name":"Fixture failure","passed":False}]))
    r=c.post(path+"/geometry",json={"confirmed":True}).json()
    assert r["status"]=="failed" and r["cases"][0]["passed"] is False
