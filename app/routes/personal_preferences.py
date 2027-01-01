from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.services.personal.preference_profile_service import PreferenceProfileService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/personal-preferences", tags=["Personal Preferences"])

class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1, max_length=100)
    value: str = Field(max_length=5000)

def perform(operation):
    try:
        return {"success": True, **operation(PreferenceProfileService())}
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Preference store unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@router.get("")
def list_preferences():
    return perform(lambda service: {"preferences": service.list()})

@router.get("/task-priority")
def task_priority():
    return perform(lambda service: {"priority": service.task_priority()})

@router.put("")
def set_preference(request: PreferenceUpdate):
    return perform(lambda service: {"preference": service.set(request.key, request.value)})

@router.delete("/{key}")
def remove_preference(key: str):
    def remove(service):
        if not service.remove(key):
            raise HTTPException(404, "Preference not found")
        return {"deleted": True}
    return perform(remove)
