import json
import multiprocessing
from multiprocessing.queues import Empty
from threading import Lock
import time

from app.agents.planner_agent import PlannerAgent
from app.agents.workflow_step_router import WorkflowStepRouter
from app.services.persistence.atomic_json_store import PersistenceIntegrityError
from app.services.resources.local_execution_gate import LocalExecutionGate
from app.services.sessions.session_manager_service import SessionManagerService, redact_sensitive_value
from app.services.workflow_recovery.run_recovery_service import (
    RunRecoveryService,
    SIDE_EFFECT_STAGES,
)


def _terminate_workflow_process(process, grace_seconds: float = 2.0) -> bool:
    """Stop a workflow worker and confirm exit, escalating when terminate is insufficient."""
    if process is None:
        return True
    try:
        if not process.is_alive():
            return True
    except Exception:
        return False

    try:
        process.terminate()
    except Exception:
        pass

    try:
        process.join(timeout=grace_seconds)
    except Exception:
        pass

    try:
        if process.is_alive():
            kill = getattr(process, "kill", None)
            if callable(kill):
                kill()
                process.join(timeout=grace_seconds)
    except Exception:
        pass

    try:
        return not process.is_alive()
    except Exception:
        return False


def _workflow_stage_worker(step, goal, context, output):
    try:
        result = WorkflowStepRouter().execute_step(step, goal, context)
        output.put({"ok": True, "result": result})
    except BaseException as exc:
        # Child exceptions can contain secrets, private prompts or local paths.
        # Only the exception type crosses the process boundary.
        output.put({"ok": False, "error_type": type(exc).__name__})


class WorkflowEngine:
    """Bounded allowlisted workflow execution with durable stage checkpoints."""

    MAX_STEPS = 12
    MAX_GOAL_LENGTH = 10_000
    # Only stages implemented by WorkflowStepRouter are accepted. Audio capture
    # requires an interactive upload/microphone input and is not a workflow stage.
    ALLOWED_STEPS = {
        "validate", "builder", "execute", "code", "save_project", "search",
        "generate_image", "save_artifact",
    }
    DEFAULT_STAGE_TIMEOUT_SECONDS = 30.0
    # The global local-worker gate applies the live host resource profile.
    MAX_CONCURRENT_CAPABILITIES = LocalExecutionGate.MAX_SUPPORTED_CONCURRENCY
    _active_processes = {}
    _cancelled_runs = set()
    _process_lock = Lock()

    def __init__(self, planner=None, router=None, recovery=None, timeout_seconds: float = DEFAULT_STAGE_TIMEOUT_SECONDS, worker_target=None):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.planner = planner or PlannerAgent()
        self.isolated = router is None
        self.router = router or WorkflowStepRouter()
        self.recovery = recovery or RunRecoveryService()
        self.timeout_seconds = timeout_seconds
        self.worker_target = worker_target or _workflow_stage_worker

    @classmethod
    def optimize_plan(cls, steps):
        """Return a bounded, deterministic plan with prerequisite stages first."""
        if not isinstance(steps, list) or not 1 <= len(steps) <= cls.MAX_STEPS:
            return {"success": False, "code": "invalid_plan"}
        if any(not isinstance(step, str) or step not in cls.ALLOWED_STEPS for step in steps):
            return {"success": False, "code": "capability_unavailable"}
        if len(set(steps)) != len(steps):
            return {"success": False, "code": "duplicate_stage"}
        prerequisites = {
            "builder": ("validate",),
            "execute": ("builder",),
            "code": ("builder", "execute"),
            "save_project": ("code",),
            # Artifact summaries must follow every other selected stage, not
            # merely image generation. No extra stages are inserted.
            "save_artifact": tuple(step for step in steps if step != "save_artifact"),
        }
        ordered = []
        remaining = list(steps)
        while remaining:
            ready = next(
                (step for step in remaining if all(dep in ordered or dep not in steps for dep in prerequisites.get(step, ()))),
                None,
            )
            if ready is None:
                return {"success": False, "code": "unresolvable_dependencies"}
            ordered.append(ready)
            remaining.remove(ready)
        missing = {
            step: [dep for dep in prerequisites.get(step, ()) if dep not in steps]
            for step in ordered
            if step != "save_artifact" and any(dep not in steps for dep in prerequisites.get(step, ()))
        }
        return {
            "success": True, "steps": ordered, "max_steps": cls.MAX_STEPS,
            "reordered": ordered != steps,
            "missing_prerequisites": missing,
            "dependency_ready": not missing,
        }

    @classmethod
    def cancel(cls, run_id: str) -> bool:
        """Request cancellation; the owning executor performs and verifies cleanup."""
        with cls._process_lock:
            process = cls._active_processes.get(run_id)
            if process is None or not process.is_alive():
                return False
            cls._cancelled_runs.add(run_id)
            return True

    def execute(self, goal: str, session_id: str | None = None, project_id: str | None = None, goal_id: str | None = None):
        if not isinstance(goal, str) or not goal.strip() or len(goal) > self.MAX_GOAL_LENGTH:
            return {"success": False, "state": "rejected", "code": "invalid_goal", "message": "Goal must contain 1 to 10000 characters."}
        core_context = {}
        try:
            from app.services.system.core_runtime_bridge_service import CoreRuntimeBridgeService
            core_context = CoreRuntimeBridgeService().execution_context(
                "workflow_execute", session_id, project_id, goal_id
            )
        except Exception:
            core_context = {"success": False, "error": "core_context_unavailable"}
        try:
            plan = self.planner.execute(goal)
        except Exception as exc:
            return {
                "success": False,
                "state": "failed",
                "code": "planning_failed",
                "message": "Workflow planning failed before any run was persisted.",
                "error_type": type(exc).__name__,
            }
        if not isinstance(plan, dict) or plan.get("success") is not True:
            return {"success": False, "state": "failed", "code": "planning_failed", "message": "Workflow planner did not return a successful plan.", "plan": redact_sensitive_value(plan)}
        steps = plan.get("steps")
        if not isinstance(steps, list) or not 1 <= len(steps) <= self.MAX_STEPS:
            return {"success": False, "state": "rejected", "code": "invalid_plan", "message": f"Workflow plans must contain 1 to {self.MAX_STEPS} steps.", "plan": redact_sensitive_value(plan)}
        unsupported = [step for step in steps if not isinstance(step, str) or step not in self.ALLOWED_STEPS]
        if unsupported:
            return {"success": False, "state": "rejected", "code": "capability_unavailable", "unsupported_steps": [step if isinstance(step, str) else type(step).__name__ for step in unsupported], "plan": redact_sensitive_value(plan)}
        if len(set(steps)) != len(steps):
            return {
                "success": False,
                "state": "rejected",
                "code": "invalid_plan",
                "message": "Workflow plans cannot contain duplicate stages.",
                "plan": redact_sensitive_value(plan),
            }
        optimization = self.optimize_plan(steps)
        if optimization.get("success") is not True:
            return {"success": False, "state": "rejected", "code": "plan_optimization_failed"}
        # Reorder only the already-selected stages; never insert new side effects.
        # The real stage router also checks its required upstream results.
        plan = {**plan, "steps": optimization["steps"], "optimization": optimization}
        run = self.recovery.create_run(goal, plan, session_id)
        return self._continue(run, plan, {"core_context": core_context}, [])

    def resume(self, run_id: str):
        try:
            run = self.recovery.get_run(run_id)
        except PersistenceIntegrityError as exc:
            code = (
                "persisted_plan_invalid"
                if "persisted plan" in str(exc).lower()
                else "persisted_state_invalid"
            )
            return {
                "success": False,
                "state": "blocked",
                "code": code,
                "run_id": run_id,
                "message": (
                    "Persisted workflow state failed integrity validation. "
                    "No stages were resumed; manual repair is required."
                ),
            }
        if run is None:
            return {"success": False, "state": "rejected", "code": "run_not_found", "run_id": run_id}
        if run.get("status") == "completed":
            return {"success": False, "state": "rejected", "code": "run_already_completed", "run_id": run_id}
        if run.get("status") == "blocked":
            return {"success": False, "state": "blocked", "code": "manual_reconciliation_required", "run_id": run_id, "recovery": run}
        if not run.get("resume_allowed", True):
            self.recovery.update(run_id, "block", error="side_effect_outcome_unknown_reconcile_before_resume")
            return {"success": False, "state": "blocked", "code": "manual_reconciliation_required", "run_id": run_id}
        session_id = run.get("session_id")
        if session_id:
            session = SessionManagerService().get_session(session_id)
            if session is None:
                return {"success": False, "state": "rejected", "code": "session_not_found", "run_id": run_id}
            if session.get("status") == "closed":
                return {"success": False, "state": "rejected", "code": "session_closed", "run_id": run_id}
        plan = run.get("plan")
        steps = plan.get("steps") if isinstance(plan, dict) else None
        if (
            not isinstance(steps, list)
            or not 1 <= len(steps) <= self.MAX_STEPS
            or steps != run.get("steps")
            or any(not isinstance(step, str) or step not in self.ALLOWED_STEPS for step in steps)
        ):
            self.recovery.update(run_id, "block", error="persisted_plan_invalid")
            return {"success": False, "state": "blocked", "code": "persisted_plan_invalid", "run_id": run_id}
        current_record = next(
            (item for item in run.get("stage_records", []) if item.get("stage") == run.get("current_stage")),
            None,
        )
        if current_record and current_record.get("stage") in SIDE_EFFECT_STAGES and current_record.get("status") in {"running", "failed"}:
            self.recovery.update(run_id, "block", error="side_effect_outcome_unknown_reconcile_before_resume")
            return {"success": False, "state": "blocked", "code": "manual_reconciliation_required", "run_id": run_id}

        completed = {item["stage"]: item.get("result") for item in run.get("stage_records", []) if item.get("status") == "completed"}
        context = {stage: value for stage, value in completed.items()}
        results = [completed[step] for step in steps if step in completed]
        try:
            self.recovery.update(run_id, "resume")
        except ValueError:
            return {"success": False, "state": "blocked", "code": "resume_limit_reached", "run_id": run_id}
        return self._continue(run, plan, context, results)

    def inspect(self, run_id: str):
        return self.recovery.get_run(run_id)

    def _continue(self, run: dict, plan: dict, context: dict, results: list):
        goal = run["goal"]
        run_id = run["run_id"]
        completed = {item["stage"] for item in run.get("stage_records", []) if item.get("status") == "completed"}
        try:
            for step in plan["steps"]:
                if step in completed:
                    continue
                self.recovery.update(run_id, "start_stage", stage=step)
                try:
                    result = self._execute_stage(run_id, step, goal, context)
                except Exception as exc:
                    safe_error = redact_sensitive_value({"type": type(exc).__name__, "message": str(exc)})
                    self.recovery.update(run_id, "fail_stage", stage=step, error=str(safe_error))
                    return {
                        "success": False, "state": "failed", "code": "capability_execution_failed",
                        "goal": goal, "run_id": run_id, "failed_step": step,
                        "failure": safe_error, "plan": plan, "results": results,
                        "current_stage": step, "last_completed_stage": self.recovery.get_run(run_id).get("last_completed_stage"),
                    }
                if not isinstance(result, dict):
                    result = {
                        "success": False,
                        "code": "invalid_capability_result",
                        "message": "Workflow stage returned an invalid result object; it was not marked complete.",
                    }

                safe_result = redact_sensitive_value(result)
                stage_rejected = step in {"builder", "execute", "code"} and result.get("status") != "accept"
                non_success_states = {
                    "failed", "failure", "rejected", "blocked", "cancelled", "canceled", "error",
                    "pending", "running", "in_progress", "in-progress", "queued", "started", "working",
                    "stopped",
                }
                malformed_state = any(
                    key in result and (
                        not isinstance(result[key], str)
                        or not result[key].strip()
                    )
                    for key in ("status", "state")
                )
                explicit_non_success = any(
                    isinstance(result.get(key), str)
                    and result[key].strip().lower() in non_success_states
                    for key in ("status", "state")
                )
                failed = (
                    result.get("success") is False
                    or stage_rejected
                    or malformed_state
                    or explicit_non_success
                )
                if failed:
                    self.recovery.update(run_id, "fail_stage", stage=step, error=str(safe_result.get("error") or safe_result.get("message") or safe_result.get("code") or "stage_failed"))
                    return {
                        "success": False, "state": "failed", "goal": goal, "run_id": run_id,
                        "failed_step": step, "failure": safe_result, "plan": redact_sensitive_value(plan), "results": results,
                        "context": redact_sensitive_value(context), "current_stage": step,
                        "last_completed_stage": self.recovery.get_run(run_id).get("last_completed_stage"),
                        "final_status": "failed", "retry_count": self.recovery.get_run(run_id).get("retry_count", 0),
                    }
                # Downstream stages receive the same redacted value that is persisted.
                # Never carry unredacted capability output across a workflow boundary.
                context[step] = safe_result
                results.append(safe_result)
                self.recovery.update(run_id, "complete_stage", stage=step, result=safe_result)
            last_completed = plan["steps"][-1]
            run = self.recovery.update(run_id, "complete_run", last_completed_stage=last_completed)
        except Exception as exc:
            current = self.recovery.get_run(run_id)
            return {
                "success": False,
                "state": "failed",
                "code": "recovery_persistence_failed",
                "run_id": run_id,
                "current_stage": current.get("current_stage") if current else None,
                "last_completed_stage": current.get("last_completed_stage") if current else None,
                "message": "Workflow checkpoint persistence failed safely; inspect recovery state before resuming.",
            }
        return {
            "success": True,
            "goal": goal,
            "plan": redact_sensitive_value(plan),
            "results": results,
            "context": redact_sensitive_value(context),
            "run_id": run_id,
            "state": "completed",
            "current_stage": None,
            "last_completed_stage": run.get("last_completed_stage"),
            "final_status": "completed",
            "retry_count": run.get("retry_count", 0),
        }

    def _execute_stage(self, run_id: str, step: str, goal: str, context: dict):
        if not self.isolated:
            return self.router.execute_step(step, goal, context)
        try:
            if len(json.dumps(context, ensure_ascii=False, default=str)) > RunRecoveryService.MAX_RESULT_CHARS:
                return {"success": False, "code": "capability_input_too_large", "message": "Workflow context exceeds the execution limit."}
        except (TypeError, ValueError, RecursionError):
            return {"success": False, "code": "invalid_capability_input", "message": "Workflow context is not serializable."}
        admission = LocalExecutionGate.acquire("workflow.stage")
        if admission.get("allowed") is not True:
            return {
                "success": False,
                "code": "capability_capacity_reached",
                "message": admission.get("message", "Local execution capacity is occupied."),
                "resource_pressure": admission.get("resource_pressure", "unknown"),
                "active_local_workers": admission.get("active"),
                "max_concurrent_local_workers": admission.get("capacity", 1),
            }
        admission_token = admission["token"]
        process = None
        output = None
        started = time.monotonic()
        try:
            multiprocessing_context = multiprocessing.get_context("spawn")
            output = multiprocessing_context.Queue(maxsize=1)
            process = multiprocessing_context.Process(
                target=self.worker_target,
                args=(step, goal, context, output),
                daemon=True,
            )
            process.start()
            with self._process_lock:
                self._active_processes[run_id] = process
            outcome = None
            while time.monotonic() - started < self.timeout_seconds:
                with self._process_lock:
                    cancelled = run_id in self._cancelled_runs
                if cancelled:
                    cleanup_confirmed = _terminate_workflow_process(process)
                    return {
                        "success": False,
                        "code": "capability_cancelled" if cleanup_confirmed else "capability_process_cleanup_failed",
                        "message": "Capability execution was cancelled." if cleanup_confirmed else "Capability cancellation was requested, but worker exit could not be confirmed.",
                        "process_cleanup": "confirmed" if cleanup_confirmed else "unconfirmed",
                    }
                try:
                    outcome = output.get(timeout=0.1)
                    break
                except Empty:
                    if not process.is_alive():
                        break
            with self._process_lock:
                cancelled_after_result = run_id in self._cancelled_runs
                if not cancelled_after_result and outcome is not None:
                    # Close the cancellation window atomically: a later cancel
                    # request must not target a result already being accepted.
                    self._active_processes.pop(run_id, None)
            if cancelled_after_result:
                cleanup_confirmed = _terminate_workflow_process(process)
                return {
                    "success": False,
                    "code": "capability_cancelled" if cleanup_confirmed else "capability_process_cleanup_failed",
                    "message": "Capability was cancelled before its result could be accepted.",
                    "process_cleanup": "confirmed" if cleanup_confirmed else "unconfirmed",
                }
            if outcome is None:
                timed_out = time.monotonic() - started >= self.timeout_seconds and run_id not in self._cancelled_runs
                cause = (
                    "capability_timeout" if timed_out
                    else "capability_cancelled" if run_id in self._cancelled_runs
                    else "capability_process_failed"
                )
                cleanup_confirmed = _terminate_workflow_process(process)
                return {
                    "success": False,
                    "code": cause if cleanup_confirmed else "capability_process_cleanup_failed",
                    "cause": None if cleanup_confirmed else cause,
                    "message": (
                        "Capability execution timed out and the worker was stopped."
                        if timed_out and cleanup_confirmed
                        else "Capability execution did not return a result."
                        if cleanup_confirmed
                        else "Capability worker exit could not be confirmed; the stage was not accepted."
                    ),
                    "timeout_seconds": self.timeout_seconds if timed_out else None,
                    "process_cleanup": "confirmed" if cleanup_confirmed else "unconfirmed",
                }
            cleanup_confirmed = _terminate_workflow_process(process)
            if not cleanup_confirmed:
                return {
                    "success": False,
                    "code": "capability_process_cleanup_failed",
                    "message": "Capability returned a result, but worker exit could not be confirmed; the result was rejected.",
                    "process_cleanup": "unconfirmed",
                }
            if not isinstance(outcome, dict) or outcome.get("ok") is not True:
                error_type = outcome.get("error_type") if isinstance(outcome, dict) else None
                if not isinstance(error_type, str) or not error_type.isidentifier():
                    error_type = "WorkerError"
                return {
                    "success": False,
                    "code": "capability_execution_failed",
                    "error": {
                        "type": error_type,
                        "message": "Capability execution failed; internal exception details were withheld.",
                    },
                    "process_cleanup": "confirmed",
                }
            result = outcome.get("result")
            if len(json.dumps(result, ensure_ascii=False, default=str)) > RunRecoveryService.MAX_RESULT_CHARS:
                return {"success": False, "code": "capability_result_too_large", "message": "Capability result exceeds the persistence limit.", "process_cleanup": "confirmed"}
            return result
        except Exception as exc:
            cleanup_confirmed = _terminate_workflow_process(process)
            return {
                "success": False,
                "code": "capability_process_failed" if cleanup_confirmed else "capability_process_cleanup_failed",
                "error": {
                    "type": type(exc).__name__,
                    "message": "Capability process failed; internal exception details were withheld.",
                },
                "process_cleanup": "confirmed" if cleanup_confirmed else "unconfirmed",
            }
        finally:
            try:
                cleanup_confirmed = process is None or _terminate_workflow_process(process)
            finally:
                with self._process_lock:
                    self._active_processes.pop(run_id, None)
                    self._cancelled_runs.discard(run_id)
                if output is not None:
                    try:
                        output.close()
                    except Exception:
                        pass
                if cleanup_confirmed:
                    LocalExecutionGate.release(admission_token)
                else:
                    # Hold capacity closed while an unconfirmed child may survive.
                    LocalExecutionGate.quarantine(admission_token)
