from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.routes.personal_os import perform
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/vision")


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image: str = Field(min_length=1, description="base64 data-URL or raw base64 PNG/JPEG/WebP")
    prompt: str | None = Field(default=None, max_length=4000)


class IdentifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image: str = Field(min_length=1)


def _authorized(operation: str, detail: str):
    authority = run_through_main_brain(detail, metadata={"operation": operation})
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })


@router.post("/analyze")
def analyze(request: AnalyzeRequest):
    _authorized("vision.image.analyze", "Analyze a captured image")
    from app.services.vision.vision_pipeline import analyze_image, decode_image
    def go():
        raw = decode_image(request.image)
        return analyze_image(raw, request.prompt)
    return perform(go)


@router.post("/components/identify")
def identify_component(request: IdentifyRequest):
    _authorized("vision.component.identify", "Identify electronic components in an image")
    from app.services.vision.vision_pipeline import decode_image, identify_component
    def go():
        return identify_component(decode_image(request.image))
    return perform(go)


@router.get("/status")
def status():
    from app.services.vision.vision_pipeline import vision_status
    return vision_status()
