import time
import multiprocessing
from queue import Empty

from app.agents.agent_registry import AgentRegistry
from app.agents.code_agent import CodeAgent
from app.agents.planner_agent import PlannerAgent
from app.agents.research_agent import ResearchAgent
from app.services.resources.local_execution_gate import LocalExecutionGate
from app.services.multi_model.multi_model_orchestrator import MultiModelIntelligenceOrchestrator


def _execute_agent_process(agent, task, output):
    try:
        output.put({"ok": True, "result": agent.execute(task)})
    except BaseException as exc:
        # Exception text may contain local paths, credentials, or prompt data.
        # Keep only the type for diagnostics; never return raw child exceptions.
        output.put({"ok": False, "error_type": type(exc).__name__})


def _terminate_agent_process(process, grace_seconds: float = 2.0) -> bool:
    """Stop an agent worker and confirm exit, escalating when terminate is insufficient."""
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
        # Still attempt the stronger kill operation below when available.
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


class AgentManager:
    """Deterministic, bounded dispatcher for the locally available agents."""

    MAX_TASK_LENGTH = 10000

    def __init__(self, timeout_seconds: float = 30.0):
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self.timeout_seconds = timeout_seconds
        self.registry = AgentRegistry()
        for agent in (CodeAgent(), PlannerAgent(), ResearchAgent()):
            self.register(agent)

    def register(self, agent):
        self.registry.register(agent)

    def run(self, agent_name: str, task: str):
        result = self._run(agent_name, task)
        # Record runtime metadata only, never the prompt, generated output or
        # credential values. Storage failure cannot promote a task to success.
        from app.agents.agent_outcome_review_service import AgentOutcomeReviewService
        if isinstance(agent_name, str) and agent_name in AgentOutcomeReviewService.AGENTS and isinstance(result, dict):
            try:
                result["outcome_review_id"] = AgentOutcomeReviewService().record(agent_name, result)
                result["outcome_review_storage"] = "stored"
            except (ValueError, OSError, TypeError):
                result["outcome_review_storage"] = "unavailable"
        return result

    def _run(self, agent_name: str, task: str):
        if not isinstance(task, str) or not task.strip():
            return {"success": False, "state": "rejected", "code": "invalid_task", "message": "Task must be a non-empty string."}
        if len(task) > self.MAX_TASK_LENGTH:
            return {"success": False, "state": "rejected", "code": "task_too_large", "message": f"Agent tasks are limited to {self.MAX_TASK_LENGTH} characters."}
        agent = self.registry.get(agent_name)
        if not agent:
            return {"success": False, "state": "rejected", "code": "agent_not_found", "message": "agent not found"}

        started = time.monotonic()
        admission = LocalExecutionGate.acquire("agent.dispatch")
        if admission.get("allowed") is not True:
            return {
                "success": False,
                "state": "deferred",
                "code": "agent_capacity_reached",
                "message": admission.get("message", "Local execution capacity is occupied."),
                "task": task.strip(),
                "retry_count": 0,
                "resource_pressure": admission.get("resource_pressure", "unknown"),
                "active_local_workers": admission.get("active"),
                "max_concurrent_local_workers": admission.get("capacity", 1),
            }
        admission_token = admission["token"]
        process = None
        output = None
        try:
            context = multiprocessing.get_context("spawn")
            output = context.Queue(maxsize=1)
            process = context.Process(
                target=_execute_agent_process,
                args=(agent, task.strip(), output),
                daemon=True,
            )
            process.start()
            try:
                # Drain the result while the child runs. Joining first can
                # deadlock when a valid generated-code result fills the pipe.
                outcome = output.get(timeout=self.timeout_seconds)
            except Empty:
                if process.is_alive():
                    cleanup_confirmed = _terminate_agent_process(process)
                    return {
                        "success": False,
                        "state": "timed_out",
                        "code": "agent_timeout",
                        "agent": agent_name,
                        "task": task.strip(),
                        "timeout_seconds": self.timeout_seconds,
                        "retry_count": 0,
                        "process_cleanup": "confirmed" if cleanup_confirmed else "unconfirmed",
                        "duration_ms": round((time.monotonic() - started) * 1000, 2),
                    }
                return {
                    "success": False,
                    "state": "failed",
                    "code": "agent_process_failed",
                    "agent": agent_name,
                    "task": task.strip(),
                    "exit_code": process.exitcode,
                    "retry_count": 0,
                    "duration_ms": round((time.monotonic() - started) * 1000, 2),
                }
            process.join(timeout=2)
            if process.is_alive():
                cleanup_confirmed = _terminate_agent_process(process)
                if not cleanup_confirmed:
                    return {
                        "success": False,
                        "state": "failed",
                        "code": "agent_process_cleanup_failed",
                        "agent": agent_name,
                        "task": task.strip(),
                        "process_cleanup": "unconfirmed",
                        "retry_count": 0,
                        "duration_ms": round((time.monotonic() - started) * 1000, 2),
                    }
            if not outcome["ok"]:
                return {
                    "success": False,
                    "state": "failed",
                    "agent": agent_name,
                    "task": task.strip(),
                    "error": {
                        "type": outcome["error_type"],
                        "message": "Agent execution failed; internal details were withheld.",
                    },
                    "retry_count": 0,
                    "duration_ms": round((time.monotonic() - started) * 1000, 2),
                }
            result = outcome["result"]
        except Exception as exc:
            return {
                "success": False,
                "state": "failed",
                "agent": agent_name,
                "task": task.strip(),
                "error": {
                    "type": type(exc).__name__,
                    "message": "Agent execution failed; internal details were withheld.",
                },
                "retry_count": 0,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
            }
        finally:
            cleanup_confirmed = process is None or _terminate_agent_process(process)
            if output is not None:
                try:
                    output.close()
                except Exception:
                    pass
            if cleanup_confirmed:
                LocalExecutionGate.release(admission_token)
            else:
                # Do not admit more work when this child may still be alive.
                LocalExecutionGate.quarantine(admission_token)
        if not isinstance(result, dict):
            return {
                "success": False,
                "state": "failed",
                "code": "invalid_agent_result",
                "message": "Agent returned a non-object result; it was not accepted as successful.",
                "agent": agent_name,
                "task": task.strip(),
                "retry_count": 0,
                "timeout_seconds": self.timeout_seconds,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
            }

        # Keep the legacy default for structured results that omit success,
        # but reject truthy non-boolean values such as 1 or "false".
        succeeded = result.get("success", True) is True
        state = result.get("status", result.get("state", "completed" if succeeded else "failed"))
        success_states = {"completed", "planned", "accept", "accepted", "success"}
        # Child processes must not report success for pending, rejected or
        # malformed state values, even when the success flag is literal True.
        for key in ("status", "state", "final_status"):
            if key in result:
                reported = result[key]
                if not isinstance(reported, str) or reported.strip().casefold() not in success_states:
                    succeeded = False
        if not isinstance(state, str) or not state.strip():
            state = "failed"
        elif not succeeded and state.strip().casefold() in success_states:
            state = "failed"
        return {
            "success": succeeded,
            "state": state,
            "agent": agent_name,
            "capabilities": list(agent.capabilities),
            "task": task.strip(),
            "result": result,
            "retry_count": 0,
            "timeout_seconds": self.timeout_seconds,
            "duration_ms": round((time.monotonic() - started) * 1000, 2),
        }

    def select_agent(self, task: str) -> dict:
        """Recommend one registered agent without starting a process.

        Selection is deterministic and intentionally side-effect free so the
        primary command route can expose agent guidance without duplicating
        capability execution.
        """
        if not isinstance(task, str) or not task.strip():
            return {
                "success": False,
                "selected_agent": None,
                "reason": "invalid_task",
                "available_agents": self.list_agents(),
            }
        selection = MultiModelIntelligenceOrchestrator.select_tool(task)
        available_agents = self.list_agents()
        if selection.get("success") is True:
            agent_name = selection.get("agent")
            if agent_name in available_agents:
                return {
                    "success": True,
                    "selected_agent": agent_name,
                    "selected_tool": selection.get("selected_tool"),
                    "reason": selection.get("reason", "deterministic_task_capability_match"),
                    "available_agents": available_agents,
                }
            return {
                "success": False,
                "selected_agent": None,
                "reason": "selected_agent_unavailable",
                "available_agents": available_agents,
            }
        return {
            "success": False,
            "selected_agent": None,
            "reason": "no_matching_agent",
            "available_agents": available_agents,
        }

    def dispatch(self, task: str):
        if not isinstance(task, str):
            return self.run("", task)
        normalized = " ".join(task.casefold().split())
        if not normalized:
            return self.run("research_agent", task)

        # Specific intent families must be checked before broad verbs such as
        # "create" or "build", otherwise "create a research comparison" would
        # be incorrectly sent to the code agent.
        recommendation = self.select_agent(task)
        selected = recommendation.get("selected_agent")
        if selected:
            result = self.run(selected, task)
            if not isinstance(result, dict):
                return {
                    "success": False,
                    "state": "failed",
                    "code": "invalid_agent_result",
                    "message": "Selected agent returned an invalid result.",
                    "agent": selected,
                }
            return {
                **result,
                "selection": {
                    "tool": recommendation.get("selected_tool"),
                    "agent": selected,
                    "reason": recommendation.get("reason"),
                },
            }
        return {
            "success": False,
            "state": "rejected",
            "code": "no_matching_agent",
            "message": "No registered agent capability matches this task.",
            "available_agents": recommendation.get("available_agents", self.list_agents()),
        }

    def list_agents(self):
        return self.registry.list_agents()
