from fastapi import APIRouter

from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.resources.local_inference_gate import LocalInferenceGate
from app.services.resources.local_execution_gate import LocalExecutionGate

router = APIRouter(prefix="/resources", tags=["Resources"])
_service = ResourceBudgetService()


@router.get("/runtime")
def get_runtime_resources():
    """Return host memory measurements and live local inference/worker admission state."""
    snapshot = _service.snapshot()
    snapshot["local_inference"] = LocalInferenceGate.status()
    snapshot["local_execution"] = LocalExecutionGate.status()
    return snapshot


@router.get("/policy")
def get_resource_policy():
    """Return the current conservative execution budget for capability consumers."""
    return _service.execution_guidance()
