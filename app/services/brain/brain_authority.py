from app.services.brain.brain_request import BrainRequest
from app.services.brain.brain_service import BrainService
from app.services.brain.public_brain_view import public_brain_state, public_brain_trace


def run_through_main_brain(
    message: str,
    *,
    session_id: str | None = None,
    workspace: str = "default",
    project_id: str | None = None,
    metadata: dict | None = None,
):
    """Run an external execution request through Lumira's authoritative Brain."""
    response = BrainService().execute(
        BrainRequest(
            message=message.strip(),
            session_id=session_id or "",
            workspace=workspace,
            project=project_id,
            metadata=dict(metadata or {}),
        )
    )
    if response.success is not True:
        return {
            "authorized": False,
            "brain_response": response,
            "brain": {
                "state": public_brain_state(response.state),
                "trace": public_brain_trace(response.trace),
                "error": response.error,
            },
        }
    return {
        "authorized": True,
        "brain_response": response,
        "brain": {
            "state": public_brain_state(response.state),
            "trace": public_brain_trace(response.trace),
        },
    }
