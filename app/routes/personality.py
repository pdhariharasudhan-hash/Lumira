from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.routes.personal_os import perform

router = APIRouter(prefix="/personality", tags=["Personality"])


class PersonalityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = Field(min_length=1, max_length=20)
    confirmed: bool = False


# Personality selection is a local user preference, like /ai-mode and
# /system-prompt: guarded by confirmed=true, not Brain execution
# authorization (which rejects non-task administrative operations).


@router.get("")
def current():
    from app.services.personal.personality_service import PersonalityService
    return perform(lambda: PersonalityService().current())


@router.put("")
def set_mode(request: PersonalityUpdate):
    from app.services.personal.personality_service import MODES
    if request.mode not in MODES:
        raise HTTPException(422, f"unknown personality; supported: {', '.join(MODES)}")
    if request.confirmed is not True:
        raise HTTPException(409, "Set confirmed=true to change the personality")
    from app.services.personal.personality_service import PersonalityService
    return perform(lambda: PersonalityService().set(request.mode))
