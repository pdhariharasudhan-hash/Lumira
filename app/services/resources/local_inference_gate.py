from __future__ import annotations

import threading
import time
from collections import deque
from typing import Any, Callable

from app.services.resources.resource_budget_service import ResourceBudgetService


class LocalInferenceDeferred(RuntimeError):
    """Raised when another local-model request already owns the inference slot."""


class LocalInferenceGate:
    """Process-wide bounded gate for local-model inference."""

    _lock = threading.RLock()
    _active = 0
    _events: deque[dict[str, Any]] = deque(maxlen=500)

    @classmethod
    def run(cls, operation: str, provider: str, fn: Callable[[], Any], *, timeout: float = 1.0) -> Any:
        # An occupied slot cannot admit another request. Skip the expensive
        # system-memory sample on this path; still sample before a new admission.
        with cls._lock:
            if cls._active >= 1:
                cls._record(operation, provider, "deferred", "single_local_inference_limit")
                raise LocalInferenceDeferred(
                    "Another local model request is active; inference was deferred."
                )
        from app.services.personal.local_operations_service import LocalResourceControl
        try:
            paused = LocalResourceControl().paused()
        except (ValueError, OSError):
            cls._record(operation, provider, "deferred", "resource_control_unavailable")
            raise LocalInferenceDeferred("Local resource control is unavailable.")
        if paused:
            cls._record(operation, provider, "deferred", "user_paused")
            raise LocalInferenceDeferred("New local inference requests are paused by the user.")
        pressure = ResourceBudgetService().execution_guidance().get("resource_pressure")
        if pressure != "normal":
            known_pressure = pressure if pressure in {"constrained", "critical"} else "unknown"
            # Ordinary chat uses the small default model and is the app's primary
            # function; on 8 GB hosts "constrained" (e.g. ~1-1.7 GiB free) is the
            # normal idle state, so deferring chat there makes LUMIRA unusable.
            # Heavy operations (agents, media, multi-step work) still defer.
            # "critical" and unverifiable ("unknown") pressure still defer chat.
            if operation == "chat" and known_pressure == "constrained":
                cls._record(operation, provider, "admitted", "resource_pressure_constrained_chat")
            else:
                cls._record(
                    operation,
                    provider,
                    "deferred",
                    f"resource_pressure_{known_pressure}",
                )
                reason = (
                    f"system memory pressure is {known_pressure}"
                    if known_pressure != "unknown"
                    else "available system memory could not be verified"
                )
                raise LocalInferenceDeferred(
                    f"Local inference was deferred because {reason}."
                )

        with cls._lock:
            if cls._active >= 1:
                cls._record(operation, provider, "deferred", "single_local_inference_limit")
                raise LocalInferenceDeferred(
                    "Another local model request is active; inference was deferred."
                )
            cls._active += 1
            started = time.monotonic()
        try:
            result = fn()
            cls._record(operation, provider, "completed", elapsed_ms=round((time.monotonic() - started) * 1000, 1))
            return result
        except BaseException as exc:
            cls._record(operation, provider, "failed", type(exc).__name__, elapsed_ms=round((time.monotonic() - started) * 1000, 1))
            raise
        finally:
            with cls._lock:
                cls._active -= 1

    @classmethod
    def status(cls) -> dict[str, Any]:
        with cls._lock:
            events = list(cls._events)
            outcomes = {key: sum(item["outcome"] == key for item in events)
                        for key in ("completed", "failed", "deferred")}
            durations = sorted(item["elapsed_ms"] for item in events
                               if item["outcome"] == "completed" and "elapsed_ms" in item)
            median = None
            if durations:
                middle = len(durations) // 2
                median = durations[middle] if len(durations) % 2 else round((durations[middle-1] + durations[middle]) / 2, 1)
            return {"active": cls._active, "max_concurrent": 1,
                    "recent_events": events[-50:], "sample_count": len(events),
                    "outcome_counts": outcomes, "median_completed_ms": median,
                    "sample_scope": "last_500_in_process_events",
                    "occupied_slot_deferrals": sum(item.get("detail") == "single_local_inference_limit" for item in events)}

    @classmethod
    def _record(cls, operation: str, provider: str, outcome: str, detail: str | None = None, **extra: Any) -> None:
        event = {
            "operation": operation,
            "provider": provider,
            "outcome": outcome,
            "timestamp": time.time(),
            **extra,
        }
        if detail:
            event["detail"] = detail
        with cls._lock:
            cls._events.append(event)
