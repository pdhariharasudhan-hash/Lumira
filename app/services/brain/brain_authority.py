import logging

from app.services.brain.brain_response import BrainResponse
from app.services.brain.brain_request import BrainRequest
from app.services.brain.brain_service import BrainService
from app.services.brain.public_brain_view import public_brain_state, public_brain_trace


logger = logging.getLogger(__name__)


def is_valid_main_brain_response(
    response: object,
    *,
    require_execution_ready: bool = True,
) -> bool:
    if not isinstance(response, BrainResponse) or response.success is not True:
        return False
    state = response.state
    if state is None or state.status != "completed":
        return False
    if not require_execution_ready:
        return True
    verification_result = getattr(state, "verification_result", None)
    return (
        isinstance(verification_result, dict)
        and verification_result.get("ready_for_execution") is True
    )


def run_through_main_brain(
    message: str,
    *,
    session_id: str | None = None,
    workspace: str = "default",
    project_id: str | None = None,
    metadata: dict | None = None,
):
    """Run an external execution request through Lumira's authoritative Brain."""
    try:
        response = BrainService().execute(
            BrainRequest(
                message=message.strip(),
                session_id=session_id or "",
                workspace=workspace,
                project=project_id,
                metadata={
                    **dict(metadata or {}),
                    "require_execution_ready": True,
                },
            )
        )
    except Exception as exc:
        logger.exception("Main Brain authorization failed")
        return {
            "authorized": False,
            "brain": {
                "state": None,
                "trace": [],
                "error": "Main Brain authorization could not be completed.",
                "code": "main_brain_unavailable",
                "error_type": type(exc).__name__,
            },
        }

    state = response.state if isinstance(response, BrainResponse) else None
    valid_authorization = is_valid_main_brain_response(response)
    if not valid_authorization:
        error = (
            response.error
            if isinstance(response, BrainResponse) and isinstance(response.error, str)
            else "Main Brain did not return a valid execution authorization."
        )
        return {
            "authorized": False,
            "brain_response": response if isinstance(response, BrainResponse) else None,
            "brain": {
                "state": public_brain_state(state),
                "trace": public_brain_trace(response.trace)
                if isinstance(response, BrainResponse)
                else [],
                "error": error,
                "code": "main_brain_validation_failed",
            },
        }

    return {
        "authorized": True,
        "brain_response": response,
        "brain": {
            "state": public_brain_state(state),
            "trace": public_brain_trace(response.trace),
        },
    }
