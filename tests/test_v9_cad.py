import math
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.creator.v9_geometry_service import mesh
from app.services.creator.v9_cad_service import assembly, export_assembly, drawing

EXPECTED_VOLUME = {
    "cylinder": lambda w, d, h: math.pi * (min(w, d) / 2) ** 2 * h,
    "cone": lambda w, d, h: math.pi * (min(w, d) / 2) ** 2 * h / 3,
    "sphere": lambda w, d, h: 4 / 3 * math.pi * (min(w, d, h) / 2) ** 3,
    "torus": lambda w, d, h: 2 * math.pi ** 2 * (max(w, d) / 2) * (min(w, d) / 4) * (h / 4),
}

@pytest.mark.parametrize("shape", list(EXPECTED_VOLUME))
def test_curved_and_round_primitives(shape):
    m = mesh(shape, 6, 8, 10)
    assert m["success"] is True and m["closed_edge_check"] is True
    assert math.isclose(m["volume"], EXPECTED_VOLUME[shape](6, 8, 10), rel_tol=0.03)
    assert len(m["faces"]) > 0 and all(len(f) >= 3 for f in m["faces"])

def test_new_primitives_via_api(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    for shape in EXPECTED_VOLUME:
        r = c.post("/v9-creation/mesh", json={"shape": shape, "width": 6, "depth": 8, "height": 10})
        assert r.status_code == 200, r.text
    r = c.post("/v9-creation/primitive", json={"instruction": "sphere 6 x 8 x 10"})
    assert r.status_code == 200, r.text
    assert r.json()["shape"] == "sphere"
    bad = c.post("/v9-creation/primitive", json={"instruction": "sphere 6 x 8"})
    assert bad.status_code in (200, 422)  # service raises ValueError -> perform maps it

def test_invalid_primitive_rejected():
    with pytest.raises(ValueError):
        mesh("cylinder", 0, 8, 10)
    with pytest.raises(ValueError):
        mesh("mobius", 6, 8, 10)

def test_assembly_composition():
    parts = [
        {"shape": "cuboid", "width": 4, "depth": 4, "height": 2, "offset": [0, 0, 0]},
        {"shape": "cylinder", "width": 4, "depth": 4, "height": 3, "offset": [10, 0, 0]},
    ]
    a = assembly(parts)
    assert a["success"] and a["part_count"] == 2
    assert len(a["vertices"]) == 8 + 48
    assert a["volume"] == pytest.approx(32 + math.pi * 4 * 3, rel=1e-6)
    assert a["bounds"]["min"] == [0, 0, 0]
    assert a["bounds"]["max"][0] == pytest.approx(14)
    assert a["closed_edge_check"] is True

def test_assembly_validation():
    with pytest.raises(ValueError):
        assembly([])
    with pytest.raises(ValueError):
        assembly([{"shape": "cuboid", "width": 4, "depth": 4, "height": 2, "offset": [0, 0, 999]}])
    with pytest.raises(ValueError):
        assembly([{"shape": "unknown", "width": 4, "depth": 4, "height": 2}])

def test_assembly_api_and_export(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    parts = [{"shape": "cuboid", "width": 4, "depth": 4, "height": 2, "offset": [0, 0, 0]},
             {"shape": "sphere", "width": 4, "depth": 4, "height": 4, "offset": [8, 0, 0]}]
    r = c.post("/v9-creation/assembly", json={"parts": parts})
    assert r.status_code == 200, r.text
    assert r.json()["part_count"] == 2
    r = c.post("/v9-creation/assembly/export", json={"parts": parts, "confirmed": False})
    assert r.status_code == 409
    r = c.post("/v9-creation/assembly/export", json={"parts": parts, "confirmed": True})
    assert r.status_code == 200, r.text
    artifact = r.json()["artifact"]
    path = ArtifactManagerService().get_artifact_path(artifact["artifact_id"])
    content = path.read_text()
    assert "v 4 0 0" in content or "v 4 " in content
    assert "# parts:" in content

def test_technical_drawing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    payload = {"shape": "cylinder", "width": 6, "depth": 6, "height": 10, "view": "front"}
    r = c.post("/v9-creation/drawing", json={**payload, "confirmed": False})
    assert r.status_code == 409
    r = c.post("/v9-creation/drawing", json={**payload, "confirmed": True})
    assert r.status_code == 200, r.text
    svg = ArtifactManagerService().get_artifact_path(r.json()["artifact"]["artifact_id"]).read_text()
    assert svg.startswith("<svg") and "Not for manufacture" in svg and "10" in svg
    direct = drawing("torus", 8, 6, 4, view="top")
    assert direct["success"] and direct["projection"]["width"] == 8
    with pytest.raises(ValueError):
        drawing("cuboid", 4, 4, 4, view="back")
