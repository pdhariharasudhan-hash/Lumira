from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.personal_os_service import PersonalMemory
from app.services.data.data_backup_service import DataBackupService
from app.services.personal.v9_health_service import resource_review
from pathlib import Path
def test_local_health_and_real_resource_counters(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    PersonalMemory().add("study","Topic","Fixture",[],False)
    c=TestClient(app)
    r=c.get("/v9-assurance/diagnostics");assert r.status_code==200,r.text
    data=r.json()
    assert next(x for x in data["stores"] if x["store"]=="personal_os_memories.json")["status"]=="healthy"
    assert all(x["status"] in {"registered_not_probed","not_registered"} for x in data["providers"])
    assert "Fixture" not in r.text
    Path("memory/personal_os_memories.json").write_text('{"schema_version":1,"items":[{}]}',encoding="utf-8")
    report=c.get("/v9-assurance/diagnostics").json()
    assert report["status"]=="attention"
    assert next(x for x in report["stores"] if x["store"]=="personal_os_memories.json")["status"]=="invalid"
    metrics=c.get("/v9-assurance/resource-review").json()
    assert metrics["api_spending"]["value"] is None and metrics["token_usage"]["value"] is None
    assert metrics["cpu"]["system_percent"] is None or 0<=metrics["cpu"]["system_percent"]<=100
    assert metrics["memory"]["available"]

def test_backup_rehearsal_validates_known_schema_without_live_change(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    PersonalMemory().add("study","Topic","Original",[],False)
    root=Path("memory");archive=tmp_path/"backup.zip"
    DataBackupService(root).export_backup(archive)
    saved=root/"personal_os_memories.json"
    saved.write_text('{"schema_version":1,"items":[]}',encoding="utf-8")
    c=TestClient(app)
    def send():
        return c.post("/v9-assurance/backup-rehearsal",data={"confirmed":"true"},files={"file":("backup.zip",archive.read_bytes(),"application/zip")})
    r=send();assert r.status_code==200,r.text
    assert r.json()["schema_checked"]==1 and r.json()["live_data_modified"] is False
    assert saved.read_text()=='{"schema_version":1,"items":[]}'
    fixture=tmp_path/"invalid";fixture.mkdir()
    (fixture/"personal_os_memories.json").write_text('{"schema_version":1,"items":[{}]}')
    DataBackupService(fixture).export_backup(archive)
    assert send().status_code==422
    assert saved.read_text()=='{"schema_version":1,"items":[]}'
