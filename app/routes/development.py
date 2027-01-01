from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from app.services.autonomous_development.autonomous_development_service import AutonomousDevelopmentService
from app.services.autonomous_development.development_audit_service import DevelopmentAuditService
from app.services.autonomous_development.development_backlog_service import DevelopmentBacklogService
from app.services.autonomous_development.development_task_planner import DevelopmentTaskPlanner
from app.services.autonomous_development.local_development_worker_manager import LocalDevelopmentWorkerManager
from app.services.autonomous_development.local_git_checkpoint_service import GitCheckpointError
from app.services.autonomous_development.worker.development_worker import DevelopmentWorker
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.work_items.work_item_service import WorkItemService
from app.services.workflow_recovery.run_recovery_service import RunRecoveryService
from app.services.workspace.windows_sandbox_provider import WindowsSandboxProvider
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/development", tags=["Autonomous Development"])
WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
MEMORY_ROOT = WORKSPACE_ROOT / "memory"


class DevelopmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    goal: str = Field(min_length=1, max_length=10_000)
    confirmed: StrictBool
    session_id: str | None = Field(default=None, max_length=128)


class ExecuteNextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program_id: str = Field(min_length=1, max_length=128)
    task_id: str = Field(min_length=1, max_length=128)
    confirmed: StrictBool
    session_id: str | None = Field(default=None, max_length=128)


class LocalWorkerStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["full_development", "remaining_features", "fix_bugs", "test_application", "prepare_release"]
    duration_seconds: StrictInt = Field(default=10_800, ge=60, le=10_800)
    confirmed: StrictBool
    session_id: str | None = Field(default=None, max_length=128)


class LocalWorkerControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: StrictBool
    session_id: str | None = Field(default=None, max_length=128)


def _backlog() -> DevelopmentBacklogService:
    return DevelopmentBacklogService(MEMORY_ROOT / "development_backlog.json")


def _work_items() -> WorkItemService:
    return WorkItemService(MEMORY_ROOT / "work_items.json")


def _recovery() -> RunRecoveryService:
    return RunRecoveryService(MEMORY_ROOT / "workflow_runs.json")


def _autonomy() -> AutonomyPermissionService:
    return AutonomyPermissionService(MEMORY_ROOT / "autonomy_permissions.json")


def _audit_stack() -> tuple[DevelopmentBacklogService, DevelopmentAuditService]:
    backlog = _backlog()
    audit = DevelopmentAuditService(
        DevelopmentWorker(WORKSPACE_ROOT),
        work_items=_work_items(),
        recovery=_recovery(),
        backlog=backlog,
    )
    return backlog, audit


def _authorize_brain(instruction: str, session_id: str | None) -> dict[str, Any]:
    authority = run_through_main_brain(instruction, session_id=session_id)
    if not isinstance(authority, dict) or authority.get("authorized") is not True:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "main_brain_rejected",
                "message": "Lumira's Main Brain did not authorize this development operation.",
                "brain": authority.get("brain") if isinstance(authority, dict) else None,
            },
        )
    return authority


def _public_sandbox_status(status: Any) -> dict[str, Any]:
    if isinstance(status, dict):
        available = status.get("available") is True
        provider = status.get("provider")
        reason = status.get("reason")
    else:
        available = getattr(status, "available", False) is True
        provider = getattr(status, "provider", None)
        reason = getattr(status, "reason", None)
    return {
        "available": available,
        "provider": provider,
        "reason": reason or ("verified" if available else "windows_sandbox_unavailable"),
    }


def _program_summary(
    program: dict[str, Any],
    *,
    include_tasks: bool = False,
) -> dict[str, Any]:
    tasks = program.get("tasks", [])
    counts = {
        state: sum(1 for task in tasks if task.get("status") == state)
        for state in ("planned", "in_progress", "blocked", "completed", "failed")
    }
    return {
        "program_id": program.get("program_id"),
        "goal": program.get("goal"),
        "status": program.get("status"),
        "task_count": len(tasks),
        "task_counts": counts,
        "current_task_id": program.get("current_task_id"),
        "completion_blockers": program.get("completion_blockers", []),
        "created_at": program.get("created_at"),
        "updated_at": program.get("updated_at"),
        **({
            "tasks": [
                {
                    "task_id": task.get("task_id"),
                    "objective": task.get("objective"),
                    "priority": task.get("priority"),
                    "status": task.get("status"),
                    "dependencies": task.get("dependencies", []),
                    "attempts": task.get("attempts", 0),
                }
                for task in tasks[:50]
            ],
        } if include_tasks else {}),
    }


@router.get("/status")
def development_status():
    try:
        backlog_path = MEMORY_ROOT / "development_backlog.json"
        programs = _backlog().list_programs() if backlog_path.is_file() else []
        sandbox = _public_sandbox_status(WindowsSandboxProvider().status())
        resources = ResourceBudgetService().snapshot()
        autonomy_path = MEMORY_ROOT / "autonomy_permissions.json"
        permission_status = (
            _autonomy().status()
            if autonomy_path.is_file()
            else {
                "success": True,
                "permissions": {
                    "code.execute": {"enabled": False},
                    "agent.dispatch": {"enabled": False},
                    "workflow.run": {"enabled": False},
                },
                "recent_events": [],
            }
        )
    except (OSError, PersistenceIntegrityError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "development_status_unavailable", "message": "Development status storage or diagnostics are unavailable."},
        ) from exc

    active = next(
        (program for program in programs if program.get("status") in {"planned", "in_progress", "blocked"}),
        None,
    )
    next_task = (
        _backlog().next_ready_task(active["program_id"])
        if active is not None
        else None
    )
    enabled = permission_status.get("permissions", {}).get("code.execute", {}).get("enabled") is True
    sandbox_ready = isinstance(sandbox, dict) and sandbox.get("available") is True
    blockers = []
    if not sandbox_ready:
        blockers.append(sandbox.get("reason", "windows_sandbox_unavailable"))
    if not enabled:
        blockers.append("autonomous_code_execute_permission_not_granted")

    return {
        "success": True,
        "workspace": "Lumira repository",
        "sandbox": sandbox,
        "resources": resources,
        "autonomy": permission_status,
        "execution_available": sandbox_ready and enabled,
        "execution_blockers": blockers,
        "active_program": _program_summary(active, include_tasks=True) if active else None,
        "next_ready_task": {
            key: next_task.get(key)
            for key in ("task_id", "objective", "priority", "dependencies", "attempts")
        } if next_task else None,
        "programs": [_program_summary(program) for program in programs[:20]],
    }


@router.post("/audit")
def audit_development(request: DevelopmentRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required to inspect the repository.")
    _authorize_brain(
        "Audit the Lumira repository without modifying files or executing project code.",
        request.session_id,
    )
    try:
        _, audit_service = _audit_stack()
        result = audit_service.run()
    except (OSError, PersistenceIntegrityError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "development_audit_unavailable", "message": "Repository audit could not complete safely."},
        ) from exc
    return {"success": True, "audit": result, "changes_applied": False, "commands_executed": 0}


@router.post("/plan")
def create_development_plan(request: DevelopmentRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required to save a development plan.")
    _authorize_brain(
        "Create or update a bounded development backlog from verified Lumira repository audit findings. Do not execute code.",
        request.session_id,
    )
    try:
        backlog, audit_service = _audit_stack()
        audit = audit_service.run()
        planner = DevelopmentTaskPlanner(backlog)
        program = planner.create_or_resume_program(request.goal, audit)
    except (OSError, PersistenceIntegrityError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "development_plan_unavailable", "message": "The development plan could not be saved safely."},
        ) from exc

    return {
        "success": True,
        "program": _program_summary(program),
        "tasks": program.get("tasks", []),
        "audit": {
            "file_count": audit.get("file_count", 0),
            "finding_count": len(audit.get("findings", [])),
            "completion_ready": audit.get("completion_ready") is True,
            "completion_blockers": audit.get("completion_blockers", []),
        },
        "execution_started": False,
    }


@router.post("/execute-next")
def execute_next_development_task(request: ExecuteNextRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required to execute a development task.")
    _authorize_brain(
        "Execute the explicitly selected next Lumira development backlog task under existing OS sandbox and autonomy permissions.",
        request.session_id,
    )

    sandbox = _public_sandbox_status(WindowsSandboxProvider().status())
    if sandbox.get("available") is not True:
        reason = sandbox.get("reason", "windows_sandbox_unavailable")
        raise HTTPException(
            status_code=423,
            detail={
                "code": reason,
                "message": "Development execution is blocked until the real Windows Sandbox provider reports ready. No code was applied or executed.",
                "sandbox": sandbox,
            },
        )

    try:
        autonomy = _autonomy()
        authorization = autonomy.authorize("code.execute", autonomous=True)
        if authorization.get("allowed") is not True:
            raise HTTPException(status_code=403, detail=authorization)
        backlog = _backlog()
        program = backlog.get_program(request.program_id)
        if program is None:
            raise HTTPException(status_code=404, detail="Development program not found.")
        task = backlog.next_ready_task(request.program_id)
        if task is None or task.get("task_id") != request.task_id:
            raise HTTPException(
                status_code=409,
                detail={"code": "development_task_not_ready", "message": "The selected task is not the next dependency-ready task. Refresh the queue."},
            )

        service = AutonomousDevelopmentService(
            workspace=WORKSPACE_ROOT,
            work_items=_work_items(),
            recovery=_recovery(),
            backlog=backlog,
            autonomy_service=autonomy,
        )
        result = service.execute(
            task["objective"],
            session_id=request.session_id,
            autonomous=True,
            _backlog_program_id=request.program_id,
            _backlog_task=task,
        )
    except HTTPException:
        raise
    except (OSError, PersistenceIntegrityError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "development_execution_unavailable", "message": "The development task could not start safely."},
        ) from exc

    return {"success": result.get("success") is True, "result": result}


@router.get("/programs/{program_id}")
def get_development_program(program_id: str):
    try:
        program = _backlog().get_program(program_id)
    except (OSError, PersistenceIntegrityError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "development_backlog_unavailable", "message": "Development backlog storage is unavailable."},
        ) from exc
    if program is None:
        raise HTTPException(status_code=404, detail="Development program not found.")
    return {"success": True, "program": program}



@router.get("/local-worker/status")
def local_worker_status():
    try:
        return LocalDevelopmentWorkerManager(WORKSPACE_ROOT).status()
    except (OSError, PersistenceIntegrityError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "local_worker_status_unavailable", "message": "Local worker state is unavailable."},
        ) from exc


@router.post("/local-worker/start")
def start_local_worker(request: LocalWorkerStartRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required to start the detached local worker.")
    _authorize_brain(
        "Start Lumira's detached local development worker with a durable queue and the configured deadline. "
        "The worker may inspect and queue work; code edits, builds and tests remain gated by code.execute permission "
        "and the real Windows Sandbox. Do not broaden the requested mode.",
        request.session_id,
    )
    try:
        return LocalDevelopmentWorkerManager(WORKSPACE_ROOT).start(
            mode=request.mode,
            duration_seconds=request.duration_seconds,
        )
    except (ValueError, OSError, PersistenceIntegrityError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "local_worker_start_failed", "message": "The detached local worker could not be started safely."},
        ) from exc
    except RuntimeError as exc:
        code = str(exc)
        raise HTTPException(
            status_code=409,
            detail={"code": code, "message": "The local worker could not accept this start request."},
        ) from exc


def _control_local_worker(action: str, request: LocalWorkerControlRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail=f"Explicit confirmation is required to {action} the local worker.")
    _authorize_brain(
        f"{action.capitalize()} Lumira's detached local development worker at a safe task boundary.",
        request.session_id,
    )
    manager = LocalDevelopmentWorkerManager(WORKSPACE_ROOT)
    try:
        if action == "pause":
            worker = manager.pause()
        elif action == "resume":
            worker = manager.resume()
        elif action == "stop":
            worker = manager.stop()
        else:
            raise ValueError("unsupported worker control")
        return {"success": True, "worker": worker}
    except (ValueError, OSError, PersistenceIntegrityError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "local_worker_control_failed", "message": "Local worker control could not complete safely."},
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": str(exc), "message": "The local worker could not accept this control request."},
        ) from exc


@router.post("/local-worker/pause")
def pause_local_worker(request: LocalWorkerControlRequest):
    return _control_local_worker("pause", request)


@router.post("/local-worker/resume")
def resume_local_worker(request: LocalWorkerControlRequest):
    return _control_local_worker("resume", request)


@router.post("/local-worker/stop")
def stop_local_worker(request: LocalWorkerControlRequest):
    return _control_local_worker("stop", request)


@router.post("/local-worker/rollback")
def rollback_local_worker_checkpoint(request: LocalWorkerControlRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Explicit confirmation is required before rolling back a local checkpoint.")
    _authorize_brain(
        "Roll back the most recent local autonomous-development checkpoint in its isolated Git worktree only. "
        "Do not modify the owner's primary working tree or branch.",
        request.session_id,
    )
    manager = LocalDevelopmentWorkerManager(WORKSPACE_ROOT)
    try:
        result = manager.rollback_last_checkpoint()
        return {"success": True, "rollback": result, "worker": manager.status()["worker"]}
    except (GitCheckpointError, ValueError, OSError, PersistenceIntegrityError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "local_worker_rollback_failed", "message": "The isolated worker checkpoint could not be rolled back safely."},
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": str(exc), "message": "The local worker is not at a safe rollback boundary."},
        ) from exc
