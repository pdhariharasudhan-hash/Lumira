"""Shared admission control for memory-heavy local agent and workflow workers.

This is an in-process concurrency gate, not a process killer or an OS-level
resource manager. It intentionally defaults to one slot whenever telemetry
or the resource profile cannot safely justify additional concurrency.
"""
from __future__ import annotations

from collections import deque
from threading import RLock
from time import monotonic, time
from uuid import uuid4
from typing import Any

from app.services.resources.resource_budget_service import ResourceBudgetService


class LocalExecutionGate:
    """Coordinate local worker admission across agents and workflow stages."""

    MAX_SUPPORTED_CONCURRENCY = 2
    _lock = RLock()
    _active: dict[str, dict[str, Any]] = {}
    _events: deque[dict[str, Any]] = deque(maxlen=200)

    @classmethod
    def _capacity(cls) -> tuple[int, str, str]:
        try:
            guidance = ResourceBudgetService().execution_guidance()
        except Exception:
            return 1, "unknown", "resource_guidance_unavailable"

        pressure = guidance.get("resource_pressure")
        configured = guidance.get("max_concurrent_agents")
        if pressure == "normal" and type(configured) is int:
            capacity = max(1, min(cls.MAX_SUPPORTED_CONCURRENCY, configured))
            return capacity, pressure, "resource_policy"
        if pressure in {"constrained", "critical"}:
            return 1, pressure, "memory_pressure"
        return 1, "unknown", "resource_pressure_unverified"

    @classmethod
    def acquire(cls, operation: str) -> dict[str, Any]:
        """Try to reserve one local worker slot without waiting or queueing."""
        if not isinstance(operation, str) or not operation.strip() or len(operation) > 80:
            return {
                "allowed": False,
                "code": "invalid_execution_operation",
                "message": "A bounded operation name is required.",
            }

        capacity, pressure, source = cls._capacity()
        with cls._lock:
            active_count = len(cls._active)
            if active_count >= capacity:
                cls._events.append({
                    "operation": operation.strip(),
                    "outcome": "deferred",
                    "reason": "local_execution_capacity_reached",
                    "active_count": active_count,
                    "capacity": capacity,
                    "resource_pressure": pressure,
                    "timestamp": time(),
                })
                return {
                    "allowed": False,
                    "code": "local_execution_capacity_reached",
                    "message": "Local execution capacity is occupied; the new task was deferred.",
                    "active": active_count,
                    "capacity": capacity,
                    "resource_pressure": pressure,
                    "policy_source": source,
                }

            token = uuid4().hex
            cls._active[token] = {
                "operation": operation.strip(),
                "started": monotonic(),
                "started_at": time(),
                "capacity_at_admission": capacity,
                "resource_pressure": pressure,
            }
            cls._events.append({
                "operation": operation.strip(),
                "outcome": "admitted",
                "active_count": active_count + 1,
                "capacity": capacity,
                "resource_pressure": pressure,
                "timestamp": time(),
            })
            return {
                "allowed": True,
                "token": token,
                "active": active_count + 1,
                "capacity": capacity,
                "resource_pressure": pressure,
                "policy_source": source,
            }

    @classmethod
    def quarantine(cls, token: str | None, reason: str = "worker_exit_unconfirmed") -> bool:
        """Retain a worker slot when its child process may still be alive."""
        if not isinstance(token, str) or not token:
            return False
        if not isinstance(reason, str) or not reason.isidentifier() or len(reason) > 80:
            reason = "worker_exit_unconfirmed"
        with cls._lock:
            record = cls._active.get(token)
            if record is None:
                return False
            record["quarantined"] = True
            record["quarantine_reason"] = reason
            cls._events.append({
                "operation": record["operation"],
                "outcome": "quarantined",
                "reason": reason,
                "active_count": len(cls._active),
                "timestamp": time(),
            })
            return True

    @classmethod
    def release(cls, token: str | None) -> bool:
        """Release a confirmed worker token; quarantined tokens remain fail-closed."""
        if not isinstance(token, str) or not token:
            return False
        with cls._lock:
            record = cls._active.get(token)
            if record is None or record.get("quarantined") is True:
                return False
            del cls._active[token]
            cls._events.append({
                "operation": record["operation"],
                "outcome": "released",
                "elapsed_ms": round((monotonic() - record["started"]) * 1000, 1),
                "active_count": len(cls._active),
                "capacity_at_admission": record["capacity_at_admission"],
                "timestamp": time(),
            })
            return True

    @classmethod
    def status(cls) -> dict[str, Any]:
        capacity, pressure, source = cls._capacity()
        with cls._lock:
            return {
                "active": len(cls._active),
                "max_concurrent": capacity,
                "resource_pressure": pressure,
                "policy_source": source,
                "active_operations": [
                    {
                        "operation": item["operation"],
                        "started_at": item["started_at"],
                        "quarantined": item.get("quarantined") is True,
                        **(
                            {"quarantine_reason": item["quarantine_reason"]}
                            if item.get("quarantined") is True else {}
                        ),
                    }
                    for item in cls._active.values()
                ],
                "recent_events": list(cls._events)[-50:],
                "sample_scope": "last_200_in_process_events",
            }
