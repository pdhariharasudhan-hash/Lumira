from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.notifications.notification_service import NotificationService
from app.services.notifications.notification_insights_service import NotificationInsightsService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/notifications", tags=["notifications"])
_service = NotificationService()
_insights = NotificationInsightsService(_service)


class NotificationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=2000)
    level: str = Field(default="info", max_length=20)
    session_id: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=200)
    goal_id: str | None = Field(default=None, max_length=128)


def perform(operation):
    try:
        return operation()
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Notification store unavailable") from exc


@router.post("")
def create_notification(request: NotificationCreateRequest):
    return perform(lambda: _service.create(**request.model_dump()))


@router.get("")
def list_notifications(unread_only: bool = False):
    return perform(lambda: _service.list(unread_only))


@router.post("/{notification_id}/read")
def mark_notification_read(notification_id: str):
    return perform(lambda: _service.mark_read(notification_id))


@router.post("/read-all")
def mark_all_notifications_read():
    return perform(_service.mark_all_read)


@router.delete("/{notification_id}")
def delete_notification(notification_id: str):
    return perform(lambda: _service.delete(notification_id))


@router.get("/insights")
def notification_insights():
    return perform(_insights.summary)
