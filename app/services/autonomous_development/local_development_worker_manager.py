from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.services.autonomous_development.development_backlog_service import DevelopmentBacklogService
from app.services.autonomous_development.feature_matrix_queue import FeatureMatrixQueueSeeder
from app.services.autonomous_development.local_development_state import LocalDevelopmentStateStore
from app.services.autonomous_development.local_git_checkpoint_service import LocalGitCheckpointService


class LocalDevelopmentWorkerManager:
    """Own a detached worker and one isolated Git worktree per development run."""

    ACTIVE_STATES = {"starting", "running", "pause_requested", "paused", "resuming", "stop_requested", "crashed"}
    MIN_DURATION_SECONDS = 60
    MAX_DURATION_SECONDS = 3 * 60 * 60

    def __init__(self, workspace: str | Path) -> None:
        self.workspace = Path(workspace).resolve()
        self.memory = self.workspace / "memory"
        self.memory.mkdir(parents=True, exist_ok=True)
        self.state = LocalDevelopmentStateStore(self.memory / "local_development_worker.sqlite3")
        self.backlog = DevelopmentBacklogService(self.memory / "development_backlog.json")
        self.git = LocalGitCheckpointService(self.workspace)

    @staticmethod
    def _pid_alive(pid: Any) -> bool:
        if type(pid) is not int or pid <= 0:
            return False
        if os.name == "nt":
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.restype = ctypes.c_void_p
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return False
                return exit_code.value == STILL_ACTIVE
            finally:
                kernel32.CloseHandle(handle)
        try:
            os.kill(pid, 0)
            return True
        except PermissionError:
            return True
        except OSError:
            return False

    def _spawn(self, run_id: str) -> dict[str, Any]:
        snapshot = self.state.snapshot()
        if snapshot.get("run_id") != run_id:
            raise RuntimeError("local_worker_run_changed")
        worktree = snapshot.get("worktree_path")
        if not isinstance(worktree, str) or not Path(worktree).is_dir():
            raise RuntimeError("local_worker_worktree_missing")
        self.git.verify_worktree(worktree, str(snapshot.get("branch_name") or ""))
        log_path = self.memory / "local_development_worker.log"
        command = [
            sys.executable,
            "-m",
            "app.services.autonomous_development.local_development_worker",
            "--workspace",
            worktree,
            "--engine-root",
            str(self.workspace),
            "--run-id",
            run_id,
        ]
        environment = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in {
                "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "USERPROFILE",
                "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "LUMIRA_DEV_MODEL",
                "LUMIRA_HOST_RAM_GIB", "PYTHONPATH",
            }
        }
        # The worker uses local Ollama by default. Remote coding endpoints and
        # keys are not inherited; remote inference requires a separate future
        # explicit-consent integration.
        environment.pop("LUMIRA_DEV_API_URL", None)
        environment.pop("LUMIRA_DEV_API_KEY", None)
        existing_pythonpath = environment.get("PYTHONPATH", "")
        environment["PYTHONPATH"] = str(self.workspace) + (
            os.pathsep + existing_pythonpath if existing_pythonpath else ""
        )
        flags = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        )
        with log_path.open("ab", buffering=0) as log:
            process = subprocess.Popen(
                command,
                cwd=str(self.workspace),
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                close_fds=True,
                creationflags=flags if os.name == "nt" else 0,
            )
        updated = self.state.update(
            status="running",
            pid=process.pid,
            heartbeat_at=datetime.now(UTC).isoformat(),
        )
        self.state.append_event(
            "info",
            "worker_detached",
            "A detached local process was created against its dedicated Git worktree; the owner working tree is not the worker workspace.",
            {
                "pid": process.pid,
                "branch_name": snapshot.get("branch_name"),
                "worktree_path": worktree,
            },
        )
        return updated

    def _reconcile_crash(self) -> dict[str, Any]:
        snapshot = self.state.snapshot()
        state = snapshot.get("status")
        pid = snapshot.get("pid")
        if state in {"starting", "running", "pause_requested", "resuming", "stop_requested"} and isinstance(pid, int) and not self._pid_alive(pid):
            task_id = snapshot.get("current_task_id")
            program_id = snapshot.get("program_id")
            if task_id and program_id:
                try:
                    self.backlog.update_task(
                        program_id,
                        task_id,
                        status="blocked",
                        last_error={
                            "code": "local_worker_crashed",
                            "message": "Worker process ended before the task completed; inspect the isolated worktree and recovery record before retrying.",
                        },
                    )
                except (KeyError, ValueError):
                    pass
            self.state.update(
                status="crashed",
                current_task_id=None,
                last_error="worker_process_not_running",
            )
            self.state.append_event(
                "error",
                "worker_crash_detected",
                "The worker process is no longer alive. The isolated task was blocked for safe recovery.",
                {"previous_pid": pid, "task_id": task_id},
            )
            snapshot = self.state.snapshot()
        return snapshot

    def status(self, *, event_limit: int = 30) -> dict[str, Any]:
        snapshot = self._reconcile_crash()
        try:
            sandbox = self._sandbox_summary()
        except Exception as exc:
            sandbox = {"available": False, "reason": f"sandbox_status_error:{type(exc).__name__}"}
        return {
            "success": True,
            "worker": snapshot,
            "process_alive": self._pid_alive(snapshot.get("pid")),
            "sandbox": sandbox,
            "events": self.state.recent_events(event_limit),
        }

    @staticmethod
    def _sandbox_summary() -> dict[str, Any]:
        from app.services.workspace.windows_sandbox_provider import WindowsSandboxProvider

        status = WindowsSandboxProvider().status()
        return {
            "available": getattr(status, "available", False) is True,
            "provider": getattr(status, "provider", None),
            "reason": getattr(status, "reason", None),
        }

    def start(self, *, mode: str, duration_seconds: int) -> dict[str, Any]:
        if type(duration_seconds) is not int or not self.MIN_DURATION_SECONDS <= duration_seconds <= self.MAX_DURATION_SECONDS:
            raise ValueError("duration_seconds must be between 60 and 10800")
        if mode not in {"full_development", "remaining_features", "fix_bugs", "test_application", "prepare_release"}:
            raise ValueError("unsupported local development mode")
        snapshot = self._reconcile_crash()
        if snapshot.get("status") in self.ACTIVE_STATES and self._pid_alive(snapshot.get("pid")):
            raise RuntimeError("local_worker_already_active")

        seeded = FeatureMatrixQueueSeeder(self.workspace, self.backlog).seed()
        run_id = str(uuid4())
        self.state.begin_run(
            run_id=run_id,
            mode=mode,
            program_id=seeded["program_id"],
            duration_seconds=duration_seconds,
        )
        try:
            git_run = self.git.create_run_worktree(run_id)
            self.state.update(
                branch_name=git_run["branch_name"],
                worktree_path=git_run["worktree_path"],
                base_commit=git_run["base_commit"],
                last_checkpoint=git_run["base_commit"],
            )
        except Exception as exc:
            self.state.update(status="failed", last_error=f"git_worktree_start_failed:{type(exc).__name__}")
            self.state.append_event(
                "error",
                "git_worktree_start_failed",
                "A dedicated local Git worktree could not be created; the worker was not started.",
                {"error_type": type(exc).__name__},
            )
            raise
        self.state.append_event(
            "info",
            "feature_matrix_queue_ready",
            "The durable feature queue was prepared; source work will occur only in the isolated local branch.",
            {**seeded, **git_run},
        )
        try:
            worker = self._spawn(run_id)
        except Exception as exc:
            self.state.update(status="failed", last_error=f"worker_spawn_failed:{type(exc).__name__}")
            self.state.append_event(
                "error",
                "worker_spawn_failed",
                "Detached local worker process could not be started. The isolated branch is preserved for inspection.",
                {"error_type": type(exc).__name__, **git_run},
            )
            raise
        return {
            "success": True,
            "worker": worker,
            "queue": seeded,
            "git": git_run,
            "independent_process": True,
            "deadline_seconds": duration_seconds,
        }

    def pause(self) -> dict[str, Any]:
        snapshot = self._reconcile_crash()
        if snapshot.get("status") not in {"running", "starting", "resuming"}:
            raise RuntimeError("local_worker_not_running")
        updated = self.state.update(status="pause_requested")
        self.state.append_event("info", "pause_requested", "Pause requested; the worker will stop at the next safe task boundary.")
        return updated

    def resume(self) -> dict[str, Any]:
        snapshot = self._reconcile_crash()
        if snapshot.get("status") == "paused" and self._pid_alive(snapshot.get("pid")):
            updated = self.state.update(status="running", stop_reason=None)
            self.state.append_event("info", "worker_resumed", "The existing local process resumed its isolated worktree queue.")
            return updated
        if snapshot.get("status") not in {"paused", "crashed", "failed", "starting"}:
            raise RuntimeError("local_worker_cannot_resume")
        deadline = snapshot.get("deadline_epoch")
        if not isinstance(deadline, (int, float)) or deadline <= datetime.now(UTC).timestamp():
            self.state.update(status="deadline_reached", stop_reason="configured_deadline_reached")
            raise RuntimeError("local_worker_deadline_expired")
        run_id = snapshot.get("run_id")
        if not isinstance(run_id, str) or not run_id:
            raise RuntimeError("local_worker_run_missing")
        if snapshot.get("status") == "crashed":
            crash_event = next(
                (
                    event for event in reversed(self.state.recent_events(20))
                    if event.get("event") == "worker_crash_detected"
                    and event.get("run_id") == run_id
                ),
                None,
            )
            task_id = (crash_event or {}).get("details", {}).get("task_id")
            program_id = snapshot.get("program_id")
            if isinstance(task_id, str) and isinstance(program_id, str):
                task = self.backlog.get_program(program_id)
                matched = next(
                    (item for item in (task or {}).get("tasks", []) if item.get("task_id") == task_id),
                    None,
                )
                if matched and matched.get("status") == "blocked":
                    self.backlog.update_task(
                        program_id,
                        task_id,
                        status="planned",
                        last_error={"code": "owner_requested_crash_resume", "message": "Owner explicitly requested resume after a worker crash; retry remains bounded by the task attempt limit."},
                    )
                    self.state.append_event(
                        "warning",
                        "crashed_task_requeued",
                        "The interrupted task was returned to the ready queue after an explicit owner resume request.",
                        {"task_id": task_id},
                    )
        self.state.update(status="resuming", last_error=None)
        updated = self._spawn(run_id)
        self.state.append_event(
            "info",
            "worker_restarted",
            "A new local worker process resumed the same isolated branch and original deadline.",
            {"pid": updated.get("pid"), "branch_name": updated.get("branch_name")},
        )
        return updated

    def stop(self) -> dict[str, Any]:
        snapshot = self._reconcile_crash()
        if snapshot.get("status") == "crashed":
            updated = self.state.update(status="stopped", stop_reason="owner_stopped_crashed_worker")
            self.state.append_event("warning", "worker_stopped", "A crashed worker run was marked stopped; no orphan process was found.")
            return updated
        if snapshot.get("status") not in self.ACTIVE_STATES:
            raise RuntimeError("local_worker_not_active")
        updated = self.state.update(status="stop_requested")
        self.state.append_event(
            "warning",
            "stop_requested",
            "Emergency stop requested; in-flight Sandbox cleanup reaches its bounded task boundary first.",
        )
        return updated

    def rollback_last_checkpoint(self) -> dict[str, Any]:
        snapshot = self._reconcile_crash()
        if snapshot.get("status") not in {"paused", "crashed", "stopped", "failed", "completed", "deadline_reached"}:
            raise RuntimeError("local_worker_must_be_paused_or_stopped_before_rollback")
        worktree = snapshot.get("worktree_path")
        branch = snapshot.get("branch_name")
        base = snapshot.get("base_commit")
        if not all(isinstance(value, str) and value for value in (worktree, branch, base)):
            raise RuntimeError("local_worker_git_checkpoint_missing")
        result = self.git.rollback_last_checkpoint(worktree, branch, base)
        task_id = snapshot.get("last_task_id")
        program_id = snapshot.get("program_id")
        if result.get("rolled_back") and task_id and program_id:
            self.backlog.update_task(
                program_id,
                task_id,
                status="planned",
                last_error={"code": "checkpoint_rolled_back", "message": "Latest isolated worker checkpoint was rolled back. Re-review before retry."},
            )
        self.state.update(
            last_checkpoint=result.get("head_commit"),
            last_task_id=None if result.get("rolled_back") else task_id,
        )
        self.state.append_event(
            "warning" if result.get("rolled_back") else "info",
            "checkpoint_rolled_back" if result.get("rolled_back") else "rollback_not_needed",
            result.get("message", "Rollback operation completed."),
            result,
        )
        return result
