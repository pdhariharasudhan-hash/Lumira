from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.web.web_resource_service import WebResourceError, WebResourceService
from app.services.brain.brain_authority import run_through_main_brain


router = APIRouter(prefix="/web", tags=["web"])
service = WebResourceService()


class WebResourceRequest(BaseModel):
    url: str = Field(min_length=8, max_length=4096)
    session_id: str | None = Field(default=None, max_length=128)


@router.post("/fetch")
async def fetch_web_resource(request: WebResourceRequest):
    authority = run_through_main_brain(
        f"Fetch approved web resource {request.url}",
        session_id=request.session_id,
        metadata={"operation": "web.fetch"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try:
        return await service.fetch(request.url)
    except WebResourceError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "unsafe_or_unavailable_url", "message": str(exc)},
        ) from exc
