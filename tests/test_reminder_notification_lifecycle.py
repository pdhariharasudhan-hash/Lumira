from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from app.services.notifications.notification_service import NotificationService
from app.services.reminders.reminder_service import ReminderService


def test_actual_app_reminder_delivery_and_notification_lifecycle(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    assert client.post("/reminders", json={"message": "Invalid", "due_at": "2026-12-01"}).json()["success"] is False
    first = client.post("/reminders", json={"message": "Review notes", "due_at": past}).json()["reminder"]
    later = client.post("/reminders", json={"message": "Tomorrow", "due_at": future}).json()["reminder"]
    assert client.post("/reminders/" + later["id"] + "/cancel").json()["success"] is True
    result = client.post("/reminders/check-due").json()
    assert result["success"] is True and result["pending_delivery"] == 0
    delivered = result["reminders"][0]
    assert delivered["id"] == first["id"]
    assert client.post("/reminders/check-due").json()["reminders"] == []
    items = NotificationService().list(unread_only=True)["notifications"]
    assert [x["id"] for x in items] == [delivered["notification_id"]]
    assert items[0]["message"] == "Review notes"
    assert client.post("/notifications/" + items[0]["id"] + "/read").json()["success"] is True
    assert client.get("/notifications?unread_only=true").json()["notifications"] == []
    assert client.get("/notifications/insights").json()["unread"] == 0
    assert {x["status"] for x in ReminderService().list()["reminders"]} == {"due", "cancelled"}


def test_retry_after_delivery_failure_and_interrupted_reminder_write(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    notifications = NotificationService()
    reminders = ReminderService(notification_service=notifications)
    past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    item = reminders.create("Retry reminder", past)["reminder"]
    monkeypatch.setattr(NotificationService, "MAX_ITEMS", 0)
    result = reminders.due()
    assert result["success"] is False and result["pending_delivery"] == 1
    assert reminders.list()["reminders"][0]["status"] == "pending"
    monkeypatch.setattr(NotificationService, "MAX_ITEMS", 500)
    # Simulate a completed notification write followed by an interrupted reminder write.
    notifications.create(item["message"], reminder_id=item["id"])
    assert reminders.due()["success"] is True
    assert len(notifications.list()["notifications"]) == 1
    assert reminders.list()["reminders"][0]["status"] == "due"


def test_concurrent_due_checks_do_not_duplicate_inbox_entries(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    reminders = ReminderService()
    reminders.create("Concurrent check", (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat())
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: ReminderService().due(), range(8)))
    assert sum(len(x["reminders"]) for x in results) == 1
    assert len(NotificationService().list()["notifications"]) == 1


def test_corrupt_stores_are_not_replaced(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "memory"
    folder.mkdir()
    for filename in ("reminders.json", "notifications.json"):
        (folder / filename).write_text("[false]", encoding="utf-8")
    client = TestClient(app)
    assert client.get("/reminders").status_code == 503
    assert client.post("/reminders/check-due").status_code == 503
    assert client.get("/notifications").status_code == 503
    assert client.post("/notifications/read-all").status_code == 503
    assert all((folder / f).read_text(encoding="utf-8") == "[false]" for f in ("reminders.json", "notifications.json"))
