from fastapi.testclient import TestClient

from app.services.personal.preference_profile_service import PreferenceProfileService


def test_saved_preference_applied_by_real_task_route(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    key = PreferenceProfileService.TASK_PRIORITY_KEY
    assert client.get("/personal-preferences/task-priority").json()["priority"] == "medium"
    assert client.put("/personal-preferences", json={"key": key, "value": "high"}).json()["success"] is True
    assert PreferenceProfileService().task_priority() == "high"
    assert client.post("/todos", json={"title": "Default"}).json()["task"]["priority"] == "high"
    assert client.post("/todos", json={"title": "Override", "priority": "low"}).json()["task"]["priority"] == "low"
    assert client.put("/personal-preferences", json={"key": key, "value": "invalid"}).status_code == 422
    assert client.get("/personal-preferences/task-priority").json()["priority"] == "high"
    assert client.delete("/personal-preferences/" + key).json()["success"] is True
    assert client.post("/todos", json={"title": "Reset"}).json()["task"]["priority"] == "medium"
    assert {t["title"]: t["priority"] for t in client.get("/todos").json()["tasks"]} == {"Default": "high", "Override": "low", "Reset": "medium"}


def test_corrupt_preferences_fail_closed_without_overwriting(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "memory" / "preference_profile.json"
    path.parent.mkdir()
    path.write_text('{"schema_version":1,"preferences":[]}', encoding="utf-8")
    client = TestClient(app)
    assert client.get("/personal-preferences/task-priority").status_code == 503
    assert client.put("/personal-preferences", json={"key": "personal_task_default_priority", "value": "high"}).status_code == 503
    assert client.post("/todos", json={"title": "No default"}).status_code == 503
    assert client.get("/todos").json()["tasks"] == []
    assert path.read_text(encoding="utf-8") == '{"schema_version":1,"preferences":[]}'
