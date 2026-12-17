from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.personal.v9_assurance_service import backup_rehearsal
from pathlib import Path
import io,zipfile,hashlib

def test_selected_archive_is_rehearsed_and_excludes_unselected_data(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    PersonalMemory().add("study","Note","Original",[],False)
    StudyReview().add("Math","2+2","4")
    source=Path("memory/personal_os_memories.json")
    before=source.read_bytes()
    c=TestClient(app);url="/v9-assurance/selected-backup"
    items=c.get(url).json()["items"]
    assert any(x["store"]==source.name and x["status"]=="healthy" for x in items)
    payload={"stores":[source.name],"confirmed":True}
    assert c.post(url,json={**payload,"confirmed":False}).status_code==409
    assert c.post(url,json={**payload,"stores":["../data.json"]}).status_code==422
    assert c.post(url,json={**payload,"stores":[source.name,source.name]}).status_code==422
    r=c.post(url,json=payload);assert r.status_code==200,r.text
    assert r.headers["x-backup-sha256"]==hashlib.sha256(r.content).hexdigest()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert set(z.namelist())=={source.name,"manifest.json"}
        assert z.read(source.name)==before
    assert backup_rehearsal(r.content)["schema_checked"]==1
    assert source.read_bytes()==before
    source.write_text('{"schema_version":1,"items":[{}]}',encoding="utf-8")
    assert c.post(url,json=payload).status_code==422
