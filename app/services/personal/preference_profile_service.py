from __future__ import annotations

from pathlib import Path
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class PreferenceProfileService:
    """Explicit user-confirmed preferences, never inferred permissions."""
    MAX_KEY = 100
    MAX_VALUE = 5000
    MAX_ITEMS = 200
    TASK_PRIORITIES = {"low", "medium", "high", "critical"}
    TASK_PRIORITY_KEY = "personal_task_default_priority"

    def __init__(self, path: str | Path = "memory/preference_profile.json"):
        self.store = AtomicJsonStore(path)

    @staticmethod
    def _default():
        return {"schema_version": 1, "preferences": {}}

    @classmethod
    def _validate(cls, data):
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise PersistenceIntegrityError("Invalid preference schema")
        prefs = data.get("preferences")
        if not isinstance(prefs, dict) or len(prefs) > cls.MAX_ITEMS:
            raise PersistenceIntegrityError("Invalid preference collection")
        if any(not isinstance(key, str) or not key.strip() or len(key) > cls.MAX_KEY or
               not isinstance(value, str) or len(value) > cls.MAX_VALUE for key, value in prefs.items()):
            raise PersistenceIntegrityError("Invalid preference record")
        if cls.TASK_PRIORITY_KEY in prefs and prefs[cls.TASK_PRIORITY_KEY] not in cls.TASK_PRIORITIES:
            raise PersistenceIntegrityError("Invalid saved task priority")
        return prefs

    @classmethod
    def _key(cls, key):
        if not isinstance(key, str) or not key.strip() or len(key) > cls.MAX_KEY:
            raise ValueError("key must contain 1 to 100 characters")
        return key.strip()

    def list(self) -> dict:
        return dict(self._validate(self.store.read(self._default())))

    def task_priority(self):
        return self.list().get(self.TASK_PRIORITY_KEY, "medium")

    def set(self, key: str, value: str) -> dict:
        key = self._key(key)
        if not isinstance(value, str) or len(value) > self.MAX_VALUE:
            raise ValueError("value must contain at most 5000 characters")
        if key == self.TASK_PRIORITY_KEY and value not in self.TASK_PRIORITIES:
            raise ValueError("unsupported task priority")
        def update(data):
            prefs = self._validate(data)
            if key not in prefs and len(prefs) >= self.MAX_ITEMS:
                raise ValueError("Preference capacity reached")
            prefs[key] = value
            return {"key": key, "value": value}
        return self.store.update(update, self._default())

    def remove(self, key: str) -> bool:
        key = self._key(key)
        def update(data):
            return self._validate(data).pop(key, None) is not None
        return self.store.update(update, self._default())
