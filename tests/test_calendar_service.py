from fastapi.testclient import TestClient
from app.services.personal.calendar_service import CalendarService


def test_calendar_real_api_persistence_and_conflicts(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    payload = {"title": "Study session", "start_at": "2026-12-15T16:00:00+05:30", "end_at": "2026-12-15T17:00:00+05:30"}
    first = client.post("/calendar", json=payload)
    assert first.status_code == 201, first.text
    event = first.json()["event"]
    assert event["start_at"] == "2026-12-15T10:30:00+00:00"
    second = client.post("/calendar", json={**payload, "title": "Other session"}).json()
    assert second["conflict_ids"] == [event["event_id"]]
    path = "/calendar/" + event["event_id"]
    updated = client.patch(path, json={**payload, "title": "Moved session", "start_at": "2026-12-15T17:00:00+05:30", "end_at": "2026-12-15T18:00:00+05:30"})
    assert updated.json()["conflict_ids"] == []
    assert client.post(path + "/cancel").json()["event"]["status"] == "cancelled"
    start, end = "2026-12-15T00:00:00Z", "2026-12-16T00:00:00Z"
    assert len(CalendarService().list(start, end)) == 1
    result = client.get("/calendar", params={"start_at": start, "end_at": end, "include_cancelled": "true"}).json()
    assert len(result["events"]) == 2
    assert client.patch(path, json=payload).status_code == 422
    assert client.post("/calendar", json={**payload, "start_at": "2026-12-15T16:00"}).status_code == 422


def test_calendar_corruption_and_capacity(tmp_path, monkeypatch):
    import pytest
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    service = CalendarService(tmp_path / "calendar.json")
    monkeypatch.setattr(CalendarService, "MAX_EVENTS", 1)
    start, end = "2026-12-15T10:00:00Z", "2026-12-15T11:00:00Z"
    service.save("First", start, end)
    before = service.store.path.read_bytes()
    with pytest.raises(ValueError, match="capacity"):
        service.save("Second", start, end)
    assert service.store.path.read_bytes() == before
    service.store.path.write_text('{"schema_version":1,"events":[false]}', encoding="utf-8")
    with pytest.raises(PersistenceIntegrityError):
        service.save("New", start, end)
    assert service.store.path.read_text(encoding="utf-8") == '{"schema_version":1,"events":[false]}'
