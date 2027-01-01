from fastapi.testclient import TestClient
from app.services.knowledge.personal_library_service import PersonalLibraryService


def test_document_catalog_actual_app_import_search_rename(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    response = client.post("/knowledge/documents", files={"file": ("brief.txt", b"Unique local document text", "text/plain")})
    assert response.status_code == 200, response.text
    item = response.json()["document"]
    path = "/personal-library/" + item["item_id"]
    assert client.get(path).json()["item"]["content"] == "Unique local document text"
    assert client.patch(path, json={"title": "Renamed brief"}).json()["item"]["title"] == "Renamed brief"
    assert PersonalLibraryService().get(item["item_id"])["title"] == "Renamed brief"
    assert client.get("/personal-library/search?q=unique&item_type=document").json()["items"][0]["item_id"] == item["item_id"]
    assert client.get("/personal-library/missing").status_code == 404


def test_search_includes_older_records_and_retention_is_nondestructive(tmp_path, monkeypatch):
    service = PersonalLibraryService(tmp_path / "catalog.json")
    oldest = service.add("Old record", "document", "Unique keyword")
    for i in range(201):
        service.add(f"Item {i}", "note", "Other text")
    assert service.search("unique", item_type="document") == [oldest]
    assert service.search("unique", limit=0) == []
    monkeypatch.setattr(PersonalLibraryService, "MAX_ITEMS", 202)
    import pytest
    before = service.store.path.read_bytes()
    with pytest.raises(ValueError, match="capacity"):
        service.add("Extra", "document", "Content")
    assert service.store.path.read_bytes() == before


def test_document_corruption_is_reported_without_mutation(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "memory" / "personal_library.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text('{"schema_version":1,"items":[false]}', encoding="utf-8")
    client = TestClient(app)
    assert client.get("/personal-library").status_code == 503
    assert client.post("/knowledge/documents", files={"file": ("brief.txt", b"Safe text", "text/plain")}).status_code == 503
    assert path.read_text(encoding="utf-8") == '{"schema_version":1,"items":[false]}'
