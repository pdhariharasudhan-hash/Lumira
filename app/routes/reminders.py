from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.reminders.reminder_service import ReminderService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/reminders", tags=["reminders"])
_service = ReminderService()


class ReminderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)
    due_at: str = Field(min_length=1, max_length=40)
    session_id: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=200)
    goal_id: str | None = Field(default=None, max_length=128)


def perform(operation):
    try:
        return operation()
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Reminder store unavailable") from exc


@router.post("")
def create_reminder(request: ReminderCreateRequest):
    return perform(lambda: _service.create(**request.model_dump()))


@router.get("")
def list_reminders():
    return perform(_service.list)


@router.get("/due")
@router.post("/check-due")
def due_reminders():
    return perform(_service.due)


@router.post("/{reminder_id}/cancel")
def cancel_reminder(reminder_id: str):
    return perform(lambda: _service.cancel(reminder_id))
