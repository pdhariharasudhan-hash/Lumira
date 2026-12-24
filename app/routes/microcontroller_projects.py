from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.services.inventor.microcontroller_project_service import MicrocontrollerProjectService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/electronics/microcontroller", tags=["Microcontroller Projects"])
service = MicrocontrollerProjectService()

class ScaffoldRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform: str = Field(min_length=1, max_length=50)
    objective: str = Field(min_length=1, max_length=5000)
    peripherals: list[str] = Field(default_factory=list, max_length=50)

@router.post("/scaffold")
def scaffold(request: ScaffoldRequest):
    authority = run_through_main_brain(
        f"Scaffold a {request.platform} project: {request.objective}",
        metadata={"operation": "electronics.microcontroller.scaffold"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try:
        return {"success": True, "project": service.scaffold(**request.model_dump())}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
