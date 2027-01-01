from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from app.services.personal.calendar_service import CalendarService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/calendar", tags=["Calendar"])

class EventInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    start_at: str = Field(min_length=1, max_length=40)
    end_at: str = Field(min_length=1, max_length=40)

def perform(operation):
    try:
        return {"success": True, **operation(CalendarService())}
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Calendar unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404, "Event not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@router.get("")
def list_events(start_at: str = Query(max_length=40), end_at: str = Query(max_length=40), include_cancelled: bool = False):
    return perform(lambda service: {"events": service.list(start_at, end_at, include_cancelled)})

@router.post("", status_code=201)
def create_event(request: EventInput):
    return perform(lambda service: service.save(**request.model_dump()))

@router.patch("/{event_id}")
def update_event(event_id: str, request: EventInput):
    return perform(lambda service: service.save(**request.model_dump(), event_id=event_id))

@router.post("/{event_id}/cancel")
def cancel_event(event_id: str):
    return perform(lambda service: {"event": service.cancel(event_id)})
