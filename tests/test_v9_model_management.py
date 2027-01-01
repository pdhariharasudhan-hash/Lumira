from fastapi.testclient import TestClient
from app.main import app
from app.services.personal import v9_model_selection as selection
from app.services.personal import v9_model_probe as probe
from app.services.personal.v9_usage_history import Usage
from app.services.modes.ai_mode_service import AIModeService
from app.services.personal.local_operations_service import LocalResourceControl
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.conversation.conversation_provider_router import ConversationProviderRouter
import pytest

@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)

def test_model_selection_router(client,monkeypatch):
    monkeypatch.setattr(selection,"model_readiness",lambda p,m:{"model_listed":m=="fixture"})
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    monkeypatch.setattr(LocalResourceControl,"paused",lambda self:False)
    url="/v9-tools/model-selection"
    payload={"provider":"lm_studio","expected":"fixture","review_token":client.get(url).json()["review_token"],"confirmed":True}
    assert client.post(url,json={**payload,"confirmed":False}).status_code==409
    assert client.post(url,json={**payload,"expected":"missing"}).status_code==422
    r=client.post(url,json=payload);assert r.status_code==200,r.text
    assert not r.json()["inference_verified"]
    assert client.post(url,json=payload).status_code==422
    seen=[]
    def send(port,payload):
        seen.append((port,payload));return "Fixture reply"
    monkeypatch.setattr(selection.FixedLocalChat,"request",staticmethod(send))
    assert ConversationProviderRouter().chat("Review notes")=="Fixture reply"
    assert seen[0][0]==1234 and seen[0][1]["model"]=="fixture"
    assert seen[0][1]["messages"][-1]=={"role":"user","content":"Review notes"}
    AIModeService().set("cloud")
    assert client.post(url,json={**payload,"review_token":client.get(url).json()["review_token"]}).status_code==403
    assert len(seen)==1
    assert client.post(url+"/clear",json={"review_token":client.get(url).json()["review_token"],"confirmed":True}).json()["legacy_configuration_restored"]

def test_http_contract():
    from http.server import HTTPServer,BaseHTTPRequestHandler
    from threading import Thread
    import json
    seen=[]
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path,json.loads(self.rfile.read(int(self.headers["Content-Length"]))),self.headers.get("Authorization")))
            body=b'{"choices":[{"message":{"content":"fixture reply"}}]}'
            self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
    server=HTTPServer(("127.0.0.1",0),Handler)
    worker=Thread(target=server.serve_forever,daemon=True);worker.start()
    try:
        payload={"model":"fixture","messages":[{"role":"user","content":"Review notes"}]}
        assert selection.FixedLocalChat.request(server.server_port,payload)=="fixture reply"
        assert seen==[("/v1/chat/completions",payload,None)]
    finally:server.shutdown();server.server_close();worker.join(timeout=2)

def test_opt_in_usage(client,monkeypatch):
    result={"provider":"ollama","status":"responded","duration_ms":12.5,"usage":{"total_tokens":4},"model":"not retained","response":"not retained"}
    monkeypatch.setattr(probe,"probe",lambda *args:result.copy())
    url="/v9-tools/model-probe";body={"provider":"ollama","expected":"fixture","confirmed":True}
    assert not client.post(url,json=body).json()["recording"]["recorded"]
    assert Usage().review()["count"]==0
    assert client.post(url,json={**body,"record_usage":True}).json()["recording"]["recorded"]
    review=client.get("/v9-tools/probe-usage").json()
    assert review["tokens"]["total_tokens"]=={"sum":4,"samples":1}
    assert review["tokens"]["prompt_tokens"]["sum"] is None
    assert "model" not in review["items"][0] and "response" not in review["items"][0]
    assert review["spending"] is None and review["median_probe_ms"]==12.5
    assert client.post(url,json={**body,"record_usage":True}).status_code==200
    clear="/v9-tools/probe-usage/clear"
    assert client.post(clear,json={"review_token":review["review_token"],"confirmed":True}).status_code==422
    assert client.post(clear,json={"review_token":Usage().review()["review_token"],"confirmed":True}).json()["removed"]==2


def test_new_stores_participate_in_reviewed_backup(client):
    from app.services.personal.v9_routines import Routines
    from app.services.personal.v9_assurance_service import backup_rehearsal
    from datetime import datetime,UTC
    s=selection.Selection()
    s.clear(s.review()["review_token"])
    Usage().record({"provider":"ollama","status":"responded","duration_ms":1.5,"usage":{"total_tokens":3}})
    Routines().create("Review",datetime.now(UTC).isoformat(),["geometry"])
    names=["v9_local_model_selection.json","v9_probe_usage.json","v9_routines.json"]
    status=client.get("/v9-assurance/diagnostics").json()["stores"]
    assert all(any(r["store"]==name and r["status"]=="healthy" for r in status) for name in names)
    r=client.post("/v9-assurance/selected-backup",json={"stores":names,"confirmed":True})
    assert r.status_code==200,r.text
    assert backup_rehearsal(r.content)["schema_checked"]==3

def test_llama_cpp_model_selection_uses_fixed_loopback_server_port(client,monkeypatch):
    monkeypatch.setattr(selection,"model_readiness",lambda provider,model:{
        "model_listed": provider=="llama_cpp" and model=="fixture.gguf",
    })
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    monkeypatch.setattr(LocalResourceControl,"paused",lambda self:False)

    url="/v9-tools/model-selection"
    payload={
        "provider":"llama_cpp",
        "expected":"fixture.gguf",
        "review_token":client.get(url).json()["review_token"],
        "confirmed":True,
    }
    response=client.post(url,json=payload)
    assert response.status_code==200,response.text
    assert response.json()["model_listed"] is True
    assert response.json()["selection"]=={"schema_version":1,"provider":"llama_cpp","model":"fixture.gguf"}

    seen=[]
    monkeypatch.setattr(
        selection.FixedLocalChat,
        "request",
        staticmethod(lambda port,body: seen.append((port,body)) or "Fixture llama.cpp response"),
    )
    assert ConversationProviderRouter().chat("Hello from Lumira")=="Fixture llama.cpp response"
    assert seen[0][0]==8080
    assert seen[0][1]["model"]=="fixture.gguf"


def test_model_selection_rejects_non_loopback_provider_names(client):
    url="/v9-tools/model-selection"
    body={
        "provider":"http://example.test",
        "expected":"fixture",
        "review_token":client.get(url).json()["review_token"],
        "confirmed":True,
    }
    assert client.post(url,json=body).status_code==422
