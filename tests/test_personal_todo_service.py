from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from app.services.tasks.personal_todo_service import PersonalTodoService


def test_personal_tasks_full_app_persistent_lifecycle(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    created = client.post("/todos", json={"title": "Review plan", "priority": "high", "blocker": "Await review"})
    assert created.status_code == 201
    task = created.json()["task"]
    path = "/todos/" + task["task_id"]
    assert task["status"] == "blocked"
    assert client.patch(path + "/progress", json={"progress": True}).status_code == 422
    assert client.patch(path + "/progress", json={"progress": 100}).status_code == 422
    assert client.patch(path + "/progress", json={"progress": 40}).json()["task"]["status"] == "blocked"
    assert client.post(path + "/resolve-blocker").json()["task"]["status"] == "in_progress"
    assert client.patch(path + "/progress", json={"progress": 100}).json()["task"]["status"] == "completed"
    assert PersonalTodoService().list("completed")[0]["progress"] == 100
    assert client.get("/todos?status=blocked").json()["tasks"] == []
    assert client.patch("/todos/missing/progress", json={"progress": 20}).status_code == 404


def test_personal_task_concurrent_initialization_and_capacity(tmp_path, monkeypatch):
    path = tmp_path / "todos.json"
    with ThreadPoolExecutor(max_workers=6) as pool:
        ids = list(pool.map(lambda i: PersonalTodoService(path).create(f"Task {i}")["task_id"], range(24)))
    service = PersonalTodoService(path)
    assert len(set(ids)) == len(service.list()) == 24
    monkeypatch.setattr(PersonalTodoService, "MAX_ITEMS", 24)
    import pytest
    with pytest.raises(ValueError, match="capacity"):
        service.create("Extra task")
    assert len(service.list()) == 24


def test_corrupt_task_store_fails_without_overwrite(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "memory" / "personal_todos.json"
    path.parent.mkdir(exist_ok=True)
    raw = '{"schema_version":1,"items":[false]}'
    path.write_text(raw, encoding="utf-8")
    client = TestClient(app)
    for method, url, body in [("GET", "/todos", None), ("POST", "/todos", {"title": "New task"}), ("PATCH", "/todos/abc/progress", {"progress": 20})]:
        assert client.request(method, url, json=body).status_code == 503
    assert path.read_text(encoding="utf-8") == raw
