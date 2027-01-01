"""
Deterministic Personal capability service.
"""

from typing import Any, Dict


class PersonalCapabilityService:

    def personal_context(self, request):
        return self._result("personal_context", request, "personal context management")

    def goals(self, request):
        return self._result("goals", request, "goal management")

    def tasks(self, request):
        return self._result("tasks", request, "task management")

    def reminders(self, request):
        return self._result("reminders", request, "reminder management")

    def notes(self, request):
        return self._result("notes", request, "note management")

    def calendar(self, request, *, start_at=None, end_at=None):
        """Read the explicitly selected calendar range; never infer or mutate events."""
        from app.services.personal.calendar_service import CalendarService
        from app.services.persistence.atomic_json_store import PersistenceIntegrityError
        if start_at is None or end_at is None:
            return {"success": False, "status": "rejected", "code": "calendar_range_required",
                    "message": "Provide an explicit offset-aware start and end time."}
        try:
            events = CalendarService().list(start_at, end_at)
        except (PersistenceIntegrityError, OSError):
            return {"success": False, "status": "failed", "code": "calendar_unavailable"}
        except ValueError:
            return {"success": False, "status": "rejected", "code": "invalid_calendar_range"}
        return {"success": True, "status": "completed", "capability": "calendar",
                "events": events[:100], "total_events": len(events), "truncated": len(events) > 100,
                "basis": "local scheduled events only", "read_only": True}

    @staticmethod
    def _result(capability, request, objective):
        return {
            "success": True,
            "capability": capability,
            "request": request.strip() if isinstance(request, str) else "",
            "objective": objective,
            "steps": [
                "identify request",
                "identify relevant personal context",
                "prepare requested operation",
                "verify operation",
            ],
            "status": "accept",
        }
