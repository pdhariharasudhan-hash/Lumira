from fastapi.testclient import TestClient
from app.main import app
from app.services.personal import v9_local_readiness as readiness
from datetime import UTC,datetime,timedelta
import pytest

@pytest.mark.parametrize("provider,document,expected",[("ollama",{"models":[{"name":"demo:latest"}]},"demo"),("lm_studio",{"data":[{"id":"demo"}]},"demo"),("llama_cpp",{"data":[{"id":"demo.gguf"}]},"demo.gguf")])
def test_readiness(provider,document,expected,monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    seen=[]
    def response(port,path):
        seen.append((port,path))
        return document
    monkeypatch.setattr(readiness,"read_models",response)
    c=TestClient(app);url="/v9-tools/model-readiness"
    body={"provider":provider,"expected":expected,"confirmed":True}
    assert c.post(url,json={**body,"confirmed":False}).status_code==409 and not seen
    r=c.post(url,json=body);assert r.status_code==200,r.text
    assert r.json()["model_listed"] and not r.json()["inference_verified"]
    assert seen==[readiness.ENDPOINTS[provider][:2]]
    assert c.post(url,json={**body,"expected":"missing"}).json()["status"]=="model_not_listed"
    assert c.post(url,json={**body,"provider":"http://example.com"}).status_code==422

def test_unavailable(monkeypatch):
    def fail(*args):raise OSError()
    monkeypatch.setattr(readiness,"read_models",fail)
    assert readiness.model_readiness("ollama","demo")["status"]=="unavailable_or_invalid_response"

def test_call_calendar(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    start=datetime.now(UTC)+timedelta(days=2)
    body={"label":"Review notes","start_at":start.isoformat(),"minutes":15,"confirmed":True}
    url="/v9-tools/call-reminder"
    assert c.post(url,json={**body,"confirmed":False}).status_code==409
    r=c.post(url,json=body);assert r.status_code==200,r.text
    assert r.json()["event"]["title"]=="Call: Review notes" and not r.json()["call_started"]
    assert c.post(url,json={**body,"start_at":"2020-01-01T10:00:00+00:00"}).status_code==422
    assert readiness.CalendarService().list(start.isoformat(),(start+timedelta(hours=1)).isoformat())[0]["event_id"]==r.json()["event"]["event_id"]


def test_http_read_models():
    from http.server import HTTPServer,BaseHTTPRequestHandler
    from threading import Thread
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path=="/v1/models" and self.headers.get("Authorization") is None
            body=b'{"data":[{"id":"fixture"}]}'
            self.send_response(200)
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    server=HTTPServer(("127.0.0.1",0),Handler)
    worker=Thread(target=server.serve_forever,daemon=True)
    worker.start()
    try:
        assert readiness.read_models(server.server_port,"/v1/models")=={"data":[{"id":"fixture"}]}
    finally:
        server.shutdown();server.server_close();worker.join(timeout=2)


def test_local_inbox_alert(monkeypatch,tmp_path):
    from app.services.reminders.reminder_service import ReminderService
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    start=datetime.now(UTC)+timedelta(days=2)
    body={"label":"Review notes","start_at":start.isoformat(),"confirmed":True}
    url="/v9-tools/call-alert"
    assert c.post(url,json={**body,"confirmed":False}).status_code==409
    r=c.post(url,json=body);assert r.status_code==200,r.text
    row=r.json()["reminder"]
    assert row["message"]=="Call: Review notes" and row["status"]=="pending"
    assert ReminderService().due(start-timedelta(seconds=1))["reminders"]==[]
    due=ReminderService().due(start+timedelta(seconds=1))
    assert due["success"] and due["reminders"][0]["id"]==row["id"]
    assert due["reminders"][0]["notification_id"]
    assert ReminderService().due(start+timedelta(seconds=2))["reminders"]==[]
