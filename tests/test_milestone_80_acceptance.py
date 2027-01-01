import ctypes
import hashlib
import io
import json
import os
from zipfile import ZipFile
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.desktop.companion_service import Companion

@pytest.mark.skipif(os.name!="nt",reason="Native Windows desktop required")
def test_owned_native_window_lifecycle_interaction_observation_and_automation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(app)
    assert client.post("/desktop-tools/companion",json={"confirmed":False}).status_code==409
    started=client.post("/desktop-tools/companion",json={"confirmed":True})
    assert started.status_code==200,started.text
    body=started.json()
    url="/desktop-tools/companion/"+body["session_id"]
    hwnd=body["view"]["window_id"]
    # Verify the window independently against the operating system.
    pid=ctypes.c_ulong()
    user32=ctypes.windll.user32
    user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd),ctypes.byref(pid))
    assert user32.IsWindow(ctypes.c_void_p(hwnd)) and user32.IsWindowVisible(ctypes.c_void_p(hwnd))
    assert pid.value==body["pid"] and pid.value!=os.getpid()
    try:
        assert client.get("/desktop-tools/companion").json()["session_id"]==body["session_id"]
        assert client.post("/desktop-tools/companion",json={"confirmed":True}).status_code==422
        assert client.get("/desktop-tools/companion/not-owned").status_code==404
        assert client.post(url+"/interact",json={"action":"set","text":"Study algebra","confirmed":False}).status_code==409
        state=client.post(url+"/interact",json={"action":"set","text":"Study algebra","confirmed":True}).json()["view"]
        assert state["text"]=="Study algebra"
        counted=client.post(url+"/interact",json={"action":"count","confirmed":True}).json()["view"]
        assert counted["displayed_status"]=="Words: 2"
        observed=client.get(url).json()["view"]
        assert observed["window_id"]==hwnd
        assert {w["role"] for w in observed["widgets"] if w["visible"]}=={"heading","editable_text","button","status"}
        assert observed["word_count"]==2
        steps=[{"action":"set","text":"Read"},{"action":"append","text":" and recall"},{"action":"count"},{"action":"assert_word_count","expected":3}]
        assert client.post(url+"/automate",json={"steps":steps,"confirmed":False}).status_code==409
        assert client.post(url+"/automate",json={"steps":[steps[0],{"action":"shell"}],"confirmed":True}).status_code==422
        assert client.get(url).json()["view"]["text"]=="Study algebra"
        applied=client.post(url+"/automate",json={"steps":steps,"confirmed":True}).json()
        assert applied["success"] and applied["remaining"]==0
        assert applied["view"]["text"]=="Read and recall" and applied["view"]["displayed_status"]=="Words: 3"
        failed=client.post(url+"/automate",json={"steps":[{"action":"assert_word_count","expected":99},{"action":"append","text":" unwanted"}],"confirmed":True}).json()
        assert failed["success"] is False and failed["remaining"]==1
        assert client.get(url).json()["view"]["text"]=="Read and recall"
    finally:
        closed=client.post(url+"/close",json={"confirmed":True})
        assert closed.status_code==200,closed.text
    assert not user32.IsWindow(ctypes.c_void_p(hwnd))
    assert client.get(url).status_code==404

def test_local_git_build_test_release_artifact(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    url="/desktop-tools/release"
    payload={"title":"Algebra <revision>","notes":"Study x & y. <script>inert text</script>","confirmed":True}
    assert c.post(url,json={**payload,"confirmed":False}).status_code==409
    response=c.post(url,json=payload)
    assert response.status_code==200,response.text
    result=response.json()
    assert result["success"] and result["tests_passed"]==4
    assert result["deployment"]=="local_artifact_and_preview" and result["remote_pushed"] is False
    assert len(result["source_commit"])==40 and len(result["release_commit"])==40
    assert result["source_commit"]!=result["release_commit"]
    content=c.get("/artifacts/"+result["artifact"]["artifact_id"]+"/content").content
    with ZipFile(io.BytesIO(content)) as z:
        assert z.testzip() is None
        assert set(z.namelist())=={"index.html","source.json","release.json","history.bundle"}
        page=z.read("index.html")
        assert b"&lt;script&gt;" in page and b"<script>" not in page
        assert json.loads(z.read("source.json"))["title"]==payload["title"]
        manifest=json.loads(z.read("release.json"))
        assert manifest["sha256"]==hashlib.sha256(page).hexdigest()
        assert manifest["release_commit"]==result["release_commit"]
        bundle=tmp_path/"history.bundle"
        bundle.write_bytes(z.read("history.bundle"))
    import subprocess
    clone=tmp_path/"restored"
    proc=subprocess.run(["git","-c","core.hooksPath="+str(tmp_path/"no-hooks"),"clone","--branch","main",str(bundle),str(clone)],capture_output=True,timeout=20)
    assert proc.returncode==0,proc.stderr
    head=subprocess.run(["git","-C",str(clone),"rev-parse","HEAD"],capture_output=True,text=True,timeout=10,check=True)
    assert head.stdout.strip()==result["release_commit"]
    assert (clone/"index.html").read_bytes()==page
    preview=c.get("/desktop-tools/release/"+result["artifact"]["artifact_id"]+"/preview")
    assert preview.status_code==200 and preview.content==page
    assert "sandbox" in preview.headers["content-security-policy"]
