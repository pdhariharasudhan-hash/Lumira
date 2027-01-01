import math
from fastapi.testclient import TestClient
from app.main import app
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.creator.v9_geometry_service import mesh

def test_parametric_mesh_and_export(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    for shape,volume in [("cuboid",60),("pyramid",20),("triangular_prism",30)]:
        payload={"shape":shape,"width":3,"depth":4,"height":5}
        response=c.post("/v9-creation/mesh",json=payload)
        assert response.status_code==200,response.text
        r=response.json()
        assert math.isclose(r["volume"],volume)
        assert r["closed_edge_check"] is True
        assert max(v[2] for v in r["vertices"])==5
    assert c.post("/v9-creation/mesh",json={**payload,"height":0}).status_code==422
    assert c.post("/v9-creation/mesh/export",json={**payload,"confirmed":False}).status_code==409
    response=c.post("/v9-creation/mesh/export",json={**payload,"confirmed":True})
    assert response.status_code==200,response.text
    r=response.json()
    identifier=r["artifact"]["artifact_id"]
    path=ArtifactManagerService().get_artifact_path(identifier)
    assert "v 3 0 0" in path.read_text()
    checked=c.get("/v9-creation/evidence/"+identifier)
    assert checked.status_code==200,checked.text
    assert checked.json()["actual_sha256"]==r["generated_sha256"] or checked.json()["integrity"]=="matched"
    assert checked.json()["integrity"] in {"matched","no_recorded_digest"}
    assert c.get("/v9-creation/evidence/missing").status_code==404

def test_evidence_detects_changed_binary_content(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    from app.services.desktop.revision_app_builder import RevisionAppBuilder
    r=RevisionAppBuilder().develop("Study",[{"subject":"Math","question":"2+2?","answer":"4"}],False)
    identifier=r["artifact"]["artifact_id"]
    c=TestClient(app)
    url="/v9-creation/evidence/"+identifier
    assert c.get(url).json()["integrity"]=="matched"
    path=ArtifactManagerService().get_artifact_path(identifier)
    path.write_bytes(b"changed")
    assert c.get(url).json()["integrity"]=="mismatch"
