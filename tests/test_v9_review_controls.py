from fastapi.testclient import TestClient
from app.main import app
from app.services.modes.ai_mode_service import AIModeService
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.providers.provider_access_policy_service import ProviderAccessPolicyService,ProviderAccessDenied
from app.services.personal import v9_model_probe as model
from app.services.personal.v9_review_team import review_team
import pytest

@pytest.fixture
def client(monkeypatch,tmp_path):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)

def test_privacy_restrict(client):
    mode=AIModeService()
    mode.set_cloud_enabled(True)
    autonomy=AutonomyPermissionService()
    autonomy.set_permission("workflow.run",True)
    url="/v9-tools/privacy-controls"
    data=client.get(url).json()
    assert data["mode"]["external_providers_allowed"]
    body={"review_token":data["review_token"],"confirmed":True}
    assert client.post(url+"/restrict",json={**body,"confirmed":False}).status_code==409
    mode.set("cloud")
    assert client.post(url+"/restrict",json=body).status_code==422
    body["review_token"]=client.get(url).json()["review_token"]
    r=client.post(url+"/restrict",json=body);assert r.status_code==200,r.text
    assert mode.get()["mode"]=="offline" and not mode.get()["cloud_enabled"]
    with pytest.raises(ProviderAccessDenied):ProviderAccessPolicyService().authorize(object())
    r=client.post(url+"/revoke-autonomy",json={"confirmed":True});assert r.status_code==200,r.text
    assert r.json()["revoked"] and not autonomy.authorize("workflow.run",autonomous=True)["allowed"]

def test_model_probe(client,monkeypatch):
    monkeypatch.setattr(model.ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    monkeypatch.setattr(model,"model_readiness",lambda p,m:{"model_listed":True})
    from app.services.personal.local_operations_service import LocalResourceControl
    monkeypatch.setattr(LocalResourceControl,"paused",lambda self:False)
    calls=[]
    def fake(port,name):
        calls.append((port,name))
        return {"choices":[{"message":{"content":"ready"}}],"usage":{"prompt_tokens":3,"completion_tokens":1,"total_tokens":4,"unexpected":"secret"}}
    monkeypatch.setattr(model,"_request",fake)
    url="/v9-tools/model-probe";body={"provider":"lm_studio","expected":"demo","confirmed":True}
    assert client.post(url,json={**body,"confirmed":False}).status_code==409 and not calls
    r=client.post(url,json=body);assert r.status_code==200,r.text
    assert r.json()["inference_verified"] and r.json()["usage"]=={"prompt_tokens":3,"completion_tokens":1,"total_tokens":4}
    assert calls==[(1234,"demo")]
    AIModeService().set("cloud")
    assert client.post(url,json=body).json()["status"]=="local_provider_blocked"
    assert len(calls)==1
    AIModeService().set("offline")
    monkeypatch.setattr(LocalResourceControl,"paused",lambda self:True)
    assert client.post(url,json=body).json()["status"]=="deferred_by_local_inference_gate"
    assert len(calls)==1

def test_role_coordination(client):
    url="/v9-tools/review-team"
    assert client.post(url,json={"roles":["engineering"],"confirmed":False}).status_code==409
    r=client.post(url,json={"roles":["engineering","knowledge"],"confirmed":True});assert r.status_code==200,r.text
    assert r.json()["all_passed"] and [x["role"] for x in r.json()["reports"]]==["engineering","knowledge"]
    assert client.post(url,json={"roles":["untrusted"],"confirmed":True}).status_code==422

def test_role_stops_on_failure(monkeypatch):
    import app.services.personal.v9_review_team as team
    seen=[]
    def fail(identifier):
        seen.append(identifier)
        return {"id":identifier,"status":"failed"}
    monkeypatch.setattr(team,"run_check",fail)
    result=review_team(["engineering","knowledge"])
    assert seen==["geometry"] and not result["all_passed"] and result["reports"][1]["status"]=="not_started"


def test_fixed_synthetic_http_contract():
    import json
    from http.server import HTTPServer,BaseHTTPRequestHandler
    from threading import Thread
    seen=[]
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.path,body,self.headers.get("Authorization")))
            result=b'{"choices":[{"message":{"content":"ready"}}],"usage":{"total_tokens":4}}'
            self.send_response(200)
            self.send_header("Content-Length",str(len(result)))
            self.end_headers()
            self.wfile.write(result)
    server=HTTPServer(("127.0.0.1",0),Handler)
    worker=Thread(target=server.serve_forever,daemon=True)
    worker.start()
    try:
        assert model._request(server.server_port,"fixture")["usage"]["total_tokens"]==4
        path,body,auth=seen[0]
        assert path=="/v1/chat/completions" and auth is None
        assert body["messages"]==[{"role":"user","content":"Reply with the word ready."}]
        assert body["max_tokens"]==8
    finally:
        server.shutdown();server.server_close();worker.join(timeout=2)
