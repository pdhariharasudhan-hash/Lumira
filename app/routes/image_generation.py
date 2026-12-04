from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.image.image_generation_service import ImageGenerationService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter()


class ImageGenerationRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4_000)
    image_type: str = Field(default="image", pattern=r"^(image|diagram|blueprint|schematic)$")
    session_id: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=128)


@router.post("/images/generate")
def generate_image(request: ImageGenerationRequest):
    """Generate an image and persist successful output as an artifact."""
    authority = run_through_main_brain(
        request.prompt,
        session_id=request.session_id,
        project_id=request.project_id,
        metadata={"operation": "image.generate"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "current_stage": "validate",
            "last_completed_stage": None,
            "final_status": "rejected",
            "retry_count": 0,
            "brain": authority["brain"],
        })
    result = ImageGenerationService().generate(request.prompt, request.image_type)
    if result.get("success"):
        return result

    code = result.get("code")
    if code in {"external_provider_consent_required", "local_provider_blocked"}:
        raise HTTPException(status_code=403, detail=result)
    if code in {"provider_policy_unavailable", "provider_policy_invalid"}:
        raise HTTPException(status_code=503, detail=result)
    if code in {"provider_unavailable", "resource_pressure_deferred"}:
        headers = {"Retry-After": "30"} if code == "resource_pressure_deferred" else None
        raise HTTPException(status_code=503, detail=result, headers=headers)
    if code in {
        "invalid_prompt",
        "invalid_provider_output",
        "invalid_provider_response",
        "image_size_limit_exceeded",
    }:
        raise HTTPException(status_code=422, detail=result)
    raise HTTPException(status_code=502, detail=result)
