from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.workspace.terminal_runtime import create_project_terminal_service
from app.services.features.feature_registry_service import FeatureRegistryService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter()
service = create_project_terminal_service()


def _terminal_feature_enabled() -> bool:
    """A verified sandbox is necessary, but not permission to activate a feature."""
    try:
        return FeatureRegistryService().is_enabled("terminal") is True
    except Exception:
        return False


def _terminal_runtime_readiness() -> dict:
    readiness = service.execution_readiness()
    if readiness["execution_enabled"] and not _terminal_feature_enabled():
        return {"execution_enabled": False, "reason": "terminal_feature_not_enabled"}
    return readiness


class TerminalRequest(BaseModel):
    project: str = Field(min_length=1, max_length=100)
    version: str = Field(pattern=r"^v[1-9][0-9]{0,8}$")
    command_id: str = Field(min_length=1, max_length=40)
    trusted_project: bool = False
    session_id: str | None = Field(default=None, max_length=128)


@router.get("/projects/{project}/{version}/terminal/commands")
def terminal_commands(project: str, version: str):
    return {"success": True, "commands": service.list_commands(), **_terminal_runtime_readiness()}


@router.post("/projects/{project}/{version}/terminal/run")
def terminal_run(project: str, version: str, payload: TerminalRequest):
    if payload.project != project or payload.version != version:
        return {"success": False, "code": "path_mismatch", "message": "Project path and payload must match."}
    # Fail closed before requesting authority for a currently unavailable capability.
    # A ready sandbox still requires Main Brain authorization before any execution.
    readiness = service.execution_readiness()
    if not readiness["execution_enabled"]:
        return {"success": False, "code": "project_execution_disabled",
                "message": "Terminal execution is unavailable.",
                "sandbox_reason": readiness.get("reason", "unavailable")}
    if not _terminal_feature_enabled():
        return {"success": False, "code": "terminal_feature_not_enabled",
                "message": "Project terminal feature must be activated before execution."}
    if payload.trusted_project is not True:
        return {"success": False, "code": "trust_confirmation_required",
                "message": "Execution requires explicit confirmation of project trust."}
    authority = run_through_main_brain(
        f"Run allowed terminal command {payload.command_id} in project {project}/{version}",
        session_id=payload.session_id,
        project_id=project,
    )
    if authority["authorized"] is not True:
        return {
            "success": False,
            "code": "brain_validation_failed",
            "current_stage": "validate",
            "last_completed_stage": None,
            "final_status": "rejected",
            "retry_count": 0,
            "brain": authority["brain"],
        }
    # Revalidate persisted activation after Brain completes, so a feature
    # deactivated during authorization cannot dispatch a command.
    if not _terminal_feature_enabled():
        return {"success": False, "code": "terminal_feature_not_enabled",
                "message": "Project terminal feature was deactivated before execution."}
    return service.run(
        project,
        version,
        payload.command_id,
        trusted_project=payload.trusted_project,
    )


@router.get("/projects/{project}/{version}/terminal/runs")
def terminal_runs(project: str, version: str):
    return {"success": True, "runs": service.list_runs(project, version)}
