from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.routes.personal_os import perform
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/personality", tags=["Personality"])


class PersonalityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: str = Field(min_length=1, max_length=20)
    confirmed: bool = False


def _gate(detail: str, operation: str):
    authority = run_through_main_brain(detail, metadata={"operation": operation})
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })


@router.get("")
def current():
    from app.services.personal.personality_service import PersonalityService
    return perform(lambda: PersonalityService().current())


@router.put("")
def set_mode(request: PersonalityUpdate):
    from app.services.personal.personality_service import MODES
    if request.mode not in MODES:
        raise HTTPException(422, f"unknown personality; supported: {', '.join(MODES)}")
    _gate(f"Switch assistant personality to {request.mode}", "personality.set")
    if request.confirmed is not True:
        raise HTTPException(409, "Set confirmed=true to change the personality")
    from app.services.personal.personality_service import PersonalityService
    return perform(lambda: PersonalityService().set(request.mode))
