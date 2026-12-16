from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.services.inventor.circuit_planning_service import CircuitPlanningService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/electronics/circuit", tags=["Circuit Planning"])
service = CircuitPlanningService()

class CircuitPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    supply_voltage: float | None = Field(default=None, gt=0, le=1000)
    components: list[str] = Field(min_length=1, max_length=100)
    requirements: list[str] = Field(default_factory=list, max_length=100)

@router.post("/plan")
def create_plan(request: CircuitPlanRequest):
    authority = run_through_main_brain(
        f"Plan circuit {request.title}",
        metadata={"operation": "electronics.circuit.plan"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try:
        return {"success": True, "plan": service.plan(**request.model_dump())}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
