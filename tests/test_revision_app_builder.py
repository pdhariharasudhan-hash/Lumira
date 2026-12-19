import hashlib
from io import BytesIO
import json
from zipfile import ZipFile
from fastapi.testclient import TestClient
from app.main import app
from app.services.desktop.revision_app_builder import RevisionAppBuilder

def test_requirement_driven_revision_and_verified_artifact(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    cards=[{"subject":"Science","question":"What is a circuit?","answer":"A closed conducting path."},
           {"subject":"Math","question":"6 x 7?","answer":"42"},
           {"subject":"Science","question":"<script>Example</script>","answer":"Inert & visible"}]
    payload={"title":"Revision <deck>","cards":cards,"grouped":True,"confirmed":True}
    url="/revision-builder/develop"
    assert client.post(url,json={**payload,"confirmed":False}).status_code==409
    response=client.post(url,json=payload)
    assert response.status_code==200,response.text
    result=response.json()
    assert result["success"] and not result["arbitrary_code_executed"]
    assert len(result["iterations"])==2
    assert result["iterations"][0]["checks"]["subject_sections"] is False
    assert result["iterations"][1]["passed"] is True
    content=client.get("/artifacts/"+result["artifact"]["artifact_id"]+"/content").content
    with ZipFile(BytesIO(content)) as archive:
        assert archive.testzip() is None
        page=archive.read("index.html")
        assert page.count(b"<details>")==3
        assert b"<script>" not in page and b"&lt;script&gt;" in page
        report=json.loads(archive.read("development-report.json"))
        assert report["sha256"]==hashlib.sha256(page).hexdigest()
        assert all(RevisionAppBuilder.verify(page.decode(),payload["title"],cards,True).values())
    compact=client.post(url,json={**payload,"grouped":False}).json()
    assert compact["success"] and len(compact["iterations"])==1

def test_invalid_duplicate_and_failed_output_never_publish(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    card={"subject":"Math","question":"2+2?","answer":"4"}
    payload={"title":"Test","cards":[card],"confirmed":True}
    url="/revision-builder/develop"
    assert c.post(url,json={**payload,"cards":[card,card]}).status_code==422
    assert c.post(url,json={**payload,"command":"not allowed"}).status_code==422
    monkeypatch.setattr(RevisionAppBuilder,"render",staticmethod(lambda *args:"<html><script></script></html>"))
    response=c.post(url,json=payload)
    assert response.status_code==200
    assert response.json()["success"] is False and response.json()["artifact"] is None
