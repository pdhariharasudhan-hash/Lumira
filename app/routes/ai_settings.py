from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.routes.personal_os import perform
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/ai-settings", tags=["AI Settings"])


class SelectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(chat|coding|vision)$")
    model: str = Field(min_length=1, max_length=160)
    confirmed: bool = False


class RoleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(chat|coding|vision)$")
    confirmed: bool = False


def _gate(detail: str, operation: str):
    authority = run_through_main_brain(detail, metadata={"operation": operation})
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })


@router.get("/status")
def status():
    from app.services.personal.ai_model_settings import AISettings
    return perform(lambda: AISettings().status())


@router.post("/select")
def select(request: SelectRequest):
    _gate(f"Select {request.role} model {request.model}", "ai_settings.select")
    if request.confirmed is not True:
        raise HTTPException(409, "Set confirmed=true to change the model selection")
    from app.services.personal.ai_model_settings import AISettings
    try:
        return perform(lambda: AISettings().select(request.role, request.model))
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/clear")
def clear(request: RoleRequest):
    _gate(f"Clear {request.role} model selection", "ai_settings.clear")
    if request.confirmed is not True:
        raise HTTPException(409, "Set confirmed=true to clear the selection")
    from app.services.personal.ai_model_settings import AISettings
    return perform(lambda: AISettings().clear(request.role))


@router.post("/test")
def test(request: RoleRequest):
    _gate(f"Test {request.role} model connection", "ai_settings.test")
    from app.services.personal.ai_model_settings import AISettings
    try:
        return perform(lambda: AISettings().test(request.role))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
