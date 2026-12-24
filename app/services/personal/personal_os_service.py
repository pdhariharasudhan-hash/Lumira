from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4, UUID
import re
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError
from app.services.sessions.session_manager_service import redact_sensitive_text, redact_sensitive_value


class PersonalMemory:
    """Explicit user-confirmed memories; no passive surveillance or inferred facts."""
    KINDS = {"conversation", "goal", "project", "preference", "habit", "event", "study"}
    LIMIT = 500

    def __init__(self, path="memory/personal_os_memories.json"):
        self.store = AtomicJsonStore(Path(path))

    @staticmethod
    def default():
        return {"schema_version": 1, "items": []}

    @classmethod
    def validate(cls, data):
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise PersistenceIntegrityError("Invalid personal memory schema")
        rows = data.get("items")
        if not isinstance(rows, list) or len(rows) > cls.LIMIT:
            raise PersistenceIntegrityError("Invalid memory collection")
        ids = set()
        for row in rows:
            try:
                base={"id", "kind", "title", "text", "tags", "recall", "created_at"}
                scoped={"project_id","source","historical"}
                if not isinstance(row,dict) or set(row) not in (base,base|scoped):
                    raise ValueError()
                if "project_id" in row:
                    if (not isinstance(row["project_id"],str) or not 1<=len(row["project_id"])<=100 or row["project_id"]!=row["project_id"].casefold()
                        or not isinstance(row["source"],str) or not 1<=len(row["source"])<=160
                        or type(row["historical"]) is not bool or row["recall"] is not False):
                        raise ValueError()
                identifier = row["id"]
                if str(UUID(identifier)) != identifier or identifier in ids:
                    raise ValueError()
                ids.add(identifier)
                if row["kind"] not in cls.KINDS or type(row["recall"]) is not bool:
                    raise ValueError()
                for key, size in (("title", 160), ("text", 2000)):
                    if not isinstance(row[key], str) or not row[key].strip() or len(row[key]) > size:
                        raise ValueError()
                if not isinstance(row["tags"], list) or len(row["tags"]) > 8 or any(not isinstance(t, str) or not t.strip() or len(t) > 60 for t in row["tags"]):
                    raise ValueError()
                if datetime.fromisoformat(row["created_at"]).utcoffset() is None:
                    raise ValueError()
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise PersistenceIntegrityError("Invalid memory record") from exc
        return rows

    @staticmethod
    def clean(value, size):
        if not isinstance(value, str) or not value.strip() or len(value) > size:
            raise ValueError("Invalid memory text")
        cleaned = redact_sensitive_text(value.strip())
        if len(cleaned) > size:
            raise ValueError("Redacted memory exceeds size limit")
        return cleaned

    def add(self, kind, title, text, tags, recall=False):
        if kind not in self.KINDS or type(recall) is not bool or not isinstance(tags, list) or len(tags) > 8:
            raise ValueError("Invalid memory fields")
        row = {"id": str(uuid4()), "kind": kind, "title": self.clean(title, 160), "text": self.clean(text, 2000),
               "tags": list(dict.fromkeys(self.clean(t, 60).casefold() for t in tags)), "recall": recall,
               "created_at": datetime.now(UTC).isoformat()}
        def append(data):
            rows = self.validate(data)
            if len(rows) >= self.LIMIT:
                raise ValueError("Memory capacity reached")
            rows.append(row)
            self.validate(data)
            return row
        return self.store.update(append, self.default())

    def remove(self, identifier):
        def update(data):
            rows = self.validate(data)
            row = next((r for r in rows if r["id"] == identifier), None)
            if row is None:
                raise KeyError("Memory not found")
            rows.remove(row)
            return {"removed": identifier}
        return self.store.update(update, self.default())

    def update(self, identifier, **fields):
        allowed = {"kind", "title", "text", "tags", "recall"}
        if not fields or set(fields) - allowed:
            raise ValueError("Invalid memory update")
        cleaned = {}
        if "kind" in fields:
            if fields["kind"] not in self.KINDS:
                raise ValueError("Invalid memory kind")
            cleaned["kind"] = fields["kind"]
        if "recall" in fields:
            if type(fields["recall"]) is not bool:
                raise ValueError("Invalid recall flag")
            cleaned["recall"] = fields["recall"]
        for key in ("title", "text"):
            if key in fields:
                cleaned[key] = self.clean(fields[key], 160 if key == "title" else 2000)
        if "tags" in fields:
            tags = fields["tags"]
            if not isinstance(tags, list) or len(tags) > 8:
                raise ValueError("Invalid memory tags")
            cleaned["tags"] = list(dict.fromkeys(self.clean(t, 60).casefold() for t in tags))
        def apply(data):
            rows = self.validate(data)
            row = next((r for r in rows if r["id"] == identifier), None)
            if row is None:
                raise KeyError("Memory not found")
            row.update(cleaned)
            self.validate(data)
            return row
        return self.store.update(apply, self.default())

    def list(self, query="", *, recall_only=False, limit=50, project_id=None):
        if not isinstance(query, str) or len(query) > 500 or type(limit) is not int or not 1 <= limit <= self.LIMIT:
            raise ValueError("Invalid memory query")
        terms = set(re.findall(r"[\w-]+", query.casefold())) - {"the", "a", "an", "i", "my", "to", "is", "of", "and", "what", "about", "me", "do", "you", "tell"}
        matches = []
        for row in reversed(self.validate(self.store.read(self.default()))):
            if project_id is not None and row.get("project_id")!=project_id:
                continue
            if recall_only and not row["recall"]:
                continue
            tokens = set(re.findall(r"[\w-]+", " ".join([row["title"], row["text"], *row["tags"]]).casefold()))
            score = len(terms & tokens)
            if query.strip() and score == 0:
                continue
            matches.append((score, row))
        matches.sort(key=lambda x: -x[0])
        return [row for _, row in matches[:limit]]

    def graph(self):
        rows = self.list(limit=100)
        nodes = [{"id": "memory:" + r["id"], "label": r["title"], "kind": r["kind"]} for r in rows]
        tags = sorted({t for row in rows for t in row["tags"]})
        nodes.extend({"id": "tag:" + t, "label": t, "kind": "tag"} for t in tags)
        edges = [{"source": "memory:" + row["id"], "target": "tag:" + tag, "relation": "user_tagged"} for row in rows for tag in row["tags"]]
        return {"nodes": nodes, "edges": edges, "basis": "explicit user tags; no inferred relationships", "memory_limit": 100}


class DailyAssistant:
    """Read existing local records and propose nonjudgmental next steps."""
    @staticmethod
    def deadline(value, local_tz):
        if not value:
            return None
        if not isinstance(value, str):
            raise ValueError("Invalid deadline")
        if len(value) == 10:
            return datetime.combine(date.fromisoformat(value) + timedelta(days=1), datetime.min.time(), local_tz)
        stamp = datetime.fromisoformat(value)
        if stamp.utcoffset() is None:
            stamp = stamp.replace(tzinfo=local_tz)
        return stamp.astimezone(local_tz)

    def build(self, offset_minutes=330, now=None):
        if type(offset_minutes) is not int or not -840 <= offset_minutes <= 840:
            raise ValueError("Invalid timezone offset")
        tz = timezone(timedelta(minutes=offset_minutes))
        now = (now or datetime.now(UTC)).astimezone(tz)
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        from app.services.personal.calendar_service import CalendarService
        from app.services.tasks.personal_todo_service import PersonalTodoService
        from app.services.memory.memory_service import MemoryService
        from app.services.work_items.work_item_service import WorkItemService
        from app.services.reminders.reminder_service import ReminderService
        tasks = PersonalTodoService().list()
        goals = [g for g in MemoryService().get_all().get("goals", []) if not g.get("archived")]
        workflows = WorkItemService().list_workflows(limit=200)
        due = []
        overdue = []
        def collect(item, key, kind, id_key):
            value = item.get(key)
            if not value:
                return
            if item.get("status") in {"completed", "cancelled", "paused"}:
                return
            stamp = self.deadline(value, tz)
            is_date = len(value) == 10
            local_day = date.fromisoformat(value) if is_date else stamp.date()
            row = {"id": item[id_key], "kind": kind, "title": item["title"], "deadline": value,
                   "status": item["status"], "progress": item.get("progress", 0)}
            if stamp <= now:
                row["suggestion"] = "Review the deadline and choose one manageable next step. Reschedule if needed."
                overdue.append(row)
            elif local_day == start.date():
                due.append(row)
        for item in tasks:
            collect(item, "due_at", "task", "task_id")
        for item in goals:
            collect(item, "deadline", "goal", "goal_id")
        projects = {}
        for workflow in workflows:
            key = workflow.get("project_id") or workflow["workflow_id"]
            entry = projects.setdefault(key, {"id": key, "title": workflow.get("project_id") or workflow["title"], "completed": 0, "total": 0})
            entry["total"] += len(workflow["tasks"])
            entry["completed"] += sum(t["status"] == "completed" for t in workflow["tasks"])
        for item in projects.values():
            item["percent"] = round(100 * item["completed"] / item["total"]) if item["total"] else 0
        study = [r for r in PersonalMemory().list(limit=500) if r["kind"] == "study" and not r.get("historical") and not r.get("project_id")][:5]
        reminders = [r for r in ReminderService().list()["reminders"] if r["status"] != "cancelled" and self.deadline(r["due_at"], tz) < end]
        return redact_sensitive_value({"success": True, "date": start.date().isoformat(), "calendar": CalendarService().list(start.isoformat(), end.isoformat()),
            "due_today": due[:100], "overdue": overdue[:100], "due_count": len(due), "overdue_count": len(overdue),
            "tasks": [{"task_id": t["task_id"], "title": t["title"], "due_at": t.get("due_at"), "status": t["status"]} for t in tasks if t["status"] != "completed"][:100],
            "projects": list(projects.values())[:100], "project_scope": "up to 200 recorded workflows; not whole-project estimates",
            "goals": [{"id": g["goal_id"], "title": g["title"], "status": g["status"], "progress": g.get("progress", 0), "deadline": g.get("deadline")} for g in goals][:100],
            "study": [{"topic": r["title"], "suggestion": "Try a short recall session and one practice question."} for r in study],
            "reminders": [{"id": r["id"], "message": r["message"], "due_at": r["due_at"], "status": r["status"]} for r in reminders][:100],
            "limitations": "Local saved records only. Suggestions are optional; no tasks or deadlines changed."})

    def check_in(self, offset_minutes=330, hour=7, now=None):
        if type(hour) is not int or not 0 <= hour <= 23:
            raise ValueError("Invalid briefing hour")
        if type(offset_minutes) is not int or not -840 <= offset_minutes <= 840:
            raise ValueError("Invalid timezone offset")
        now = now or datetime.now(UTC)
        local = now.astimezone(timezone(timedelta(minutes=offset_minutes)))
        if local.hour < hour:
            return {"success": True, "state": "before_briefing_hour"}
        brief = self.build(offset_minutes, now)
        from app.services.notifications.notification_service import NotificationService
        result = NotificationService().create("Your daily briefing is ready. Review your calendar, tasks, goals and any recovery suggestions when convenient.",
            "info", reminder_id="personal-os-briefing-" + brief["date"])
        followup = {"success": True}
        if brief["overdue_count"]:
            followup = NotificationService().create(
                "Some saved commitments are overdue. You can choose one small next step or revise a deadline when convenient.",
                "info", reminder_id="personal-os-recovery-" + brief["date"])
        success = result.get("success") is True and followup.get("success") is True
        return {"success": success, "state": "available" if success else "delivery_unavailable", "date": brief["date"]}
