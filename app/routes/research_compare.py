from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.services.research.research_comparison_service import ResearchComparisonService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/research", tags=["Research"])
service = ResearchComparisonService()

class ResearchCompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    research_ids: list[str] = Field(min_length=2, max_length=10)

@router.post("/compare")
def compare(request: ResearchCompareRequest):
    authority = run_through_main_brain(
        f"Compare research records: {', '.join(request.research_ids)}",
        metadata={"operation": "research.compare"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try: return {"success": True, "comparison": service.compare(request.research_ids)}
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc
