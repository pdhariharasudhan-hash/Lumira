import shutil
import socket
import subprocess
import time
from pathlib import Path
from threading import Thread

import pytest
import uvicorn

def test_study_grid_over_actual_desktop_proxy(tmp_path,monkeypatch):
    from app.main import app
    node=shutil.which("node")
    if not node:
        pytest.skip("Node is required for desktop proxy acceptance")
    script=Path(__file__).resolve().parents[1]/"lumira_desktop"/"study-grid-http-probe.cjs"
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
        while not server.started and thread.is_alive() and time.monotonic()<until:
            time.sleep(.05)
        assert server.started
        result=subprocess.run([node,str(script),str(port)],capture_output=True,text=True,timeout=30)
        assert result.returncode==0,result.stderr
        assert "STUDY_GRID_PROXY_OK" in result.stdout
    finally:
        server.should_exit=True
        thread.join(timeout=15)
        sock.close()
