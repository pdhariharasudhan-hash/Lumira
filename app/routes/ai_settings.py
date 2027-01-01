from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.routes.personal_os import perform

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


# Model selection is a local user preference, like /ai-mode and /system-prompt:
# it is guarded by the explicit confirmed=true flag, not by Brain execution
# authorization (which only applies to actionable tasks and always rejected
# these administrative operations).
def _require_confirmed(confirmed: bool, action: str):
    if confirmed is not True:
        raise HTTPException(409, f"Set confirmed=true to {action}")


@router.get("/status")
def status():
    from app.services.personal.ai_model_settings import AISettings
    return perform(lambda: AISettings().status())


@router.post("/select")
def select(request: SelectRequest):
    _require_confirmed(request.confirmed, "change the model selection")
    from app.services.personal.ai_model_settings import AISettings
    try:
        return perform(lambda: AISettings().select(request.role, request.model))
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/clear")
def clear(request: RoleRequest):
    _require_confirmed(request.confirmed, "clear the selection")
    from app.services.personal.ai_model_settings import AISettings
    return perform(lambda: AISettings().clear(request.role))


@router.post("/test")
def test(request: RoleRequest):
    from app.services.personal.ai_model_settings import AISettings
    try:
        return perform(lambda: AISettings().test(request.role))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
