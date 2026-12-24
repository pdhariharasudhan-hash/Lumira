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


def test_rlc_and_ac():
    rlc = simulate("rlc_transient", {"resistance": 10, "inductance": 0.1,
                                     "capacitance": 1e-6, "source_voltage": 5})
    assert rlc["regime"] in ("underdamped", "critically_damped", "overdamped")
    assert len(rlc["trace"]) == 60 and rlc["trace"][-1][1] > rlc["trace"][0][1]
    ac = simulate("ac_impedance", {"resistance": 100, "inductance": 0.01,
                                   "capacitance": 1e-6, "frequency_hz": 1591.55})
    assert ac["resonant_frequency_hz"] == pytest.approx(1591.55, rel=0.01)
    pure_r = simulate("ac_impedance", {"resistance": 50, "inductance": 0,
                                       "capacitance": 1e-6, "frequency_hz": 1000})
    assert math.isclose(pure_r["impedance_ohm"], math.hypot(50, 1 / (2 * math.pi * 1000 * 1e-6)), rel_tol=1e-6)
    with pytest.raises(ValueError):
        simulate("ac_impedance", {"resistance": 50, "inductance": 0, "capacitance": 0, "frequency_hz": 100})


def test_interference_route(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    parts = [{"shape": "cuboid", "width": 4, "depth": 4, "height": 4, "offset": [0, 0, 0]},
             {"shape": "cuboid", "width": 2, "depth": 2, "height": 2, "offset": [1, 1, 1]}]
    r = c.post("/v9-creation/interference", json={"parts": parts})
    assert r.status_code == 200, r.text
    assert r.json()["interference_detected"] is True
    clear = c.post("/v9-creation/interference", json={"parts": [
        {"shape": "cuboid", "width": 2, "depth": 2, "height": 2, "offset": [0, 0, 0]},
        {"shape": "cuboid", "width": 2, "depth": 2, "height": 2, "offset": [10, 0, 0]}]})
    assert clear.json()["interference_detected"] is False


def test_import_route(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    obj = "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\n" + \
          "\n".join(f"f {a} {b} {c} {d}" for a, b, c, d in
                    [(4,3,2,1),(5,6,7,8),(1,2,6,5),(2,3,7,6),(3,4,8,7),(4,1,5,8)]) + "\n"
    r = c.post("/v9-creation/import", json={"format": "obj", "content": obj})
    assert r.status_code == 200, r.text
    assert r.json()["vertex_count"] == 8
    bad = c.post("/v9-creation/import", json={"format": "obj", "content": "v 0 0 0\n"})
    assert bad.status_code in (200, 422)


def test_ac_sweep_and_templates(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sweep = simulate("ac_sweep", {"resistance": 100, "inductance": 0.01,
                                  "capacitance": 1e-6, "f_start_hz": 100,
                                  "f_stop_hz": 10000, "points": 20})
    assert len(sweep["sweep"]) == 20 and sweep["resonant_frequency_hz"] == pytest.approx(1591.55, rel=0.01)
    mags = [p[1] for p in sweep["sweep"]]
    assert min(mags) < max(mags)  # impedance varies across sweep
    c = TestClient(app)
    d = c.post("/v9-creation/design", json={"template": "motor_mount", "params": {}})
    assert d.status_code == 200, d.text
    assert len(d.json()["parts"]) == 6
    a = c.post("/v9-creation/assembly", json={"parts": d.json()["parts"]})
    assert a.status_code == 200 and a.json()["part_count"] == 6
    lb = c.post("/v9-creation/design", json={"template": "l_bracket"})
    assert lb.status_code == 200
    assert c.post("/v9-creation/design", json={"template": "nope"}).status_code in (200, 422)


def test_mesh_interference_and_import_save(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from app.services.artifacts.artifact_manager_service import ArtifactManagerService
    nested = [{"shape": "cuboid", "width": 10, "depth": 10, "height": 10, "offset": [0, 0, 0]},
              {"shape": "cuboid", "width": 4, "depth": 4, "height": 4, "offset": [3, 3, 3]}]
    c = TestClient(app)
    r = c.post("/v9-creation/interference-mesh", json={"parts": nested})
    assert r.status_code == 200, r.text
    assert r.json()["interference_detected"] is True
    assert r.json()["confirmed_intersections"], "nested cube vertices should test inside"
    obj = "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nv 0 0 1\nv 1 0 1\nv 1 1 1\nv 0 1 1\n" + \
          "\n".join(f"f {a} {b} {cc} {dd}" for a, b, cc, dd in
                    [(4,3,2,1),(5,6,7,8),(1,2,6,5),(2,3,7,6),(3,4,8,7),(4,1,5,8)]) + "\n"
    s = c.post("/v9-creation/import", json={"format": "obj", "content": obj, "save": True, "name": "test_cube"})
    assert s.status_code == 200, s.text
    assert s.json()["saved"]["artifact"]["artifact_id"]
    path = ArtifactManagerService().get_artifact_path(s.json()["saved"]["artifact"]["artifact_id"])
    assert "v 0 0 0" in path.read_text()


def test_nl_cad_and_revisions(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    r = c.post("/v9-creation/nl-cad", json={"instruction": "plate 10x8x2 at 0,0,0; cylinder 4x4x6 at 2,2,2"})
    assert r.status_code == 200, r.text
    assert len(r.json()["parts"]) == 2
    bad = c.post("/v9-creation/nl-cad", json={"instruction": "make me a robot"})
    assert bad.status_code in (200, 422)
    rev = c.post("/v9-creation/cad-revisions", json={"kind": "design", "name": "motor mount v1",
                                                    "payload": {"template": "motor_mount"}})
    assert rev.status_code == 200, rev.text
    lst = c.get("/v9-creation/cad-revisions")
    assert lst.status_code == 200 and lst.json()["items"]
    got = c.get("/v9-creation/cad-revisions/" + rev.json()["revision"]["revision_id"])
    # no GET-by-id route; list only — verify via store instead
    from app.services.creator.v9_cad_service import CadRevisionStore
    assert CadRevisionStore().get(rev.json()["revision"]["revision_id"])["name"] == "motor mount v1"


def test_collision_and_ac_circuit(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    parts = [{"shape": "cuboid", "width": 4, "depth": 4, "height": 4, "offset": [0, 0, 0]},
             {"shape": "cuboid", "width": 4, "depth": 4, "height": 4, "offset": [2, 0, 0]}]
    r = c.post("/v9-creation/collision", json={"parts": parts})
    assert r.status_code == 200, r.text
    assert r.json()["collision_count"] > 0
    apart = c.post("/v9-creation/collision", json={"parts": [
        {"shape": "cuboid", "width": 4, "depth": 4, "height": 4, "offset": [0, 0, 0]},
        {"shape": "cuboid", "width": 4, "depth": 4, "height": 4, "offset": [10, 0, 0]}]})
    assert apart.json()["collision_count"] == 0
    ac = simulate("ac_circuit", {"resistance": 100, "inductance": 0.01, "capacitance": 1e-6,
                                 "source_voltage_rms": 10, "frequency_hz": 1591.55})
    assert math.isclose(ac["current_rms_a"], 0.1, rel_tol=0.01)
    assert math.isclose(ac["power_factor"], 1.0, abs_tol=0.01)


def test_spice_netlist(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    circuit = {"nodes": ["gnd", "a", "b"], "elements": [
        {"type": "vsource", "a": "a", "b": "gnd", "volts": 10},
        {"type": "resistor", "a": "a", "b": "b", "ohm": 1000},
        {"type": "resistor", "a": "b", "b": "gnd", "ohm": 2000}]}
    r = c.post("/electronics/spice-netlist", json=circuit)
    assert r.status_code == 200, r.text
    net = r.json()["netlist"]
    assert "V1 a 0 DC 10" in net and "R1 a b 1000" in net and ".END" in net
    bad = c.post("/electronics/spice-netlist", json={"nodes": ["a"], "elements": []})
    assert bad.status_code in (200, 409, 422)


def test_collision_drag_spice_reactive(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    elastic = simulate("collision_1d", {"mass1": 1, "mass2": 1, "velocity1": 2, "velocity2": 0})
    assert math.isclose(elastic["velocity1_after"], 0.0)
    assert math.isclose(elastic["velocity2_after"], 2.0)
    inelastic = simulate("collision_1d", {"mass1": 2, "mass2": 1, "velocity1": 3,
                                           "velocity2": -1, "restitution": 0})
    assert inelastic["kinetic_energy_final_j"] <= inelastic["kinetic_energy_initial_j"] + 1e-9
    fall = simulate("free_fall_drag", {"mass": 80, "area": 0.5, "drag_coefficient": 1.0, "height": 100})
    assert 3 < fall["fall_time_s"] < 10 and fall["impact_velocity_m_s"] > 0
    from app.services.inventor.spice_service import netlist, kicad_net
    c = {"nodes": ["gnd", "a"], "elements": [
        {"type": "vsource_ac", "a": "a", "b": "gnd", "volts": 5, "freq_hz": 1000},
        {"type": "inductor", "a": "a", "b": "gnd", "henry": 0.01},
        {"type": "capacitor", "a": "a", "b": "gnd", "farad": 1e-6}]}
    net = netlist(c)
    assert "AC 5 1000" in net and "L1" in net and "C2" in net
    kn = kicad_net(c)
    assert "(export" in kn and "INDUCTOR" in kn and "CAPACITOR" in kn
    with pytest.raises(ValueError):
        netlist({"nodes": ["gnd"], "elements": [{"type": "resistor", "a": "gnd", "b": "gnd", "ohm": 1}]})


def test_video_provider_unconfigured():
    from app.services.providers.openai_compatible_video_provider import OpenAICompatibleVideoProvider
    p = OpenAICompatibleVideoProvider(api_key="")
    r = p.generate("a cat", seconds=4)
    assert r["success"] is False and r["status"] == "unconfigured"
    with pytest.raises(ValueError):
        p.generate("x" * 5000)
