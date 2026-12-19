from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Any

from app.services.autonomous_development.autonomous_development_service import AutonomousDevelopmentService
from app.services.autonomous_development.development_audit_service import DevelopmentAuditService
from app.services.autonomous_development.development_backlog_service import DevelopmentBacklogService
from app.services.autonomous_development.development_task_planner import DevelopmentTaskPlanner
from app.services.autonomous_development.feature_matrix_queue import FeatureMatrixQueueSeeder
from app.services.autonomous_development.worker.development_worker import DevelopmentWorker
from app.services.autonomous_development.local_development_state import LocalDevelopmentStateStore
from app.services.autonomous_development.local_git_checkpoint_service import LocalGitCheckpointService
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
from app.services.brain.brain_authority import run_through_main_brain
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.work_items.work_item_service import WorkItemService
from app.services.workflow_recovery.run_recovery_service import RunRecoveryService
from app.services.workspace.windows_sandbox_provider import WindowsSandboxProvider


class LocalAutonomousDevelopmentWorker:
    """Detached local process: durable polling, queue maintenance and gated task execution."""

    POLL_SECONDS = 2
    BLOCKED_POLL_SECONDS = 5
    MAX_TASK_SECONDS = 210

    def __init__(self, workspace: str | Path, run_id: str, engine_root: str | Path | None = None) -> None:
        self.workspace = Path(workspace).resolve()
        self.engine_root = Path(engine_root).resolve() if engine_root else Path(__file__).resolve().parents[3]
        self.run_id = run_id
        self.memory = self.engine_root / "memory"
        self.git = LocalGitCheckpointService(self.engine_root)
        self.state = LocalDevelopmentStateStore(self.memory / "local_development_worker.sqlite3")
        self.backlog = DevelopmentBacklogService(self.memory / "development_backlog.json")
        self.sandbox = WindowsSandboxProvider()
        self.autonomy = AutonomyPermissionService(self.memory / "autonomy_permissions.json")
        self.work_items = WorkItemService(self.memory / "work_items.json")
        self.recovery = RunRecoveryService(self.memory / "workflow_runs.json")

    def _event(self, level: str, name: str, message: str, details: dict[str, Any] | None = None) -> None:
        self.state.append_event(level, name, message, details or {})

    def _is_current_run(self) -> bool:
        snapshot = self.state.snapshot()
        return snapshot.get("run_id") == self.run_id

    def _heartbeat(self, **changes: Any) -> None:
        from datetime import UTC, datetime

        self.state.update(
            heartbeat_at=datetime.now(UTC).isoformat(),
            **changes,
        )

    def _seed_and_audit(self) -> dict[str, Any]:
        seeded = FeatureMatrixQueueSeeder(self.workspace, self.backlog).seed()
        self._event("info", "feature_matrix_reconciled", "The persistent queue was reconciled against unchecked module criteria.", seeded)
        audit_worker = DevelopmentWorker(self.workspace)
        audit = DevelopmentAuditService(
            audit_worker,
            work_items=self.work_items,
            recovery=self.recovery,
            backlog=self.backlog,
        ).run()
        program_id = seeded["program_id"]
        if self.backlog.get_program(program_id) is not None:
            self.backlog.update_audit(
                program_id,
                {
                    **audit,
                    "queue_kind": "feature_matrix",
                    "source": "LUMIRA_FEATURE_MATRIX.md",
                },
            )
            audit_tasks = DevelopmentTaskPlanner(self.backlog).plan(
                "Resolve verified repository audit findings",
                audit,
            )
            if audit_tasks:
                self.backlog.append_tasks(program_id, audit_tasks)
        self._event(
            "info",
            "repository_audit_completed",
            "Read-only repository and feature-integration audit completed.",
            {
                "file_count": audit.get("file_count", 0),
                "finding_count": len(audit.get("findings", [])),
                "completion_ready": audit.get("completion_ready") is True,
                "completion_blockers": audit.get("completion_blockers", []),
            },
        )
        return seeded

    def _brain_authorized(self, task: dict[str, Any]) -> bool:
        instruction = (
            "Authorize one explicitly queued Lumira development task. "
            "Use only the task objective and its recorded acceptance criteria; "
            "do not broaden scope. Require existing permissions and the real Windows Sandbox. "
            f"Task: {task.get('objective', '')}"
        )
        result = run_through_main_brain(instruction)
        allowed = isinstance(result, dict) and result.get("authorized") is True
        self._event(
            "info" if allowed else "warning",
            "main_brain_authorization",
            "Main Brain authorized the queued task." if allowed else "Main Brain did not authorize the queued task.",
            {"task_id": task.get("task_id"), "authorized": allowed},
        )
        return allowed

    def _execute_one(self, program_id: str, task: dict[str, Any]) -> None:
        task_id = task["task_id"]
        permission = self.autonomy.authorize("code.execute", autonomous=True)
        if permission.get("allowed") is not True:
            self._event("warning", "task_permission_blocked", "The task remains queued because code.execute permission is not granted.", {"task_id": task_id, "code": permission.get("code")})
            self._heartbeat(stop_reason="autonomous_code_execute_permission_not_granted")
            return
        if not self._brain_authorized(task):
            self._heartbeat(stop_reason="main_brain_rejected_task")
            return

        run_state = self.state.snapshot()
        deadline = run_state.get("deadline_epoch")
        if isinstance(deadline, (int, float)) and deadline - time.time() < self.MAX_TASK_SECONDS:
            self._heartbeat(status="deadline_reached", stop_reason="insufficient_time_for_bounded_task")
            self._event("info", "deadline_reached", "The worker did not begin another task because the remaining run window was shorter than its configured task bound.")
            return

        status = self.sandbox.status()
        if not status.available:
            self._heartbeat(stop_reason=str(status.reason))
            self._event("warning", "sandbox_gate_blocked", "Generated code was not requested or applied because Windows Sandbox is unavailable.", {"reason": status.reason, "task_id": task_id})
            return

        resources = ResourceBudgetService().snapshot()
        if resources.get("resource_pressure") != "normal":
            self._heartbeat(stop_reason="resource_pressure_" + str(resources.get("resource_pressure", "unknown")))
            self._event("warning", "resource_gate_deferred", "Task execution deferred because host memory pressure is not normal.", {"resource_pressure": resources.get("resource_pressure"), "memory": resources.get("memory")})
            return

        self._heartbeat(current_task_id=task_id, stop_reason=None)
        self._event("info", "task_started", "A dependency-ready feature-matrix task started in the local worker.", {"task_id": task_id, "objective": task.get("objective")})
        service = AutonomousDevelopmentService(
            workspace=self.workspace,
            work_items=self.work_items,
            recovery=self.recovery,
            backlog=self.backlog,
            autonomy_service=self.autonomy,
        )
        # Keep each task bounded so pause/stop/deadline requests are checked often.
        deadline = run_state.get("deadline_epoch")
        remaining_seconds = int(deadline - time.time()) if isinstance(deadline, (int, float)) else self.MAX_TASK_SECONDS
        service.development_loop.worker.deadline_epoch = deadline if isinstance(deadline, (int, float)) else None
        sandbox_provider = service.development_loop.worker.sandbox_provider
        if hasattr(sandbox_provider, "deadline_epoch"):
            sandbox_provider.deadline_epoch = deadline if isinstance(deadline, (int, float)) else None
        service.development_loop.worker.max_iterations = 1
        service.development_loop.worker.timeout_seconds = max(10, min(45, remaining_seconds - 130))
        for provider_name in service.development_loop.worker.code_generator.registry.list():
            provider = service.development_loop.worker.code_generator.registry.get(provider_name)
            if provider is not None and hasattr(provider, "timeout"):
                provider.timeout = max(10, min(45, remaining_seconds - 130, int(provider.timeout)))
        result = service.execute(
            task["objective"],
            autonomous=True,
            _backlog_program_id=program_id,
            _backlog_task=task,
        )
        try:
            run_state = self.state.snapshot()
            branch = str(run_state.get("branch_name") or "")
            checkpoint = self.git.checkpoint(
                self.workspace,
                branch,
                f"task {task_id} - {'completed' if result.get('success') is True else 'incomplete'}",
            )
            self.state.update(
                last_checkpoint=checkpoint.get("head_commit") or run_state.get("last_checkpoint"),
                last_task_id=task_id if checkpoint.get("created") else run_state.get("last_task_id"),
            )
            self._event(
                "info" if checkpoint.get("created") else "warning",
                "development_checkpoint_created" if checkpoint.get("created") else "development_checkpoint_empty",
                checkpoint.get("message", "Worker checkpoint evaluated."),
                checkpoint,
            )
        except Exception as exc:
            self._event("error", "development_checkpoint_failed", "The task result is preserved, but its Git checkpoint could not be created.", {"task_id": task_id, "error_type": type(exc).__name__})
            self._heartbeat(last_error=f"checkpoint_failed:{type(exc).__name__}")
        self._heartbeat(current_task_id=None)
        self._event(
            "info" if result.get("success") is True else "error",
            "task_finished" if result.get("success") is True else "task_blocked_or_failed",
            "The local development task returned a successful result." if result.get("success") is True else "The local development task did not pass its complete execution and verification loop.",
            {"task_id": task_id, "state": result.get("state"), "code": result.get("code"), "message": result.get("message"), "success": result.get("success") is True},
        )

    def _next_task(self, program_id: str, mode: str) -> dict[str, Any] | None:
        program = self.backlog.get_program(program_id)
        if program is None:
            return None
        candidates = [
            task for task in program.get("tasks", [])
            if task.get("status") == "planned"
            and task.get("attempts", 0) < self.backlog.MAX_ATTEMPTS
            and set(task.get("dependencies", [])).issubset({
                item.get("task_id") for item in program.get("tasks", [])
                if item.get("status") == "completed"
            })
        ]
        if mode == "remaining_features":
            candidates = [
                task for task in candidates
                if isinstance(task.get("audit_evidence"), dict)
                and isinstance(task["audit_evidence"].get("module_id"), str)
            ]
        elif mode == "test_application":
            candidates = [task for task in candidates if "M14" in str(task.get("objective", ""))]
        elif mode == "prepare_release":
            candidates = [task for task in candidates if any(
                module in str(task.get("objective", "")) for module in ("M11", "M12", "M13", "M14")
            )]
        elif mode == "fix_bugs":
            candidates = [task for task in candidates if str(task.get("category", "")).casefold() in {
                "bug", "defect", "integration", "security", "recovery"
            } or any(word in str(task.get("objective", "")).casefold() for word in ("bug", "defect", "fix", "repair"))]
        if not candidates:
            return None
        candidates.sort(key=lambda task: (-int(task.get("priority", 0)), int(task.get("order", 0)), str(task.get("created_at", ""))))
        return candidates[0]

    def run(self) -> int:
        if not self._is_current_run():
            return 3

        snapshot = self.state.snapshot()
        try:
            identity = self.git.verify_worktree(
                self.workspace,
                str(snapshot.get("branch_name") or ""),
            )
        except Exception as exc:
            self._heartbeat(status="failed", last_error=f"isolated_worktree_rejected:{type(exc).__name__}")
            self._event("error", "isolated_worktree_rejected", "Worker refused to start because its isolated worktree/branch could not be verified.")
            return 6
        self._event("info", "isolated_worktree_verified", "Development is isolated to a dedicated local Git worktree.", identity)
        if snapshot.get("status") not in {"starting", "running", "resuming"}:
            return 0
        self._heartbeat(status="running", pid=os.getpid())
        self._event("info", "worker_process_started", "Detached local development worker process is running independently of the desktop client.", {"pid": os.getpid(), "deadline_at": snapshot.get("deadline_at")})

        try:
            seeded = self._seed_and_audit()
        except Exception as exc:
            self._heartbeat(status="failed", last_error=f"queue_audit_failed: {type(exc).__name__}")
            self._event("error", "queue_audit_failed", "Local queue audit failed. No generated code was applied.", {"error_type": type(exc).__name__})
            return 4

        program_id = str(snapshot.get("program_id") or seeded["program_id"])
        blocked_logged_at = 0.0
        sandbox_status = None
        sandbox_checked_at = 0.0
        while True:
            if not self._is_current_run():
                return 0
            snapshot = self.state.snapshot()
            deadline = snapshot.get("deadline_epoch")
            if isinstance(deadline, (int, float)) and time.time() >= deadline:
                self._heartbeat(status="deadline_reached", current_task_id=None, stop_reason="configured_deadline_reached")
                self._event("info", "deadline_reached", "The worker stopped because its configured development window expired.", {"deadline_at": snapshot.get("deadline_at")})
                return 0
            state = snapshot.get("status")

            if state == "pause_requested":
                self._heartbeat(status="paused", current_task_id=None)
                self._event("info", "worker_paused", "Local development worker paused at a safe task boundary.")
                continue
            if state == "paused":
                time.sleep(self.POLL_SECONDS)
                continue
            if state == "stop_requested":
                self._heartbeat(status="stopped", current_task_id=None, stop_reason="user_stop")
                self._event("warning", "worker_stopped", "Local development worker stopped by explicit owner request.")
                return 0
            if state not in {"running", "starting", "resuming"}:
                return 0

            if not self.backlog.get_program(program_id):
                self._heartbeat(status="failed", last_error="development_program_missing")
                self._event("error", "program_missing", "The selected durable development program no longer exists.")
                return 5

            now = time.monotonic()
            if sandbox_status is None or now - sandbox_checked_at >= 30:
                sandbox_status = self.sandbox.status()
                sandbox_checked_at = now
            permission = self.autonomy.authorize("code.execute", autonomous=True)
            if not sandbox_status.available:
                if now - blocked_logged_at >= 60:
                    self._event("warning", "sandbox_unavailable", "Read-only queue and audit operations remain available; code generation, edits, builds and tests are blocked until the real Windows Sandbox is ready.", {"reason": sandbox_status.reason})
                    blocked_logged_at = now
                self._heartbeat(stop_reason=str(sandbox_status.reason))
                time.sleep(self.BLOCKED_POLL_SECONDS)
                continue
            if permission.get("allowed") is not True:
                self._heartbeat(stop_reason="autonomous_code_execute_permission_not_granted")
                time.sleep(self.BLOCKED_POLL_SECONDS)
                continue

            mode = str(snapshot.get("mode") or "full_development")
            task = self._next_task(program_id, mode)
            if task is None:
                program = self.backlog.get_program(program_id) or {}
                if program.get("status") == "completed":
                    self._heartbeat(status="completed", stop_reason="all_queued_tasks_completed")
                    self._event("info", "program_completed", "All queued tasks reached their recorded completion state.")
                    return 0
                self._heartbeat(stop_reason="no_dependency_ready_task")
                time.sleep(self.BLOCKED_POLL_SECONDS)
                continue

            try:
                self._execute_one(program_id, task)
            except Exception as exc:
                self._heartbeat(current_task_id=None, last_error=f"task_failed: {type(exc).__name__}")
                try:
                    self.backlog.update_task(
                        program_id,
                        task["task_id"],
                        status="blocked",
                        last_error={"code": "local_worker_exception", "error_type": type(exc).__name__},
                    )
                except Exception:
                    pass
                self._event("error", "task_exception", "Local worker captured a task exception and blocked the task for safe recovery.", {"task_id": task["task_id"], "error_type": type(exc).__name__})
            time.sleep(self.POLL_SECONDS)


def main() -> int:
    parser = argparse.ArgumentParser(description="Lumira detached local autonomous-development worker")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--engine-root", required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    return LocalAutonomousDevelopmentWorker(args.workspace, args.run_id, args.engine_root).run()


if __name__ == "__main__":
    raise SystemExit(main())
