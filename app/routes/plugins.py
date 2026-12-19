from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.services.plugins.plugin_registry_service import PluginRegistryError, PluginRegistryService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/plugins", tags=["Plugins"])


class PluginApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approval_state: str = Field(pattern=r"^(approved|pending|revoked)$")


class PluginExecutionPolicyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = Field(strict=True)


class PluginPermissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    permission: str = Field(min_length=1, max_length=200)
    granted: bool


class PluginManifestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int = Field(strict=True)
    plugin_id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=500)
    version: str = Field(min_length=1, max_length=500)
    api_version: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=1, max_length=500)
    capabilities: list[str] = Field(max_length=100)
    permissions: list[str] = Field(max_length=100)
    dependencies: list[str] = Field(max_length=100)
    source_code: str | None = Field(default=None, max_length=65_536)


class PluginExecutionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_data: dict
    timeout_seconds: int = Field(default=5, ge=1, le=10, strict=True)
    session_id: str | None = Field(default=None, max_length=128)


def _actor(request: Request) -> str:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, dict):
        return "unknown"
    actor = principal.get("owner_id") or principal.get("subject")
    return actor if isinstance(actor, str) and actor else "unknown"


@router.get("")
def list_plugins():
    return PluginRegistryService().list_plugins()


@router.post("")
def register_plugin(payload: PluginManifestRequest, request: Request):
    try:
        data = payload.model_dump(exclude={"source_code"})
        return PluginRegistryService().register(
            data,
            actor=_actor(request),
            source_code=payload.source_code,
        )
    except PluginRegistryError as exc:
        status = 409 if str(exc) in {"plugin_already_registered", "plugin_audit_unavailable"} else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Plugin registry unavailable") from exc


@router.post("/{plugin_id}/execution-policy")
def set_plugin_execution_policy(
    plugin_id: str,
    payload: PluginExecutionPolicyRequest,
    request: Request,
):
    try:
        return PluginRegistryService().set_execution_enabled(
            plugin_id,
            payload.enabled,
            actor=_actor(request),
        )
    except PluginRegistryError as exc:
        code = str(exc)
        status = 404 if code == "plugin_not_found" else 409 if code in {
            "plugin_not_approved",
            "plugin_source_missing",
            "plugin_permissions_incomplete",
            "plugin_execution_requirements_unmet",
        } else 400
        if code == "plugin_sandbox_unavailable":
            status = 503
        raise HTTPException(status_code=status, detail=code) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Plugin registry unavailable") from exc


@router.post("/{plugin_id}/execute")
def execute_plugin(plugin_id: str, payload: PluginExecutionRequest, request: Request):
    authority = run_through_main_brain(
        f"Execute approved plugin {plugin_id}",
        session_id=payload.session_id,
        metadata={"operation": "plugin.execute", "plugin_id": plugin_id},
    )
    if authority["authorized"] is not True:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "brain_validation_failed",
                "success": False,
                "current_stage": "validate",
                "last_completed_stage": None,
                "final_status": "rejected",
                "retry_count": 0,
                "brain": authority["brain"],
            },
        )
    try:
        result = PluginRegistryService().execute(
            plugin_id,
            payload.input_data,
            timeout_seconds=payload.timeout_seconds,
            actor=_actor(request),
        )
        if result.get("success") is not True:
            raise HTTPException(status_code=503, detail=result.get("code", "plugin_execution_failed"))
        return result
    except PluginRegistryError as exc:
        code = str(exc)
        status = 404 if code == "plugin_not_found" else 409 if code in {
            "plugin_not_approved",
            "plugin_execution_disabled",
            "plugin_source_missing",
            "plugin_permissions_incomplete",
        } else 503 if code in {
            "plugin_audit_unavailable",
            "plugin_sandbox_execution_failed",
        } else 400
        raise HTTPException(status_code=status, detail=code) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Plugin execution unavailable") from exc


@router.post("/{plugin_id}/approval")
def set_plugin_approval(plugin_id: str, payload: PluginApprovalRequest, request: Request):
    try:
        return PluginRegistryService().set_approval(plugin_id, payload.approval_state, actor=_actor(request))
    except PluginRegistryError as exc:
        status = 404 if str(exc) == "plugin_not_found" else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Plugin registry unavailable") from exc


@router.post("/{plugin_id}/permissions")
def set_plugin_permission(plugin_id: str, payload: PluginPermissionRequest, request: Request):
    try:
        return PluginRegistryService().set_permission(
            plugin_id,
            payload.permission,
            payload.granted,
            actor=_actor(request),
        )
    except PluginRegistryError as exc:
        status = 404 if str(exc) == "plugin_not_found" else 409 if str(exc) == "plugin_not_approved" else 400
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Plugin registry unavailable") from exc
