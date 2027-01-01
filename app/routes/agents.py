from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from app.agents.agent_manager import AgentManager
from app.services.brain.brain_agent_orchestrator import BrainAgentOrchestrator
from app.agents.agent_collaboration_service import AgentCollaborationService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter()


class AgentTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: str = Field(min_length=1, max_length=10000)
    agent_name: str | None = Field(default=None, pattern="^(planner_agent|research_agent|code_agent)$")
    autonomous: StrictBool = False


class CollaborationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tasks: list[dict[str, str]] = Field(min_length=1, max_length=3)

    @field_validator("tasks")
    @classmethod
    def validate_tasks(cls, tasks):
        seen = set()
        for task in tasks:
            agent = task.get("agent")
            prompt = task.get("task")
            if (
                set(task) != {"agent", "task"}
                or agent not in {"planner_agent", "research_agent", "code_agent"}
                or not isinstance(prompt, str)
                or not prompt.strip()
                or len(prompt) > AgentManager.MAX_TASK_LENGTH
            ):
                raise ValueError("each task requires a supported agent and a bounded non-empty task")
            key = (agent, prompt.strip())
            if key in seen:
                raise ValueError("duplicate agent tasks are not allowed")
            seen.add(key)
        return tasks


class AgentMessageBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[dict[str, str]] = Field(min_length=1, max_length=8)


class AgentOutcomeBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    results: list[dict] = Field(min_length=1, max_length=8)


@router.get("/agents")
def list_agents():
    manager = AgentManager()
    return {
        "success": True,
        "agents": [
            {"name": agent.name, "description": agent.description, "capabilities": agent.capabilities}
            for agent in (manager.registry.get(name) for name in manager.list_agents())
        ],
    }


@router.get("/agents/core-context")
def agents_core_context():
    from app.services.system.core_runtime_bridge_service import CoreRuntimeBridgeService
    return CoreRuntimeBridgeService().overview()


@router.get("/agents/summary")
def agent_summary():
    manager = AgentManager()
    agents = []
    for name in manager.list_agents():
        agent = manager.registry.get(name)
        agents.append({
            "name": name,
            "capability_count": len(getattr(agent, "capabilities", []) or []),
            "description": getattr(agent, "description", ""),
        })
    return {"success": True, "count": len(agents), "agents": agents}


@router.post("/agents/communicate")
def communicate_agents(request: AgentMessageBatch):
    return AgentCollaborationService().communicate(request.messages)


@router.post("/agents/evaluate")
def evaluate_agents(request: AgentOutcomeBatch):
    return AgentCollaborationService.evaluate(request.results)


@router.post("/agents/optimize")
def optimize_agents(request: AgentOutcomeBatch):
    return AgentCollaborationService.optimize(request.results)


@router.post("/agents/collaborate")
def collaborate_agents(request: CollaborationRequest):
    # Validate the exact text of every task rather than a combined prompt that
    # can obscure a rejected task or exceed the Brain's request limit. Finish
    # authorization of the full batch before dispatching any subordinate agent.
    for index, task in enumerate(request.tasks):
        authority = run_through_main_brain(
            task["task"].strip(),
            metadata={"operation": "agent.collaborate", "agent": task["agent"], "task_index": index},
        )
        if not isinstance(authority, dict) or authority.get("authorized") is not True:
            raise HTTPException(
                status_code=409,
                detail={
                    "success": False,
                    "code": "brain_validation_failed",
                    "final_status": "rejected",
                    "task_index": index,
                    "brain": authority.get("brain", {}) if isinstance(authority, dict) else {},
                },
            )
    return AgentCollaborationService().collaborate(request.tasks)


@router.post("/agents/dispatch")
def dispatch_agent(request: AgentTask):
    kwargs = {"agent_name": request.agent_name}
    if request.autonomous:
        kwargs["autonomous"] = True
    return BrainAgentOrchestrator().execute(request.task, **kwargs)


@router.post("/agents/{agent_name}/run")
def run_agent(agent_name: str, request: AgentTask):
    kwargs = {"agent_name": agent_name}
    if request.autonomous:
        kwargs["autonomous"] = True
    return BrainAgentOrchestrator().execute(request.task, **kwargs)


@router.get("/agents/outcome-review")
def actual_outcome_review():
    from app.agents.agent_outcome_review_service import AgentOutcomeReviewService
    try:
        return AgentOutcomeReviewService().review()
    except (ValueError, OSError):
        raise HTTPException(503, "Local outcome evidence unavailable")


@router.post("/agents/mailbox")
def deliver_agent_messages(request: AgentMessageBatch):
    from app.agents.agent_mailbox_service import AgentMailboxService
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    try:
        return AgentMailboxService().deliver(request.messages)
    except PersistenceIntegrityError:
        raise HTTPException(503, "Mailbox storage unavailable")
    except ValueError:
        raise HTTPException(409, "Mailbox capacity or input rejected")
    except OSError:
        raise HTTPException(503, "Mailbox storage unavailable")


@router.get("/agents/mailbox/{recipient}")
def get_agent_mailbox(recipient: str, limit: int = 50, offset: int = 0):
    from app.agents.agent_mailbox_service import AgentMailboxService
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    try:
        return AgentMailboxService().inbox(recipient, limit, offset)
    except (PersistenceIntegrityError, OSError):
        raise HTTPException(503, "Mailbox storage unavailable")
    except ValueError:
        raise HTTPException(422, "Invalid mailbox query")


@router.post("/agents/mailbox/{recipient}/{message_id}/acknowledge")
def acknowledge_agent_message(recipient: str, message_id: str):
    from app.agents.agent_mailbox_service import AgentMailboxService
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    try:
        return AgentMailboxService().acknowledge(recipient, message_id)
    except (PersistenceIntegrityError, OSError):
        raise HTTPException(503, "Mailbox storage unavailable")
    except KeyError:
        raise HTTPException(404, "Message not found")
    except ValueError:
        raise HTTPException(422, "Invalid acknowledgment")
