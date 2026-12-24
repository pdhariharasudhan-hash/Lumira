import inspect
from fastapi import APIRouter, HTTPException

from app.schemas.common import (
    GenericInput
)

from app.services.command_parser_service import (
    CommandParserService
)

from app.services.brain.brain_request import (
    BrainRequest
)

from app.services.brain.brain_service import (
    BrainService
)
from app.services.brain.brain_authority import is_valid_main_brain_response
from app.services.brain.brain_agent_orchestrator import BrainAgentOrchestrator


from app.services.capabilities.capability_router_service import (
    CapabilityRouterService
)

from app.services.language.intent_classifier_service import (
    IntentClassifierService
)
from app.services.lifecycle.project_lifecycle_service import (
    ProjectLifecycleService
)
from app.services.sessions.session_manager_service import SessionManagerService
from app.services.sessions.reference_resolution_service import ReferenceResolutionService
from app.services.memory.memory_service import MemoryService, MemoryValidationError
from app.services.brain.public_brain_view import public_brain_state, public_brain_trace
from app.services.system.core_runtime_bridge_service import CoreRuntimeBridgeService
from app.services.sessions.session_manager_service import redact_sensitive_text
from app.services.output.user_output_adapter import adapt as adapt_user_output
from app.services.conversation.conversation_context_service import ConversationContextService
from app.services.conversation.conversation_provider_router import (
    ConversationProviderRouter,
    ConversationProviderUnavailable,
)

router = APIRouter()


def _command_result_success(result) -> bool:
    """Reject explicit failure states while preserving legacy success defaults."""
    if not isinstance(result, dict):
        return False
    # Explicit failure and non-terminal states win over a contradictory success flag.
    non_success_states = {
        "failed", "failure", "rejected", "blocked", "cancelled", "canceled", "error",
        "pending", "running", "in_progress", "in-progress", "queued", "started", "working",
    }
    for key in ("status", "state"):
        value = result.get(key)
        if key in result and (not isinstance(value, str) or not value.strip()):
            return False
        if isinstance(value, str) and value.strip().lower() in non_success_states:
            return False
    if "success" in result:
        return result["success"] is True
    # Older capabilities that omit success retain their legacy default otherwise.
    return True


@router.post(
    "/command"
)
def command(
    request: GenericInput
):
    # Normalize once, then persist the exact user-facing response contract for chat restore.
    response = adapt_user_output(_command_impl(request), prompt=request.input)
    if isinstance(response, dict):
        session_id = response.get("session_id")
        message = response.get("message")
        if isinstance(session_id, str) and session_id and isinstance(message, str) and message.strip():
            sessions = SessionManagerService()
            session = sessions.get_session(session_id)
            recent = session.get("recent_messages", []) if isinstance(session, dict) else []
            latest = next(
                (
                    item for item in reversed(recent)
                    if isinstance(item, dict) and item.get("role") == "assistant"
                ),
                None,
            )
            metadata = dict(latest.get("metadata") or {}) if isinstance(latest, dict) else {}
            metadata["response"] = {
                "success": response.get("success") is not False,
                "message": message,
                "output": response.get("output"),
                "attachments": response.get("attachments", []),
                "clarification_required": response.get("clarification_required", False),
            }
            if isinstance(response.get("result"), dict):
                result = response["result"]
                metadata["response"]["capability"] = result.get("capability")
            if isinstance(latest, dict):
                sessions.update_message_metadata(
                    session_id,
                    latest.get("message_id"),
                    metadata,
                )
    return response


def _command_impl(
    request: GenericInput
):
    sessions = SessionManagerService()
    try:
        session = sessions.resolve_session(
            request.session_id,
            workspace_id=request.workspace_id,
            project_id=request.project_id,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="session not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    # Explicit personal-memory commands ("remember that ...", "what do you
    # remember", "forget ...") are deterministic local operations. They must
    # run before project-reference resolution, which would otherwise treat
    # words like "that"/"project" as unresolved project references.
    from app.services.personal.personal_memory_command_service import (
        PersonalMemoryCommandService,
    )
    memory_commands = PersonalMemoryCommandService()
    memory_result = memory_commands.try_handle(request.input, session["session_id"])
    if memory_result is not None:
        sessions.append_message(session["session_id"], "user", request.input)
        sessions.append_message(
            session["session_id"],
            "assistant",
            memory_result["message"],
            metadata={"capability": "personal_memory", "action": memory_result["action"]},
        )
        return {
            "success": memory_result.get("success") is True,
            "session_id": session["session_id"],
            "intent": "personal_memory",
            "result": memory_result,
            "message": memory_result["message"],
            "context": session,
        }

    reference = ReferenceResolutionService().resolve(request.input, session)
    if reference["status"] in {"unresolved", "ambiguous"}:
        sessions.append_message(session["session_id"], "user", request.input)
        message = (
            "Which project do you mean?"
            if reference["status"] == "ambiguous"
            else "I do not have an active project to resolve that reference."
        )
        sessions.append_message(
            session["session_id"],
            "assistant",
            message,
            metadata={"reference_resolution": reference["status"]},
        )
        return {
            "success": False,
            "session_id": session["session_id"],
            "clarification_required": True,
            "message": message,
            "reference_resolution": reference,
        }

    if reference["status"] == "resolved" and not session.get("active_project"):
        session = sessions.update_context(
            session["session_id"],
            active_project=reference["project_id"],
        )

    parsed = CommandParserService().parse(request.input)
    if parsed.get("success") and parsed.get("capability") == "clarify_project":
        message = (
            "I can build it, but I need the app's purpose first. "
            "What should the app help people do? For example: track homework, "
            "manage expenses, or organize projects."
        )
        sessions.append_message(session["session_id"], "user", request.input)
        sessions.append_message(
            session["session_id"],
            "assistant",
            message,
            metadata={"capability": "clarify_project", "clarification_required": True},
        )
        return {
            "success": True,
            "session_id": session["session_id"],
            "intent": "build",
            "parsed": parsed,
            "clarification_required": True,
            "message": message,
            "attachments": [],
            "context": session,
        }

    greeting_text = (
        request.input.strip().lower().replace(",", "").replace("!", "").replace(".", "")
    )
    if greeting_text in {"hello", "hello lumira", "hi", "hi lumira"}:
        intent = IntentClassifierService().classify(request.input)
        message = "Hello. I am Lumira and I am ready."
        sessions.append_message(
            session["session_id"],
            "assistant",
            message,
            metadata={"capability": "greeting", "success": True},
        )
        return {
            "success": True,
            "intent": intent,
            "parsed": parsed,
            "result": {"success": True, "capability": "greeting"},
            "message": message,
            "context": session,
            "session_id": session["session_id"],
        }

    agent_orchestrator = None
    if parsed.get("success") and parsed.get("capability") == "agent_task":
        payload = parsed.get("payload", {})
        agent_orchestrator = BrainAgentOrchestrator()
        preflight = agent_orchestrator.validate_request(
            payload.get("task"),
            agent_name=payload.get("agent_name"),
        )
        if preflight:
            return {
                "success": False,
                "intent": IntentClassifierService().classify(request.input),
                "parsed": parsed,
                "result": preflight,
                "context": session,
                "session_id": session["session_id"],
            }

    brain = BrainService()
    try:
        shared_core_context = CoreRuntimeBridgeService().context(
            session_id=session["session_id"],
            project_id=session.get("active_project"),
            goal_id=session.get("goal_id"),
        ).get("context", {})
    except Exception:
        shared_core_context = {}

    requires_execution_ready = (
        parsed.get("success") is True
        and parsed.get("capability") != "activate_mode"
    )
    brain_request = BrainRequest(
        message=request.input,
        project=session.get("active_project"),
        session_id=session["session_id"],
        workspace=request.workspace_id,
        metadata={
            "core_context": shared_core_context,
            "require_execution_ready": requires_execution_ready,
            "active_mode": (
                parsed["payload"]["mode"]
                if parsed.get("success") and parsed.get("capability") == "activate_mode"
                else session.get("active_mode")
            )
        },
    )

    conversation_context = ""
    if not parsed.get("success"):
        conversation_context = ConversationContextService().build(
            request.input,
            project_id=session.get("active_project"),
            goal_id=session.get("goal_id"),
        )

    brain_response = brain.execute(
        brain_request
    )

    # Only a literal boolean success may authorize capability execution.
    if is_valid_main_brain_response(
        brain_response,
        require_execution_ready=requires_execution_ready,
    ) is not True:
        return {
            "success": False,
            "brain": {
                "state": public_brain_state(getattr(brain_response, "state", None)),
                "trace": public_brain_trace(getattr(brain_response, "trace", [])),
                "error": (
                    redact_sensitive_text(brain_response.error)
                    if isinstance(getattr(brain_response, "error", None), str)
                    else None
                ),
            },
            "context": session,
            "session_id": session["session_id"],
        }

    session = sessions.get_session(session["session_id"])

    intent = IntentClassifierService().classify(request.input)
    if not parsed["success"]:
        # Personality switching via natural language ("switch to friday",
        # "use security mode") is handled locally without a model call.
        from app.services.personal.personality_service import PersonalityService, MODES
        personality_mode = PersonalityService.detect_command(request.input)
        if personality_mode is not None:
            PersonalityService().set(personality_mode)
            info = MODES[personality_mode]
            message = (
                f"Personality mode set to {info['label']} — {info['description']} "
                "You can also switch from Workspace Settings."
            )
            sessions.append_message(
                session["session_id"], "assistant", message,
                metadata={"capability": "personality", "success": True,
                          "personality": personality_mode},
            )
            return {
                "success": True,
                "intent": "conversation",
                "result": {"success": True, "capability": "personality",
                           "message": message, "personality": personality_mode},
                "message": message,
                "context": session,
                "session_id": session["session_id"],
                "brain": {
                    "state": public_brain_state(getattr(brain_response, "state", None)),
                    "trace": public_brain_trace(getattr(brain_response, "trace", [])),
                },
            }
        # Every ordinary conversation now passes through Lumira's Main Brain
        # before a model provider is called. The Brain already persisted the
        # user turn, restored memory and updated cognitive context; this layer
        # supplies the language-model response and persists only the assistant turn.
        session = sessions.get_session(session["session_id"])
        history = session.get("recent_messages", []) if isinstance(session, dict) else []
        if not isinstance(history, list):
            history = []
        # BrainService persists the incoming user turn before provider execution.
        # Remove that final copy because the provider appends the current message itself.
        if (
            history
            and isinstance(history[-1], dict)
            and history[-1].get("role") == "user"
            and history[-1].get("content") == request.input
        ):
            history = history[:-1]
        try:
            conversation_router = ConversationProviderRouter()
            chat_options = {"history": history}
            if conversation_context:
                try:
                    parameters = inspect.signature(conversation_router.chat).parameters.values()
                    supports_context = any(
                        parameter.name == "context"
                        or parameter.kind == inspect.Parameter.VAR_KEYWORD
                        for parameter in parameters
                    )
                except (TypeError, ValueError):
                    supports_context = False
                if supports_context:
                    chat_options["context"] = conversation_context
            message = conversation_router.chat(request.input, **chat_options)
            result = {"success": True, "capability": "conversation", "message": message}
            success = True
        except ConversationProviderUnavailable as exc:
            message = exc.user_message
            result = {
                "success": False,
                "status": "unavailable",
                "code": exc.code,
                "message": message,
            }
            success = False
        except Exception:
            message = "The configured chat provider failed. Check Lumira's provider status and try again."
            result = {
                "success": False,
                "status": "failed",
                "code": "chat_provider_error",
                "message": message,
            }
            success = False

        sessions.append_message(
            session["session_id"],
            "assistant",
            message,
            metadata={"capability": "conversation", "success": success},
        )
        return {
            "success": success,
            "intent": "conversation",
            "result": result,
            "message": message,
            "context": session,
            "session_id": session["session_id"],
            "brain": {
                "state": public_brain_state(brain_response.state),
                "trace": public_brain_trace(brain_response.trace),
            },
        }

    mode_state = brain_response.state.mode

    capability = parsed["capability"]
    if capability == "activate_mode":
        # Commit the mode change only after the brain has passed its success gate.
        session = sessions.update_context(
            session["session_id"],
            active_mode=parsed["payload"]["mode"],
        )

    if capability == "agent_task":
        orchestrator = agent_orchestrator or BrainAgentOrchestrator()
        result = orchestrator.execute_after_brain(
            parsed["payload"]["task"],
            brain_response,
            agent_name=parsed["payload"].get("agent_name"),
        )
    elif capability == "activate_mode":
        result = {
            "success": True,
            "capability": capability,
            "mode": mode_state.active_mode,
        }
    elif capability == "resume_project":
        project = session.get("active_project")
        version = session.get("active_version")
        if not project or not version:
            result = {"success": False, "error": "No active project is available in this session"}
        else:
            result = ProjectLifecycleService().get_project_version(project, version)
            result = {
                "success": result.get("success", False),
                "capability": capability,
                "project_name": project,
                "version": version,
                "project": result.get("data"),
            }
    elif request.input.strip().lower().startswith("remember "):
        memory = MemoryService()
        decision_text = request.input.strip()[len("remember "):].strip()
        try:
            decision = memory.record_decision(
                decision=decision_text,
                reason="Explicit user instruction.",
                session_id=session["session_id"],
                project_id=session["active_project"],
                goal_id=session.get("goal_id"),
                confidence=1.0,
            )
            sessions.link_record(session["session_id"], "decision", decision["decision_id"])
            result = {"success": True, "capability": "remember_decision", "decision": decision}
        except MemoryValidationError as exc:
            result = {"success": False, "error": "Durable memory is unavailable or incompatible"}
    elif capability == "continue_project":
        active_project = session.get("active_project")
        if not active_project:
            result = {
                "success": False,
                "status": "reject",
                "code": "active_project_missing",
                "error": "No active project version is available to continue.",
            }
        else:
            result = ProjectLifecycleService().continue_latest_project(
                active_project,
                parsed["payload"]["instruction"],
            )
            if result.get("success") is True:
                session = sessions.update_context(
                    session["session_id"],
                    active_version=result["new_version"],
                )
    else:
        result = CapabilityRouterService().execute(
            capability,
            {
                **parsed["payload"],
                "session_id": session["session_id"],
                "project_id": session.get("active_project"),
                "goal_id": session.get("goal_id"),
            },
            mode_state=mode_state,
        )

    if _command_result_success(result) and result.get("goal_id"):
        session = sessions.update_context(
            session["session_id"],
            goal_id=result["goal_id"],
            current_goal=(result.get("goal") or {}).get("title") or session.get("current_goal"),
        )
    if _command_result_success(result):
        workflow = result.get("workflow")
        artifact = result.get("artifact")
        if isinstance(workflow, dict) and workflow.get("workflow_id"):
            sessions.link_record(session["session_id"], "workflow", workflow["workflow_id"])
        if isinstance(artifact, dict) and artifact.get("artifact_id"):
            sessions.link_record(session["session_id"], "artifact", artifact["artifact_id"])

    if _command_result_success(result) and result.get("project_name"):
        session = sessions.update_context(
            session["session_id"],
            active_project=result["project_name"],
            active_version=result.get("metadata", {}).get("version", "v1"),
        )
        if session.get("goal_id"):
            MemoryService().update_goal(
                session["goal_id"],
                project_id=result["project_name"],
            )

    if capability in {"project_generation", "continue_project"}:
        memory = MemoryService()
        validation = result.get("validation", {}) if isinstance(result, dict) else {}
        verified_project = bool(
            isinstance(result, dict)
            and _command_result_success(result)
            and result.get("success") is True
            and (capability != "project_generation" or validation.get("valid") is True)
        )
        experience = memory.record_experience(
            "success" if verified_project else "failure",
            summary=f"{capability}: {request.input}",
            outcome="Generated project version validated and saved." if verified_project else "Project operation did not complete successfully.",
            project_id=session.get("active_project"),
            goal_id=session.get("goal_id"),
            lessons=["Validate generated source before saving a new project version."] if capability == "project_generation" and verified_project else [],
            source_run=brain_response.state.execution_context.execution_id,
            verified=verified_project,
        )
        sessions.link_record(session["session_id"], "experience", experience["experience_id"])
        learning = memory.consolidate_learning(experience) if verified_project else None
        if learning:
            sessions.link_record(session["session_id"], "memory", learning["learning_id"])
            from app.services.history.event_logger_service import EventLoggerService
            EventLoggerService().log(
                event="learning_created",
                source="command",
                data={"session_id": session["session_id"], "learning_id": learning["learning_id"]},
            )
    elif _command_result_success(result) and capability == "remember_decision":
        sessions.link_record(session["session_id"], "memory", result["decision"]["decision_id"])

    session = sessions.get_session(session["session_id"])
    sessions.snapshot_context(session["session_id"])
    sessions.append_message(
        session["session_id"],
        "assistant",
        (
            f"{capability} plan created."
            if _command_result_success(result) and result.get("status") == "planned"
            else f"{capability} {'completed' if _command_result_success(result) else 'did not complete'}."
        ),
        metadata={"capability": capability, "success": _command_result_success(result)},
    )

    context = {
        "current_goal": session.get("current_goal"),
        "goal_id": session.get("goal_id"),
        "active_project": session.get("active_project"),
        "active_version": session.get("active_version"),
        "current_stage": capability,
        "last_command": session.get("last_command"),
        "active_mode": session.get("active_mode"),
        "recent_artifact_ids": session.get("recent_artifact_ids", []),
        "recent_workflow_ids": session.get("recent_workflow_ids", []),
    }

    return {

        "success": _command_result_success(result),

        "session_id": session["session_id"],

        "intent":
        intent,

        "parsed":
        parsed,

        "brain": {
            "state": public_brain_state(brain_response.state),
            "trace": public_brain_trace(brain_response.trace),
        },

        "result":
        result,

        "context":
        context
    }
