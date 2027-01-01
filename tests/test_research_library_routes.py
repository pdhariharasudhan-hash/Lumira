from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.routes.research_library import router

def test_static_research_routes_are_not_shadowed():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    response = client.get("/research-library/recent")
    assert response.status_code == 200
    response = client.get("/research-library/summary")
    assert response.status_code == 200


def test_research_routes_handle_corrupt_store_without_exposing_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    store = tmp_path / "memory" / "research_library.json"
    store.parent.mkdir()
    raw = '{"schema_version":1,"items":[false]}'
    store.write_text(raw, encoding="utf-8")
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    for path in ("recent", "summary", "tags", "trends", "graph", "missing", "search?q=test"):
        response = client.get(f"/research-library/{path}")
        assert response.status_code == 503
        assert response.json()["detail"] == "Research library is unavailable"
    for method, path, body in (
        ("POST", "", {"title": "test", "source": "source"}),
        ("PATCH", "/missing", {"title": "corrected"}),
        ("DELETE", "/missing", None),
    ):
        response = client.request(method, f"/research-library{path}", json=body)
        assert response.status_code == 503
    assert store.read_text(encoding="utf-8") == raw


def test_research_routes_zero_limit_and_normalized_tags(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    response = client.post("/research-library", json={"title": "Test", "source": "source", "tags": ["IoT", "iot"]})
    assert response.status_code == 201
    assert client.get("/research-library/tags").json()["tags"] == {"iot": 1}
    assert client.get("/research-library/recent?limit=0").json()["items"] == []
    assert client.get("/research-library/search?q=Test&limit=0").json()["items"] == []
    assert client.get("/research-library/graph?limit=0").json()["graph"]["nodes"] == []
    assert client.get("/research-library/trends?limit=0").json()["trends"]["total_records"] == 0


def test_analytics_full_application_persisted_records_and_filters(tmp_path, monkeypatch):
    from app.main import app
    from app.services.research.research_library_service import ResearchLibraryService

    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    first = client.post("/research-library", json={"title": "Solar study", "source": "local note", "tags": ["Energy", "energy"], "project_id": "p1"}).json()["research"]
    second = client.post("/research-library", json={"title": "Wind study", "source": "local note", "tags": ["Energy"], "project_id": "p1"}).json()["research"]
    third = client.post("/research-library", json={"title": "Garden study", "source": "local note", "tags": ["plants"], "project_id": "p2"}).json()["research"]
    store = ResearchLibraryService().store
    def dates(document):
        for row, stamp in zip(document["items"], ["2026-02-01T00:15:00+05:30", "2026-02-02T00:00:00+00:00", "2026-02-03T00:00:00"]):
            row["created_at"] = stamp
    store.update(dates)
    before = store.read()
    trend = client.get("/research-library/trends", params={"tag": "ENERGY", "project_id": "p1"}).json()["trends"]
    assert trend["total_records"] == trend["matching_records"] == 2
    assert trend["timezone"] == "UTC"
    assert [(row["period"], row["record_count"]) for row in trend["periods"]] == [("2026-01", 1), ("2026-02", 1)]
    assert trend["periods"][0]["top_tags"] == [{"tag": "energy", "count": 1}]
    limited = client.get("/research-library/trends?tag=energy&limit=1").json()["trends"]
    assert limited["truncated"] is True and limited["matching_records"] == 2
    graph = client.get("/research-library/graph?project_id=p1").json()["graph"]
    ids = {node["id"] for node in graph["nodes"]}
    assert ids == {first["research_id"], second["research_id"], "tag:energy", "project:p1"}
    assert all(edge["from"] in ids and edge["to"] in ids for edge in graph["edges"])
    assert len(graph["edges"]) == 4
    assert third["research_id"] not in ids
    assert store.read() == before
    assert client.patch("/research-library/" + second["research_id"], json={"tags": ["wind"]}).status_code == 200
    assert client.delete("/research-library/" + first["research_id"]).status_code == 200
    refreshed = client.get("/research-library/graph?tag=energy").json()["graph"]
    assert refreshed["nodes"] == refreshed["edges"] == []
    assert client.get("/research-library/trends?tag=energy").json()["trends"]["total_records"] == 0
