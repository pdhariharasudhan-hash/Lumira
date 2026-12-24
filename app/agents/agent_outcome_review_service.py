"""Bounded local review of actual dispatcher outcomes; no policy mutation."""
from datetime import datetime, UTC
from pathlib import Path
from uuid import uuid4
import math

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class AgentOutcomeReviewService:
    AGENTS = {"planner_agent", "research_agent", "code_agent"}
    SUCCESS_STATES = {"completed", "planned", "accept", "accepted", "success"}
    MAX_RECORDS = 1000

    def __init__(self, path: str | Path = "memory/agent_outcomes.json"):
        self.store = AtomicJsonStore(path)

    @staticmethod
    def _default():
        return {"schema_version": 1, "outcomes": []}

    @classmethod
    def _validate(cls, data):
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise PersistenceIntegrityError("Invalid agent outcome schema")
        rows = data.get("outcomes")
        if not isinstance(rows, list) or len(rows) > cls.MAX_RECORDS:
            raise PersistenceIntegrityError("Invalid agent outcome collection")
        ids = set()
        for row in rows:
            try:
                if not isinstance(row, dict) or row["agent"] not in cls.AGENTS or row["assessment"] not in {"accepted", "not_accepted"}:
                    raise ValueError()
                if not isinstance(row["id"], str) or not row["id"] or row["id"] in ids:
                    raise ValueError()
                ids.add(row["id"])
                duration = row["duration_ms"]
                if duration is not None and (type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0):
                    raise ValueError()
                if datetime.fromisoformat(row["created_at"]).tzinfo is None:
                    raise ValueError()
            except (ValueError, TypeError, KeyError) as exc:
                raise PersistenceIntegrityError("Invalid agent outcome record") from exc
        return rows

    def record(self, agent, result):
        if agent not in self.AGENTS or not isinstance(result, dict):
            raise ValueError("Unsupported outcome")
        state = result.get("state")
        accepted = result.get("success") is True and isinstance(state, str) and state.strip().casefold() in self.SUCCESS_STATES
        for key in ("status", "final_status"):
            if key in result and (not isinstance(result[key], str) or result[key].strip().casefold() not in self.SUCCESS_STATES):
                accepted = False
        child = result.get("result")
        if isinstance(child, dict):
            for key in ("state", "status", "final_status"):
                if key in child and (not isinstance(child[key], str) or child[key].strip().casefold() not in self.SUCCESS_STATES):
                    accepted = False
        duration = result.get("duration_ms")
        if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
            duration = None
        row = {"id": str(uuid4()), "agent": agent, "assessment": "accepted" if accepted else "not_accepted",
               "duration_ms": duration, "created_at": datetime.now(UTC).isoformat()}
        def append(data):
            rows = self._validate(data)
            if len(rows) >= self.MAX_RECORDS:
                raise ValueError("Outcome retention capacity reached")
            rows.append(row)
            return row["id"]
        return self.store.update(append, self._default())

    def review(self, limit=50):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Invalid review limit")
        rows = self._validate(self.store.read(self._default()))
        by_agent = {}
        for row in rows:
            metrics = by_agent.setdefault(row["agent"], {"attempts": 0, "accepted": 0, "not_accepted": 0})
            metrics["attempts"] += 1
            metrics[row["assessment"]] += 1
        recommendations = []
        for agent, metrics in sorted(by_agent.items()):
            count = metrics["attempts"]
            rate = round(metrics["accepted"] / count, 3)
            # Conservative review only: no automated increases in authority,
            # concurrency, tool access, or execution budget.
            advice = ("review_nonaccepted_outcomes" if metrics["not_accepted"]
                      else "insufficient_samples" if count < 3
                      else "retain_current_allocation")
            recommendations.append({"agent": agent, "sample_count": count,
                                    "acceptance_rate": rate, "recommendation": advice})
        return {"success": True, "basis": "local_dispatcher_runtime_outcomes_not_semantic_verification",
                "policy_changed": False, "total": len(rows), "metrics": by_agent,
                "recommendations": recommendations,
                "recent": list(reversed(rows[-limit:]))}
