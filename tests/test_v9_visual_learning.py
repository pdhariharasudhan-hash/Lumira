from io import BytesIO
import base64
from PIL import Image,ImageDraw
from fastapi.testclient import TestClient
from app.main import app
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.personal import v9_visual_learning as visual
import pytest

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)

def fixture_png():
    image=Image.new("RGB",(128,128),"white")
    d=ImageDraw.Draw(image);d.rectangle((10,10,29,29),fill="black");d.ellipse((55,15,84,44),fill="blue")
    d.rectangle((10,65,49,79),fill="red")
    b=BytesIO();image.save(b,format="PNG");return base64.b64encode(b.getvalue()).decode()

def test_diagram_evidence(client):
    body={"image_base64":fixture_png(),"question":"square","confirmed":True}
    url="/v9-tools/diagram-review"
    assert client.post(url,json={**body,"confirmed":False}).status_code==409
    r=client.post(url,json=body);assert r.status_code==200,r.text
    data=r.json();assert data["answer"]==1 and data["counts"]["circle"]==1 and data["counts"]["rectangle"]==1
    assert data["evidence_ids"]==["S1"] and data["objects"][0]["box"]=={"x":10,"y":10,"width":20,"height":20}
    assert client.post(url,json={**body,"image_base64":"invalid"}).status_code==422
    assert client.post(url,json={**body,"question":"person"}).status_code==422

def test_visual_handoff(client):
    body={"image_base64":fixture_png(),"question":"total","confirmed":True}
    url="/v9-tools/visual-lesson"
    AutonomyPermissionService().set_action_level(3,None)
    assert client.post(url,json=body).status_code==422
    AutonomyPermissionService().set_action_level(4,3)
    r=client.post(url,json=body);assert r.status_code==200,r.text
    d=r.json();assert d["complete"] and d["questions"][0]["answer"]==3
    assert d["roles"][0]["output_sha256"]==d["roles"][1]["input_sha256"]
    assert d["questions"][0]["evidence_ids"]==["S1","S2","S3"]

def test_mid_handoff_restriction(client,monkeypatch):
    AutonomyPermissionService().set_action_level(4,None)
    original=visual.diagram_review
    def lowered(*args):
        report=original(*args)
        AutonomyPermissionService().set_action_level(3,4)
        return report
    monkeypatch.setattr(visual,"diagram_review",lowered)
    r=client.post("/v9-tools/visual-lesson",json={"image_base64":fixture_png(),"question":"total","confirmed":True})
    assert r.status_code==200 and not r.json()["complete"] and not r.json()["questions"]

def test_code_handoff(client):
    url="/v9-tools/code-lesson"
    body={"source":"return 1","language":"python","confirmed":True}
    r=client.post(url,json=body);assert r.status_code==200,r.text
    d=r.json();assert d["complete"] and not d["diagnostic"]["syntax_valid"] and not d["diagnostic"]["executed"]
    assert "line 1" in d["steps"][0]["task"]
    r=client.post(url,json={**body,"source":"assert True"})
    assert r.status_code==200 and any("Assertions" in x["evidence"] for x in r.json()["steps"])
    r=client.post(url,json={**body,"language":"json","source":"{}"})
    assert r.status_code==200 and "runtime correctness not verified" in r.json()["steps"][0]["evidence"]
