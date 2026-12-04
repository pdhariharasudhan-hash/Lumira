from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.workspace.project_terminal_service import ProjectTerminalService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter()
service = ProjectTerminalService()


class TerminalRequest(BaseModel):
    project: str = Field(min_length=1, max_length=100)
    version: str = Field(pattern=r"^v[1-9][0-9]{0,8}$")
    command_id: str = Field(min_length=1, max_length=40)
    trusted_project: bool = False
    session_id: str | None = Field(default=None, max_length=128)


@router.get("/projects/{project}/{version}/terminal/commands")
def terminal_commands(project: str, version: str):
    return {"success": True, "commands": service.list_commands()}


@router.post("/projects/{project}/{version}/terminal/run")
def terminal_run(project: str, version: str, payload: TerminalRequest):
    if payload.project != project or payload.version != version:
        return {"success": False, "code": "path_mismatch", "message": "Project path and payload must match."}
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
    return service.run(
        project,
        version,
        payload.command_id,
        trusted_project=payload.trusted_project,
    )


@router.get("/projects/{project}/{version}/terminal/runs")
def terminal_runs(project: str, version: str):
    return {"success": True, "runs": service.list_runs(project, version)}
