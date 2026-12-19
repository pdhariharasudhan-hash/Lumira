"""Owner-local API for the bounded W02 Mediator prototype."""
from fastapi import APIRouter, HTTPException, Request
from app.services.mediator.mediator_models import MediatorRequest
from app.services.mediator.mediator_service import MediatorPolicyError, MediatorService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/mediator", tags=["Mediator"])


@router.post("/w02/run")
def run_w02_mediator(payload: MediatorRequest, request: Request):
    """Run a read-only W02 evidence request under the authenticated principal."""
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, dict):
        raise HTTPException(status_code=401, detail="Authenticated principal required")

    actor = principal.get("owner_id") or principal.get("subject")
    if not isinstance(actor, str) or not actor.strip():
        raise HTTPException(status_code=403, detail="Mediator actor identity unavailable")
    authority = run_through_main_brain(
        f"Run read-only W02 reconciliation operation {payload.operation}",
        metadata={"operation": "mediator.w02.run", "actor": actor},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })

    try:
        result = MediatorService().handle(payload, actor=actor)
    except MediatorPolicyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Do not expose filesystem paths or internal exception messages.
        raise HTTPException(status_code=503, detail="Mediator service unavailable") from exc

    if result.status == "blocked":
        raise HTTPException(status_code=503, detail=result.model_dump())
    return result.model_dump()
