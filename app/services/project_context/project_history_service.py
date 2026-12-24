from pathlib import Path
from datetime import datetime

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class ProjectHistoryService:
    """Persist project events without in-process lost updates."""

    def __init__(self):
        self.history_file = Path("memory/project_history.json")
        if not self.history_file.exists():
            self._store().update(self._validate, {})

    def _store(self):
        return AtomicJsonStore(self.history_file)

    @staticmethod
    def _validate(data):
        if not isinstance(data, dict):
            raise PersistenceIntegrityError("Project history must be a mapping")
        for name, events in data.items():
            if not isinstance(name, str) or not name.strip() or not isinstance(events, list):
                raise PersistenceIntegrityError("Project history contains an invalid event collection")
            if any(not isinstance(event, dict) for event in events):
                raise PersistenceIntegrityError("Project history contains an invalid event")
        return data

    def _read(self):
        return self._validate(self._store().read({}))

    def _write(self, data):
        self._store().write(self._validate(data))

    def log_event(self, project_name: str, event_type: str, details: dict):
        event = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "event": event_type,
            "details": details,
        }

        def append(data):
            self._validate(data)
            data.setdefault(project_name, []).append(event)
            self._validate(data)
            return {"success": True, "project": project_name, "event": event_type}

        return self._store().update(append, {})

    def get_history(self, project_name: str):
        data = self._read()
        return {"success": True, "project": project_name, "history": data.get(project_name, [])}

    def get_latest_events(self, project_name: str, limit: int = 10):
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a nonnegative integer")
        history = self.get_history(project_name)["history"]
        return {
            "success": True,
            "project": project_name,
            "events": history[-limit:] if limit else [],
        }

    def list_projects(self):
        data = self._read()
        return {"success": True, "count": len(data), "projects": list(data)}

    def clear_history(self, project_name: str):
        def clear(data):
            self._validate(data)
            if project_name not in data:
                return {"success": False, "message": "project not found"}
            data[project_name] = []
            return {"success": True}

        return self._store().update(clear, {})
