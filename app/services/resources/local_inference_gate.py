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
        pressure = ResourceBudgetService().execution_guidance().get("resource_pressure")
        if pressure != "normal":
            known_pressure = pressure if pressure in {"constrained", "critical"} else "unknown"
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
            return {"active": cls._active, "max_concurrent": 1, "recent_events": list(cls._events)[-50:]}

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
