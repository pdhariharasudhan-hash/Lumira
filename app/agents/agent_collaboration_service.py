from __future__ import annotations

import json
from typing import Any

from app.agents.agent_manager import AgentManager
from app.services.sessions.session_manager_service import redact_sensitive_value


class AgentCollaborationService:
    """Bounded structured collaboration over the existing agent manager."""

    MAX_MESSAGES = 8
    MAX_TASKS = 3
    MAX_OUTCOMES = 8
    MAX_RESULT_BYTES = 250_000
    AGENTS = frozenset({"planner_agent", "research_agent", "code_agent"})
    SUCCESS_STATES = frozenset({"completed", "planned", "accept", "accepted", "success"})

    def __init__(self, manager: AgentManager | None = None):
        self.manager = manager or AgentManager()

    @classmethod
    def _bounded_object(cls, value: Any) -> bool:
        if not isinstance(value, dict):
            return False
        try:
            return len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")) <= cls.MAX_RESULT_BYTES
        except (TypeError, ValueError, UnicodeError, RecursionError):
            return False

    @classmethod
    def _successful(cls, result: Any) -> bool:
        if not cls._bounded_object(result) or result.get("success") is not True:
            return False
        for key in ("state", "status", "final_status"):
            if key in result:
                state = result[key]
                if not isinstance(state, str) or state.strip().casefold() not in cls.SUCCESS_STATES:
                    return False
        return True

    @classmethod
    def communicate(cls, messages: list[dict[str, Any]]) -> dict[str, Any]:
        if not isinstance(messages, list) or not 1 <= len(messages) <= cls.MAX_MESSAGES:
            return {"success": False, "code": "invalid_message_count"}
        normalized = []
        for message in messages:
            if not isinstance(message, dict) or set(message) != {"sender", "recipient", "content"}:
                return {"success": False, "code": "invalid_message"}
            sender, recipient, content = (message.get(key) for key in ("sender", "recipient", "content"))
            if not all(isinstance(value, str) and value.strip() for value in (sender, recipient, content)):
                return {"success": False, "code": "invalid_message"}
            if sender not in cls.AGENTS or recipient not in cls.AGENTS:
                return {"success": False, "code": "unknown_agent"}
            if len(content) > 5000:
                return {"success": False, "code": "message_too_large"}
            normalized.append({"sender": sender, "recipient": recipient, "content": redact_sensitive_value(content.strip())})
        # This endpoint validates a proposed message batch. It does not execute
        # recipients or claim that delivery occurred.
        return {"success": True, "messages": normalized, "count": len(normalized), "delivery_status": "validated_not_delivered"}

    def collaborate(self, tasks: list[dict[str, str]]) -> dict[str, Any]:
        if not isinstance(tasks, list) or not 1 <= len(tasks) <= self.MAX_TASKS:
            return {"success": False, "code": "invalid_task_count"}
        normalized, seen = [], set()
        for task in tasks:
            if not isinstance(task, dict) or set(task) != {"agent", "task"}:
                return {"success": False, "code": "invalid_task"}
            agent, prompt = task.get("agent"), task.get("task")
            if (not isinstance(agent, str) or agent not in self.AGENTS or
                not isinstance(prompt, str) or not prompt.strip() or len(prompt) > AgentManager.MAX_TASK_LENGTH):
                return {"success": False, "code": "invalid_task"}
            key = (agent, prompt.strip())
            if key in seen:
                return {"success": False, "code": "duplicate_task"}
            seen.add(key)
            normalized.append(key)

        results = []
        for index, (agent, prompt) in enumerate(normalized):
            try:
                result = self.manager.run(agent, prompt)
            except Exception:
                result = {"success": False, "state": "failed", "code": "agent_dispatch_failed"}
            if not self._bounded_object(result):
                result = {"success": False, "state": "failed", "code": "invalid_agent_result"}
            succeeded = self._successful(result)
            if not succeeded and result.get("success") is True:
                result = {"success": False, "state": "failed", "code": "inconsistent_agent_result"}
            results.append({"agent": agent, "task": redact_sensitive_value(prompt), "result": redact_sensitive_value(result)})
            if not succeeded:
                return {"success": False, "state": "failed", "code": "agent_failed", "results": results,
                        "remaining_tasks": len(normalized) - len(results)}
            if index + 1 < len(normalized) and isinstance(result.get("outcome_review_id"), str):
                from app.agents.agent_mailbox_service import AgentMailboxService
                try:
                    receipt = AgentMailboxService().dispatch_receipt(
                        agent, normalized[index + 1][0], result["outcome_review_id"])
                    results[-1]["handoff"] = {"stored": receipt.get("success") is True,
                        "message_id": receipt["messages"][0]["id"], "executed": False}
                except (ValueError, OSError, KeyError, IndexError):
                    results[-1]["handoff"] = {"stored": False, "executed": False}
        return {"success": True, "state": "completed", "results": results, "remaining_tasks": 0}

    @classmethod
    def evaluate(cls, results: list[dict[str, Any]]) -> dict[str, Any]:
        if not isinstance(results, list) or not 1 <= len(results) <= cls.MAX_OUTCOMES:
            return {"success": False, "code": "invalid_results"}
        if any(not cls._bounded_object(item) for item in results):
            return {"success": False, "code": "invalid_result"}
        accepted, rejected = [], []
        for item in results:
            target = accepted if cls._successful(item.get("result")) else rejected
            target.append(redact_sensitive_value(item))
        return {"success": not rejected, "accepted": len(accepted), "rejected": len(rejected),
                "results": accepted, "rejected_results": rejected, "basis": "caller_supplied_outcomes_not_independently_verified"}

    @classmethod
    def optimize(cls, results: list[dict[str, Any]]) -> dict[str, Any]:
        """Summarize reported outcomes without changing agent allocation policy."""
        if not isinstance(results, list) or not 1 <= len(results) <= cls.MAX_OUTCOMES:
            return {"success": False, "code": "invalid_results"}
        by_agent: dict[str, dict[str, int]] = {}
        for item in results:
            if not cls._bounded_object(item) or not isinstance(item.get("agent"), str) or item["agent"] not in cls.AGENTS:
                return {"success": False, "code": "invalid_result"}
            agent = item["agent"]
            metrics = by_agent.setdefault(agent, {"runs": 0, "successes": 0, "failures": 0})
            metrics["runs"] += 1
            metrics["successes" if cls._successful(item.get("result")) else "failures"] += 1
        recommendations = [
            {"agent": agent, "success_rate": round(metrics["successes"] / metrics["runs"], 3),
             "recommendation": "retain allocation" if metrics["successes"] == metrics["runs"]
             else "investigate failures before increasing allocation"}
            for agent, metrics in sorted(by_agent.items())
        ]
        return {"success": True, "metrics": by_agent, "recommendations": recommendations,
                "basis": "caller_supplied_outcomes_not_independently_verified", "policy_changed": False}
