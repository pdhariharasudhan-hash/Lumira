from datetime import datetime,timezone
from fastapi.testclient import TestClient
from app.main import app
from app.services.data.data_backup_service import DataBackupService
from app.services.personal.v9_assurance_service import weekly_review
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.personal.grid_puzzle_service import solve_board
import zipfile

def test_backup_rehearsal_preserves_live_data(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    root=tmp_path/"memory";root.mkdir()
    saved=root/"fixture.json";saved.write_text('{"old":true}',encoding="utf-8")
    archive=tmp_path/"backup.zip"
    DataBackupService(root).export_backup(archive)
    saved.write_text('{"new":true}',encoding="utf-8")
    c=TestClient(app);url="/v9-assurance/backup-rehearsal"
    def send(content,confirmed=True):
        return c.post(url,data={"confirmed":str(confirmed).lower()},files={"file":("backup.zip",content,"application/zip")})
    assert send(archive.read_bytes(),False).status_code==409
    r=send(archive.read_bytes());assert r.status_code==200,r.text
    assert r.json()["file_count"]==1 and r.json()["live_data_modified"] is False
    assert saved.read_text()=='{"new":true}'
    assert send(b"invalid").status_code==422
    with zipfile.ZipFile(archive,"a") as z:z.writestr("unlisted.json","{}")
    assert send(archive.read_bytes()).status_code==422
    assert saved.read_text()=='{"new":true}'

def test_weekly_review_uses_dates_and_current_state(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    service=PersonalTodoService()
    a=service.create("Previous task");b=service.create("This week");c=service.create("Later")
    service.set_deadline(a["task_id"],"2026-12-16")
    service.set_deadline(b["task_id"],"2026-12-19")
    service.set_deadline(c["task_id"],"2026-12-28")
    r=weekly_review(330,datetime(2026,12,17,10,tzinfo=timezone.utc))
    assert r["due_count"]==1 and r["overdue_count"]==1
    assert r["due_next_seven_days"][0]["title"]=="This week"
    assert r["current_status_counts"]["pending"]==3
    assert "all-time" in r["scope"]

def test_fixed_self_checks_report_real_failure(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);path="/v9-assurance/self-check"
    assert c.post(path,json={"confirmed":False}).status_code==409
    r=c.post(path,json={"confirmed":True}).json()
    assert r["success"] and len(r["checks"])==4
    monkeypatch.setattr("app.services.personal.v9_assurance_service.solve_board",lambda rows:{"state":"no_solution"})
    failed=c.post(path,json={"confirmed":True}).json()
    assert failed["success"] is False and failed["checks"][0]["status"]=="failed"
