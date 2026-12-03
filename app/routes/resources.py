from fastapi import APIRouter

from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.resources.local_inference_gate import LocalInferenceGate

router = APIRouter(prefix="/resources", tags=["Resources"])
_service = ResourceBudgetService()


@router.get("/runtime")
def get_runtime_resources():
    """Return best-effort host memory measurements and Lumira's advisory resource profile."""
    snapshot = _service.snapshot()
    snapshot["local_inference"] = LocalInferenceGate.status()
    return snapshot


@router.get("/policy")
def get_resource_policy():
    """Return the current conservative execution budget for capability consumers."""
    return _service.execution_guidance()
