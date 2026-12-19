from datetime import datetime, UTC
from copy import deepcopy
from uuid import uuid4
from pathlib import Path

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class CalendarService:
    """Local user-managed calendar. No external invitations or automatic actions."""
    MAX_EVENTS = 2000

    def __init__(self, path: str | Path = "memory/calendar.json"):
        self.store = AtomicJsonStore(path)

    @staticmethod
    def _default():
        return {"schema_version": 1, "events": []}

    @staticmethod
    def _date(value):
        if not isinstance(value, str) or len(value) > 40:
            raise ValueError("Timestamp must include an offset")
        try:
            stamp = datetime.fromisoformat(value)
            if stamp.tzinfo is None or stamp.utcoffset() is None:
                raise ValueError()
            return stamp.astimezone(UTC)
        except (ValueError, OverflowError) as exc:
            raise ValueError("Timestamp must include a valid offset") from exc

    @staticmethod
    def _title(title):
        if not isinstance(title, str) or not title.strip() or len(title) > 300:
            raise ValueError("Title must contain 1 to 300 characters")
        return title.strip()

    @classmethod
    def _validate(cls, data):
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise PersistenceIntegrityError("Invalid calendar schema")
        events = data.get("events")
        if not isinstance(events, list) or len(events) > cls.MAX_EVENTS:
            raise PersistenceIntegrityError("Invalid calendar collection")
        ids = set()
        for event in events:
            try:
                if not isinstance(event, dict):
                    raise ValueError()
                identifier = event["event_id"]
                if not isinstance(identifier, str) or not identifier or len(identifier) > 128 or identifier in ids:
                    raise ValueError()
                ids.add(identifier)
                cls._title(event["title"])
                if cls._date(event["end_at"]) <= cls._date(event["start_at"]):
                    raise ValueError()
                if event["status"] not in {"scheduled", "cancelled"}:
                    raise ValueError()
                cls._date(event["created_at"])
            except (ValueError, TypeError, KeyError) as exc:
                raise PersistenceIntegrityError("Invalid calendar event") from exc
        return events

    def save(self, title, start_at, end_at, event_id=None):
        title = self._title(title)
        start, end = self._date(start_at), self._date(end_at)
        if end <= start:
            raise ValueError("End must be after start")
        def update(data):
            events = self._validate(data)
            if event_id is None:
                if len(events) >= self.MAX_EVENTS:
                    raise ValueError("Calendar capacity reached")
                event = {"event_id": str(uuid4()), "created_at": datetime.now(UTC).isoformat(), "status": "scheduled"}
            else:
                event = next((x for x in events if x["event_id"] == event_id), None)
                if event is None:
                    raise KeyError("Event not found")
                if event["status"] != "scheduled":
                    raise ValueError("Cancelled events cannot be rescheduled")
            event.update(title=title, start_at=start.isoformat(), end_at=end.isoformat(), updated_at=datetime.now(UTC).isoformat())
            if event_id is None:
                events.append(event)
            conflicts = [x["event_id"] for x in events if x["event_id"] != event["event_id"] and x["status"] == "scheduled" and self._date(x["start_at"]) < end and self._date(x["end_at"]) > start]
            return {"event": deepcopy(event), "conflict_ids": conflicts}
        return self.store.update(update, self._default())

    def list(self, start_at, end_at, include_cancelled=False):
        start, end = self._date(start_at), self._date(end_at)
        if end <= start or (end - start).days > 366:
            raise ValueError("Select a valid range no longer than 366 days")
        events = self._validate(self.store.read(self._default()))
        selected = [x for x in events if (include_cancelled or x["status"] == "scheduled") and self._date(x["start_at"]) < end and self._date(x["end_at"]) > start]
        return sorted(selected, key=lambda x: (self._date(x["start_at"]), x["event_id"]))

    def cancel(self, event_id):
        def update(data):
            for event in self._validate(data):
                if event["event_id"] == event_id:
                    event["status"] = "cancelled"
                    event["cancelled_at"] = event.get("cancelled_at") or datetime.now(UTC).isoformat()
                    return deepcopy(event)
            raise KeyError("Event not found")
        return self.store.update(update, self._default())
