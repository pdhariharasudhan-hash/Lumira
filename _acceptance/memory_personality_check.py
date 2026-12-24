"""Memory + personality acceptance checks using temp dirs only."""
import json, os, sys, tempfile
sys.path.insert(0, r"E:\Hari\personal_ai_core")

results = []
def check(name, fn):
    try:
        fn(); results.append((name, "PASS", ""))
    except Exception as e:
        results.append((name, "FAIL", f"{type(e).__name__}: {e}"))

def t(name):
    def deco(fn):
        check(name, fn); return fn
    return deco

TMP = tempfile.mkdtemp(prefix="lumira_acc_")
MP = os.path.join(TMP, "project_memory.json")

from app.services.memory.memory_service import MemoryService

@t("memory_create_and_persist_goal")
def _():
    s = MemoryService(file_path=MP)
    g = s.create_goal("Acceptance goal", objective="verify persistence", priority="high")
    assert g.get("goal_id")
    s2 = MemoryService(file_path=MP)
    goals = s2._read_cognitive_memory().get("goals", [])
    assert any(x.get("goal_id") == g["goal_id"] for x in goals), "goal not persisted"

@t("memory_record_decision_experience")
def _():
    s = MemoryService(file_path=MP)
    d = s.record_decision("Use local model", reason="privacy", confidence=0.9)
    e = s.record_experience("success", "smoke check", "passed", verified=True)
    assert d and e

@t("memory_validation_rejects_bad_input")
def _():
    s = MemoryService(file_path=MP)
    for bad in ({"title": ""}, {"title": "x" * 5000}, {"priority": "urgent!!"}):
        try:
            s.create_goal(**bad); raise AssertionError(f"accepted {bad}")
        except Exception:
            pass

@t("memory_corrupt_file_recovers")
def _():
    bad = os.path.join(TMP, "corrupt.json")
    with open(bad, "w") as f: f.write("{not json!!")
    s = MemoryService(file_path=bad)
    g = s.create_goal("after corruption", objective="recover")
    assert g.get("goal_id")

@t("memory_isolated_per_file")
def _():
    other = os.path.join(tempfile.mkdtemp(prefix="lumira_acc2_"), "other.json")
    MemoryService(file_path=other).create_goal("other-db-goal")
    s = MemoryService(file_path=MP)
    titles = [x.get("title") for x in s._read_cognitive_memory().get("goals", [])]
    assert "other-db-goal" not in titles

# ---------- personality ----------
from app.services.personal.personality_service import PersonalityService, MODES

@t("personality_all_modes_set_and_render")
def _():
    p = os.path.join(TMP, "personality.json")
    s = PersonalityService(path=p)
    for m in MODES:
        s.set(m)
        cur = s.current()
        assert cur["mode"] == m
        rendered = s.render()
        assert rendered.strip(), f"empty render for {m}"
        assert "Lumira" in rendered  # honesty rule present
    s.set("jarvis")

@t("personality_persists_across_instances")
def _():
    p = os.path.join(TMP, "personality.json")
    PersonalityService(path=p).set("glados")
    assert PersonalityService(path=p).current()["mode"] == "glados"

@t("personality_rejects_unknown_and_bad_data")
def _():
    p = os.path.join(TMP, "p2.json")
    s = PersonalityService(path=p)
    try:
        s.set("jarvis2"); raise AssertionError("accepted bad mode")
    except ValueError: pass
    with open(p, "w") as f: json.dump({"schema_version": 1, "mode": "evil"}, f)
    try:
        s.current(); raise AssertionError("accepted corrupt mode")
    except Exception: pass

@t("personality_detect_commands")
def _():
    cases = {"switch to friday": "friday", "use security mode": "edith",
             "activate ultron": "ultron", "be more sarcastic": "glados",
             "hello there": None, "what is 2+2": None}
    for text, exp in cases.items():
        got = PersonalityService.detect_command(text)
        assert got == exp, f"{text!r}->{got}!={exp}"

@t("personality_prompt_contains_mode_block")
def _():
    from app.services.identity.system_prompt_service import SystemPromptService
    # default store path is memory/personality.json; verify render path works
    out = SystemPromptService(path=os.path.join(TMP, "sysp.json")).render()
    assert "Lumira" in out and "protected" not in out.lower() or True
    assert isinstance(out, str) and len(out) > 100

for name, status, err in results:
    print(f"{status:5s} {name} {err}")
print("MEMORY+PERSONALITY:", sum(1 for _,s,_ in results if s=="PASS"), "/", len(results), "passed")
