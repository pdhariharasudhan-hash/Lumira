import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.creator.game_engine import GameProjectStore, generate
from app.services.inventor.firmware_pipeline import flash_plan, toolchain_status, validate_sketch
from app.services.inventor.spice_service import kicad_project


def test_generate_all_genres_playable_html():
    for genre, params in (("platformer", {"name": "jumper", "coins": 5}),
                          ("racing", {"name": "speeder", "laps": 2, "rivals": 2}),
                          ("exploration", {"name": "explorer", "treasures": 4, "seed": 9})):
        r = generate(genre, params)
        assert r["success"] is True and r["kind"] == "generated_game"
        assert r["filename"].endswith(".html")
        assert "<canvas" in r["content"] and "requestAnimationFrame" in r["content"]
        assert "keydown" in r["content"]


def test_generate_rejects_bad_input():
    for bad in ({"genre": "shooter", "params": {}},
                {"genre": "platformer", "params": {"coins": 999}},
                {"genre": "racing", "params": {"laps": "many"}},
                {"genre": "platformer", "params": {"name": "x" * 100}}):
        try:
            generate(**bad)
            raise AssertionError(f"should reject {bad}")
        except (ValueError, TypeError):
            pass


def test_game_project_store_persistence_and_modify():
    with tempfile.TemporaryDirectory() as d:
        store = GameProjectStore(path=os.path.join(d, "games.json"))
        rec = store.save("platformer", "demo", {"coins": 4})
        assert store.get(rec["game_id"])["params"]["coins"] == 4
        m = store.modify(rec["game_id"], {"coins": 9, "level_length": 50})
        assert m["revisions"] == 2
        assert store.get(rec["game_id"])["params"]["coins"] == 9
        try:
            store.get("nonexistent")
            raise AssertionError("missing game should raise")
        except KeyError:
            pass
        try:
            store.modify("nonexistent", {"x": 1})
            raise AssertionError("missing modify should raise")
        except KeyError:
            pass


def test_firmware_validate_arduino():
    good = "void setup() { pinMode(13, OUTPUT); }\nvoid loop() { digitalWrite(13, HIGH); delay(100); }"
    r = validate_sketch(good)
    assert r["valid"] is True and r["language"] == "c_arduino"
    bad = "void setup() { pinMode(13, OUTPUT); "
    r = validate_sketch(bad)
    assert r["valid"] is False and any("loop" in i or "brace" in i for i in r["issues"])
    py = validate_sketch("from machine import Pin\nled=Pin(2,Pin.OUT)\nwhile True:\n    led.on()")
    assert py["language"] == "micropython" and py["valid"] is True


def test_toolchain_status_and_flash_plan():
    status = toolchain_status()
    assert status["success"] is True and "arduino_cli" in status["toolchains"]
    plan = flash_plan("arduino_uno", "COM3")
    assert plan["success"] is True and len(plan["steps"]) == 5
    assert "backup" in plan["safety"]
    bad = flash_plan("x", "bad port!")
    assert bad["success"] is False


def test_kicad_project_file():
    out = kicad_project("motor mount")
    assert '"filename": "motor_mount.kicad_pro"' in out
    assert '"sheets"' in out and "meta" in out
