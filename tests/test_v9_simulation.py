import math
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.creator.v9_simulation_service import simulate, svg_plot, SIMULATORS
from app.services.creator.v9_cad_service import assembly, import_obj, import_stl, print_check, export_assembly
from app.services.inventor.firmware_service import generate


def test_projectile():
    r = simulate("projectile", {"velocity": 20, "angle_deg": 45, "height": 0})
    assert math.isclose(r["range_m"], 20 * 20 * math.sin(math.radians(90)) / 9.81, rel_tol=1e-3)
    assert r["apex_height_m"] > 0 and len(r["trajectory"]) >= 2
    assert r["repeatable"] is True


def test_inclined_plane():
    sliding = simulate("inclined_plane", {"angle_deg": 30, "friction_coefficient": 0.1,
                                          "initial_velocity": 0, "slope_length": 10})
    assert sliding["sliding"] is True and sliding["velocity_at_bottom_m_s"] > 0
    stuck = simulate("inclined_plane", {"angle_deg": 10, "friction_coefficient": 1.0,
                                        "initial_velocity": 0, "slope_length": 10})
    assert stuck["sliding"] is False


def test_oscillator_and_circular():
    osc = simulate("harmonic_oscillator", {"mass": 1, "spring_constant": 100, "damping": 1,
                                          "amplitude": 0.1, "duration": 5})
    assert osc["regime"] == "underdamped" and osc["period_s"] > 0
    circ = simulate("circular_motion", {"radius": 2, "speed": 10})
    assert math.isclose(circ["period_s"], 2 * math.pi * 2 / 10, rel_tol=1e-6)
    with pytest.raises(ValueError):
        simulate("circular_motion", {"radius": 2})


def test_rc_transient():
    rc = simulate("rc_transient", {"resistance": 1000, "capacitance": 1e-6,
                                   "source_voltage": 5, "duration": 0.02})
    assert math.isclose(rc["time_constant_s"], 0.001)
    assert rc["trace"][-1][1] == pytest.approx(5 * (1 - math.exp(-20)), rel=1e-3)


def test_resistive_circuit():
    # V1 -- R1 -- node a -- R2 -- gnd ; also R3 a--gnd
    circuit = {"nodes": ["gnd", "a"], "elements": [
        {"type": "vsource", "a": "a", "b": "gnd", "volts": 10},
        {"type": "resistor", "a": "a", "b": "gnd", "ohm": 1000},
    ]}
    r = simulate("resistive_circuit", circuit)
    assert math.isclose(r["node_voltages"]["a"], 10.0)
    divider = {"nodes": ["gnd", "a"], "elements": [
        {"type": "vsource", "a": "gnd", "b": "a", "volts": -10},  # a is +10 via source orientation
        {"type": "resistor", "a": "a", "b": "gnd", "ohm": 2000},
    ]}
    # simpler: two-resistor divider needs a middle node
    div = {"nodes": ["gnd", "top", "mid"], "elements": [
        {"type": "vsource", "a": "top", "b": "gnd", "volts": 10},
        {"type": "resistor", "a": "top", "b": "mid", "ohm": 1000},
        {"type": "resistor", "a": "mid", "b": "gnd", "ohm": 1000},
    ]}
    r2 = simulate("resistive_circuit", div)
    assert math.isclose(r2["node_voltages"]["mid"], 5.0, rel_tol=1e-6)
    assert math.isclose(r2["node_voltages"]["top"], 10.0)
    with pytest.raises(ValueError):
        simulate("resistive_circuit", {"nodes": ["gnd"], "elements": []})


def test_diff_drive():
    r = simulate("diff_drive", {"linear_velocity": 1, "angular_velocity": 0,
                                "timestep": 0.1, "steps": 10, "x": 0, "y": 0, "theta": 0})
    assert math.isclose(r["final_pose"][0], 1.0, rel_tol=1e-6)
    turn = simulate("diff_drive", {"linear_velocity": 0, "angular_velocity": 1,
                                   "timestep": 0.1, "steps": 10})
    assert math.isclose(turn["final_pose"][2], 1.0, rel_tol=1e-6)


def test_simulate_validation_and_plot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    assert c.post("/v9-creation/simulate", json={"kind": "nope", "params": {}}).status_code in (200, 422)
    r = c.post("/v9-creation/simulate", json={"kind": "projectile",
                                              "params": {"velocity": 15, "angle_deg": 30}})
    assert r.status_code == 200, r.text
    assert r.json()["range_m"] > 0
    p = c.post("/v9-creation/simulate/plot", json={"kind": "projectile",
                    "params": {"velocity": 15, "angle_deg": 30}, "confirmed": False})
    assert p.status_code == 409
    p = c.post("/v9-creation/simulate/plot", json={"kind": "projectile",
                    "params": {"velocity": 15, "angle_deg": 30}, "confirmed": True})
    assert p.status_code == 200, p.text
    svg = __import__("app.services.artifacts.artifact_manager_service",
                     fromlist=["ArtifactManagerService"]).ArtifactManagerService().get_artifact_path(
        p.json()["artifact"]["artifact_id"]).read_text()
    assert "polyline" in svg and "computed, not animated" in svg


def test_assembly_mates():
    parts = [
        {"shape": "cuboid", "width": 4, "depth": 4, "height": 2, "offset": [0, 0, 0]},
        {"shape": "cuboid", "width": 2, "depth": 2, "height": 3, "offset": [50, 50, 50]},
    ]
    stacked = assembly(parts, [{"type": "stack", "part": 1, "target": 0}])
    p1 = stacked["parts"][1]
    # centered in x/y on part0, base sits on part0 top (z=2)
    assert p1["offset"][2] == 2
    assert stacked["bounds"]["max"][2] == pytest.approx(5)
    dist = assembly(parts, [{"type": "distance", "part": 1, "target": 0, "axis": "x", "value": 3}])
    assert dist["parts"][1]["offset"][0] == pytest.approx(7)  # part0 max x=4, +3 gap
    with pytest.raises(ValueError):
        assembly(parts, [{"type": "stack", "part": 1, "target": 1}])
    with pytest.raises(ValueError):
        assembly(parts, [{"type": "weld", "part": 1, "target": 0}])


def test_obj_import_export_roundtrip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from app.services.artifacts.artifact_manager_service import ArtifactManagerService
    exported = export_assembly([{"shape": "cuboid", "width": 2, "depth": 2, "height": 2}])
    path = ArtifactManagerService().get_artifact_path(exported["artifact"]["artifact_id"])
    content = path.read_text()
    imported = import_obj(content)
    assert imported["success"] and imported["vertex_count"] == 8
    assert math.isclose(imported["volume"], 8.0, rel_tol=1e-6)


def test_stl_import():
    stl = """solid t
facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 1 0 0
vertex 0 1 0
endloop
endfacet
endsolid t
"""
    with pytest.raises(ValueError):
        import_stl(stl)  # single triangle is not closed


def test_print_check():
    from app.services.creator.v9_geometry_service import mesh
    m = mesh("cuboid", 10, 10, 10)
    r = print_check(m)
    assert r["success"] and r["dimensions"] == [10, 10, 10]
    assert r["fits_220mm_build_volume"] is True
    assert r["closed_mesh"] is True


def test_firmware():
    ino = generate("esp32", {"led_pin": 2, "sensor_pin": 34, "project_name": "blink", "serial_baud": 115200})
    assert "void setup()" in ino["content"] and "#define LED_PIN 2" in ino["content"]
    assert ino["filename"] == "blink.ino"
    pico = generate("raspberry_pi_pico", {"led_pin": 25})
    assert "machine import Pin" in pico["content"] and pico["filename"].endswith(".py")
    with pytest.raises(ValueError):
        generate("esp32", {"led_pin": 99})
    with pytest.raises(ValueError):
        generate("arduino_due", {})
