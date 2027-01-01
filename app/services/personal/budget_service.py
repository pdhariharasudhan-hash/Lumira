"""Local user-entered budget arithmetic. No banking or payment integration."""
from datetime import date, datetime, UTC
from pathlib import Path
from uuid import uuid4
from copy import deepcopy
import re

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class BudgetService:
    MAX_ENTRIES = 5000
    MAX_MINOR = 100_000_000
    CATEGORIES = {"food", "transport", "education", "household", "leisure", "savings", "other"}

    def __init__(self, path: str | Path = "memory/personal_budget.json"):
        self.store = AtomicJsonStore(path)

    @staticmethod
    def _default():
        return {"schema_version": 1, "entries": []}

    @classmethod
    def _fields(cls, kind, amount_minor, category, day, note):
        if not isinstance(kind, str) or kind not in {"income", "expense"}:
            raise ValueError("Unsupported entry kind")
        if type(amount_minor) is not int or not 1 <= amount_minor <= cls.MAX_MINOR:
            raise ValueError("Enter a positive amount in paise, up to 1000000 rupees")
        if not isinstance(category, str) or category not in cls.CATEGORIES:
            raise ValueError("Unsupported budget category")
        if not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise ValueError("Enter an ISO calendar date")
        date.fromisoformat(day)
        if not isinstance(note, str) or len(note) > 300:
            raise ValueError("Note must be at most 300 characters")
        return {"kind": kind, "amount_minor": amount_minor, "category": category, "day": day, "note": note.strip()}

    @classmethod
    def _validate(cls, data):
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise PersistenceIntegrityError("Invalid budget schema")
        entries = data.get("entries")
        if not isinstance(entries, list) or len(entries) > cls.MAX_ENTRIES:
            raise PersistenceIntegrityError("Invalid budget entries")
        seen = set()
        for item in entries:
            try:
                if not isinstance(item, dict):
                    raise ValueError()
                identifier = item["entry_id"]
                if not isinstance(identifier, str) or not identifier or len(identifier) > 128 or identifier in seen:
                    raise ValueError()
                seen.add(identifier)
                cls._fields(*(item[k] for k in ("kind", "amount_minor", "category", "day", "note")))
                if item["status"] not in {"active", "void"}:
                    raise ValueError()
                stamp = datetime.fromisoformat(item["created_at"])
                if stamp.tzinfo is None:
                    raise ValueError()
            except (ValueError, TypeError, KeyError) as exc:
                raise PersistenceIntegrityError("Invalid budget entry") from exc
        return entries

    def add(self, kind, amount_minor, category, day, note=""):
        fields = self._fields(kind, amount_minor, category, day, note)
        item = {**fields, "entry_id": str(uuid4()), "status": "active",
                "created_at": datetime.now(UTC).isoformat()}
        def update(data):
            entries = self._validate(data)
            if len(entries) >= self.MAX_ENTRIES:
                raise ValueError("Budget capacity reached; existing entries retained")
            entries.append(item)
            return deepcopy(item)
        return self.store.update(update, self._default())

    def void(self, entry_id):
        def update(data):
            for item in self._validate(data):
                if item["entry_id"] == entry_id:
                    item["status"] = "void"
                    item.setdefault("voided_at", datetime.now(UTC).isoformat())
                    return deepcopy(item)
            raise KeyError("Entry not found")
        return self.store.update(update, self._default())

    def month(self, month):
        if not isinstance(month, str) or not re.fullmatch(r"\d{4}-\d{2}", month):
            raise ValueError("Use YYYY-MM for the month")
        date.fromisoformat(month + "-01")
        rows = [item for item in self._validate(self.store.read(self._default())) if item["day"][:7] == month]
        active = [item for item in rows if item["status"] == "active"]
        income = sum(item["amount_minor"] for item in active if item["kind"] == "income")
        expenses = sum(item["amount_minor"] for item in active if item["kind"] == "expense")
        categories = {}
        for item in active:
            if item["kind"] == "expense":
                key = item["category"]
                categories[key] = categories.get(key, 0) + item["amount_minor"]
        return {"currency": "INR", "unit": "paise", "month": month,
                "income_minor": income, "expense_minor": expenses, "balance_minor": income - expenses,
                "expense_categories": categories, "entry_count": len(rows),
                "entries": sorted(rows, key=lambda x: (x["day"], x["created_at"]), reverse=True)[:200],
                "truncated": len(rows) > 200, "basis": "user_entered_local_records_only"}
