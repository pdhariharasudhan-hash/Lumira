"""Durable, bounded local agent inbox. Messages are inert data, never commands."""
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4, UUID

from app.agents.agent_collaboration_service import AgentCollaborationService
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class AgentMailboxService:
    MAX_RECORDS = 200
    AGENTS = AgentCollaborationService.AGENTS

    def __init__(self, path: str | Path = "memory/agent_mailbox.json"):
        self.store = AtomicJsonStore(path)

    @staticmethod
    def _default():
        return {"schema_version": 1, "messages": []}

    @classmethod
    def _validate(cls, data):
        if (not isinstance(data, dict) or set(data) != {"schema_version", "messages"}
                or type(data["schema_version"]) is not int or data["schema_version"] != 1
                or not isinstance(data["messages"], list) or len(data["messages"]) > cls.MAX_RECORDS):
            raise PersistenceIntegrityError("Invalid mailbox schema")
        ids = set()
        for row in data["messages"]:
            try:
                if not isinstance(row, dict) or set(row) != {
                    "id", "sender", "recipient", "content", "created_at", "acknowledged_at", "origin"
                }:
                    raise ValueError()
                if (str(UUID(row["id"])) != row["id"] or row["id"] in ids
                        or row["sender"] not in cls.AGENTS or row["recipient"] not in cls.AGENTS
                        or not isinstance(row["content"], str) or not row["content"].strip()
                        or len(row["content"]) > 5000 or row["origin"] not in {"user_submitted", "dispatcher_receipt"}):
                    raise ValueError()
                created = datetime.fromisoformat(row["created_at"])
                ack = row["acknowledged_at"]
                if created.utcoffset() is None:
                    raise ValueError()
                if ack is not None:
                    acknowledged = datetime.fromisoformat(ack)
                    if acknowledged.utcoffset() is None or acknowledged < created:
                        raise ValueError()
                ids.add(row["id"])
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise PersistenceIntegrityError("Invalid mailbox record") from exc
        return data["messages"]

    def deliver(self, messages):
        return self._deliver(messages, origin="user_submitted")

    def dispatch_receipt(self, sender, recipient, outcome_id):
        # Only local dispatcher evidence, never caller-supplied output or instructions.
        from app.agents.agent_outcome_review_service import AgentOutcomeReviewService
        if not isinstance(outcome_id, str) or not outcome_id:
            raise ValueError("Missing dispatcher evidence")
        review = AgentOutcomeReviewService().review(limit=50)
        evidence = next((row for row in review["recent"] if row["id"] == outcome_id
                         and row["agent"] == sender and row["assessment"] == "accepted"), None)
        if evidence is None:
            raise ValueError("Dispatcher evidence not found")
        return self._deliver([{"sender": sender, "recipient": recipient,
            "content": f"Dispatcher accepted the preceding task. Outcome reference: {outcome_id}."}],
            origin="dispatcher_receipt")

    def _deliver(self, messages, *, origin):
        # Validate/redact every message before performing any write.
        result = AgentCollaborationService.communicate(messages)
        if result.get("success") is not True:
            return result
        now = datetime.now(UTC).isoformat()
        rows = [{"id": str(uuid4()), **message, "created_at": now,
                 "acknowledged_at": None, "origin": origin}
                for message in result["messages"]]
        def append(data):
            existing = self._validate(data)
            if len(existing) + len(rows) > self.MAX_RECORDS:
                raise ValueError("Mailbox capacity reached")
            existing.extend(rows)
            self._validate(data)
            return {"success": True, "messages": rows, "count": len(rows),
                    "delivery_status": "stored_in_recipient_inbox", "executed": False}
        return self.store.update(append, self._default())

    def inbox(self, recipient, limit=50, offset=0):
        if recipient not in self.AGENTS or type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or not 0 <= offset <= self.MAX_RECORDS:
            raise ValueError("Invalid inbox query")
        rows = self._validate(self.store.read(self._default()))
        matches = [row for row in reversed(rows) if row["recipient"] == recipient]
        return {"success": True, "recipient": recipient, "total": len(matches),
                "messages": matches[offset:offset + limit], "executed": False}

    def acknowledge(self, recipient, message_id):
        if recipient not in self.AGENTS or not isinstance(message_id, str) or len(message_id) != 36:
            raise ValueError("Invalid acknowledgment")
        def update(data):
            rows = self._validate(data)
            row = next((r for r in rows if r["recipient"] == recipient and r["id"] == message_id), None)
            if row is None:
                raise KeyError("Message not found")
            if row["acknowledged_at"] is None:
                row["acknowledged_at"] = datetime.now(UTC).isoformat()
            self._validate(data)
            return {"success": True, "message": row, "executed": False}
        return self.store.update(update, self._default())
