from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import (
    GenericInput
)

from app.agents.workflow_engine import (
    WorkflowEngine
)
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter()


@router.post(
    "/run"
)
def run_pipeline(
    request: GenericInput
):

    authority = run_through_main_brain(
        request.input,
        session_id=request.session_id,
        workspace=request.workspace_id,
        project_id=request.project_id,
    )
    if authority["authorized"] is not True:
        return {
            "success": False,
            "endpoint": "run",
            "status": "failed",
            "data": {
                "success": False,
                "state": "rejected",
                "current_stage": "validate",
                "last_completed_stage": None,
                "final_status": "rejected",
                "retry_count": 0,
                "code": "brain_validation_failed",
                "message": "Lumira's main brain rejected the workflow before execution.",
            },
            "brain": authority["brain"],
        }

    result = (

        WorkflowEngine()
        .execute(
            request.input,
            session_id=request.session_id,
        )
    )

    return {

        "success":
        result[
            "success"
        ],

        "endpoint":
        "run",

        "status":
        "ok" if result.get("success") else result.get("state", "failed"),

        "data":
        result
    }


class WorkflowOptimizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[str] = Field(min_length=1, max_length=WorkflowEngine.MAX_STEPS)


@router.post("/runs/optimize-plan")
def optimize_workflow_plan(request: WorkflowOptimizationRequest):
    """Preview ordering and missing dependencies without executing a stage."""
    return {**WorkflowEngine.optimize_plan(request.steps), "mode": "preview_only"}


@router.get("/runs")
def list_runs(limit: int = Query(default=50, ge=0, le=200)):
    from app.services.workflow_recovery.run_recovery_service import RunRecoveryService

    return {"runs": RunRecoveryService().list_runs(limit)}


@router.get("/runs/{run_id}")
def inspect_run(run_id: str):
    result = WorkflowEngine().inspect(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="run not found")
    return result


@router.post("/runs/{run_id}/resume")
def resume_run(run_id: str):
    run = WorkflowEngine().inspect(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    authority = run_through_main_brain(
        str(run.get("goal", "")),
        session_id=run.get("session_id"),
    )
    if authority["authorized"] is not True:
        return {
            "success": False,
            "run_id": run_id,
            "state": "rejected",
            "current_stage": "validate",
            "last_completed_stage": None,
            "final_status": "rejected",
            "retry_count": 0,
            "code": "brain_validation_failed",
            "brain": authority["brain"],
        }
    result = WorkflowEngine().resume(run_id)
    if result.get("code") == "run_not_found":
        raise HTTPException(status_code=404, detail="run not found")
    if result.get("code") == "session_closed":
        raise HTTPException(status_code=409, detail="closed sessions cannot resume workflow runs")
    if result.get("code") in {"manual_reconciliation_required", "resume_limit_reached", "run_already_completed"}:
        raise HTTPException(status_code=409, detail=result)
    return result


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str):
    if not WorkflowEngine.cancel(run_id):
        raise HTTPException(status_code=409, detail="run has no active capability process")
    return {"success": True, "run_id": run_id, "status": "cancellation_requested"}
