from io import BytesIO
import json
from pathlib import Path
import os
import socket
import subprocess
from threading import Thread
import time
from zipfile import ZipFile,ZIP_DEFLATED
import pytest
import uvicorn
from fastapi.testclient import TestClient
from app.main import app
from app.services.artifacts.artifact_manager_service import ArtifactManagerService

def test_isolated_preview_validates_archive_and_rejects_tampering(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    result=c.post("/revision-builder/develop",json={"title":"Study","cards":[{"subject":"Math","question":"2+2?","answer":"4"}],"grouped":True,"confirmed":True})
    assert result.status_code==200,result.text
    artifact=result.json()["artifact"]["artifact_id"]
    url="/revision-builder/"+artifact+"/preview"
    page=c.get(url)
    assert page.status_code==200,page.text
    assert "sandbox" in page.headers["content-security-policy"]
    assert "default-src 'none'" in page.headers["content-security-policy"]
    assert "<details>" in page.text
    path=ArtifactManagerService().get_artifact_path(artifact)
    with ZipFile(path) as z:
        members={n:z.read(n) for n in z.namelist()}
    members["index.html"]=b"<html><body>Changed</body></html>"
    with ZipFile(path,"w",ZIP_DEFLATED) as z:
        for name,value in members.items():z.writestr(name,value)
    assert c.get(url).status_code==422

@pytest.mark.skipif(os.name!="nt",reason="Windows Electron host acceptance")
def test_real_electron_preview_isolation(tmp_path,monkeypatch):
    root=Path(__file__).resolve().parents[1]/"lumira_desktop"
    executable=root/"node_modules"/"electron"/"dist"/"electron.exe"
    if not executable.is_file():pytest.skip("Electron development runtime missing")
    monkeypatch.chdir(tmp_path)
    sock=socket.socket()
    sock.bind(("127.0.0.1",0))
    sock.listen(16)
    port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(app,log_level="error",lifespan="off",access_log=False))
    thread=Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
    thread.start()
    try:
        until=time.monotonic()+15
        while not server.started and thread.is_alive() and time.monotonic()<until:time.sleep(.05)
        assert server.started
        run=subprocess.run([str(executable),str(root/"revision-browser-probe.cjs"),str(port),str(tmp_path/"electron-profile")],
            capture_output=True,text=True,timeout=60,env={k:v for k,v in os.environ.items() if k!="ELECTRON_RUN_AS_NODE"})
        assert run.returncode==0,run.stderr
        assert "REVISION_BROWSER_ISOLATION_OK" in run.stdout,run.stdout+run.stderr
    finally:
        server.should_exit=True
        thread.join(timeout=15)
        sock.close()
