from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.services.devices.device_gateway_service import DeviceGatewayService
from app.services.devices.device_registry_service import DeviceRegistryService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter()


class DeviceRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=1, max_length=128)
    device_type: str = Field(min_length=1, max_length=32)
    capabilities: list[str] = Field(default_factory=list, max_length=30)
    permissions: list[str] = Field(default_factory=list, max_length=20)
    connection: str = Field(default="unverified", max_length=20)
    status: str = Field(default="registered", max_length=20)


class DeviceStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(min_length=1, max_length=20)


class DeviceMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: str | None = Field(default=None, max_length=128)
    device_id: str = Field(min_length=1, max_length=128)
    device_type: str = Field(min_length=1, max_length=32)
    message_type: str = Field(min_length=1, max_length=32)
    timestamp: str | None = Field(default=None, max_length=80)
    payload: dict[str, Any] = Field(default_factory=dict)


class DeviceCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_type: str = Field(min_length=1, max_length=32)
    action: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
    session_id: str | None = Field(default=None, max_length=128)


@router.post("/devices/register")
def register_device(request: DeviceRegisterRequest):
    try:
        return {"success": True, "device": DeviceRegistryService().register_device(
            request.device_id, request.device_type, request.capabilities,
            request.permissions, request.connection, request.status
        )}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/devices/core-context")
def devices_core_context():
    from app.services.system.core_runtime_bridge_service import CoreRuntimeBridgeService
    return CoreRuntimeBridgeService().overview()


@router.get("/devices")
def list_devices(
    status: str | None = Query(default=None, max_length=20),
    device_type: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=100, ge=0, le=200),
):
    try:
        return {"devices": DeviceRegistryService().list_devices(status, device_type, limit)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/devices/{device_id}/status")
def update_device_status(device_id: str, request: DeviceStatusUpdate):
    try:
        return {"success": True, "device": DeviceRegistryService().update_status(device_id, request.status)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="device not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/devices/messages", status_code=202)
def receive_device_message(request: DeviceMessageRequest):
    try:
        payload = request.model_dump()
        result = DeviceGatewayService().receive(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        if result.get("duplicate") is True:
            registry_status = "duplicate_ignored"
        else:
            registry_updated = DeviceRegistryService().record_message_seen(request.device_id, request.device_type)
            registry_status = "updated" if registry_updated else "unregistered_or_type_mismatch"
    except Exception:
        # Message persistence already succeeded; expose secondary registry failure
        # without claiming that device presence was updated.
        registry_status = "update_failed"
    return {"success": True, "status": "received", "registry_status": registry_status, **result}


@router.get("/devices/messages")
def list_device_messages(limit: int = Query(default=50, ge=0, le=200)):
    return {"messages": DeviceGatewayService().list_messages(limit)}


@router.get("/devices/summary")
def device_summary():
    try:
        devices = DeviceRegistryService().list_devices(limit=200)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Device registry is unavailable") from exc
    by_status = {}
    by_type = {}
    for device in devices:
        by_status[device.get("status", "unknown")] = by_status.get(device.get("status", "unknown"), 0) + 1
        by_type[device.get("device_type", "unknown")] = by_type.get(device.get("device_type", "unknown"), 0) + 1
    return {"success": True, "total": len(devices), "by_status": by_status, "by_type": by_type}


@router.post("/devices/{device_id}/commands")
def send_device_command(device_id: str, request: DeviceCommandRequest):
    authority = run_through_main_brain(
        f"Send {request.action} command to device {device_id}",
        session_id=request.session_id,
        metadata={"operation": "device.command", "device_id": device_id},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "current_stage": "validate",
            "last_completed_stage": None,
            "final_status": "rejected",
            "retry_count": 0,
            "brain": authority["brain"],
        })
    try:
        registry = DeviceRegistryService()
        registered = next(
            (item for item in registry.list_devices(limit=200) if item.get("device_id") == device_id),
            None,
        )
        fresh_heartbeat = registry.is_recently_seen(device_id)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Device registry is unavailable; command was not sent") from exc
    # Transport availability is checked before registry policy so callers get a
    # deterministic capability response even for a device not yet registered.
    from app.services.providers.provider_registry import ProviderRegistry
    if ProviderRegistry.get("device_transport") is None:
        raise HTTPException(status_code=501, detail={"success": False, "code": "provider_unavailable"})
    if registered is None:
        raise HTTPException(status_code=404, detail="Device is not registered; command was not sent")
    if registered.get("device_type") != request.device_type:
        raise HTTPException(status_code=422, detail="Device type does not match its registered type")
    if "commands.receive" not in registered.get("permissions", []):
        raise HTTPException(status_code=403, detail="Device has not granted the commands.receive permission")
    declared_capabilities = set(registered.get("capabilities", []))
    if request.action not in declared_capabilities:
        raise HTTPException(status_code=403, detail="Device has not declared this command capability")
    sensitive_permissions = {
        "camera.capture", "microphone.capture", "robot.motion",
        "smart_home.control", "vehicle.read", "files.read", "files.write",
    }
    if request.action in sensitive_permissions and request.action not in registered.get("permissions", []):
        raise HTTPException(status_code=403, detail="Device has not granted the permission required by this capability")
    if registered.get("status") != "online" or not fresh_heartbeat:
        raise HTTPException(status_code=409, detail="Device has no fresh heartbeat/message within 120 seconds; command was not sent")
    from app.services.devices.device_safety_service import DeviceSafetyService, DeviceCommandAudit
    result = DeviceGatewayService(
        safety=DeviceSafetyService(), audit=DeviceCommandAudit(),
    ).send_command(device_id, request.device_type, request.action, request.payload)
    if not result["success"] and result.get("code") == "emergency_stop_active":
        raise HTTPException(status_code=503, detail=result)
    if not result["success"] and result.get("code") == "provider_unavailable":
        raise HTTPException(status_code=501, detail=result)
    if not result["success"] and result.get("code") in {"external_provider_consent_required", "local_provider_blocked"}:
        raise HTTPException(status_code=403, detail=result)
    if not result["success"] and result.get("code") in {"provider_policy_unavailable", "provider_policy_invalid"}:
        raise HTTPException(status_code=503, detail=result)
    if not result["success"] and result.get("code") in {"simulated_device_missing", "invalid_message_type", "actuator_not_simulated"}:
        raise HTTPException(status_code=422, detail=result)
    if not result["success"] and result.get("code") in {"provider_error", "command_unconfirmed", "invalid_provider_response"}:
        raise HTTPException(status_code=502, detail=result)
    if not result["success"] and result.get("code", "").startswith("invalid_"):
        raise HTTPException(status_code=422, detail=result)
    return result


@router.get("/devices/ecosystem/overview")
def device_ecosystem_overview():
    from app.services.devices.device_ecosystem_service import DeviceEcosystemService
    try:
        return DeviceEcosystemService().overview()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Device ecosystem inventory is unavailable") from exc


@router.get("/devices/ecosystem/plan/{device_id}")
def device_ecosystem_plan(device_id: str, capability: str = Query(min_length=1, max_length=80)):
    from app.services.devices.device_ecosystem_service import DeviceEcosystemService
    try:
        result = DeviceEcosystemService().plan(device_id, capability)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result.get("code") == "device_not_registered":
        raise HTTPException(status_code=404, detail=result)
    return result


def _simulated_transport():
    """Return the registered transport only when it is the simulator."""
    from app.services.providers.provider_registry import ProviderRegistry
    transport = ProviderRegistry.get("device_transport")
    return transport if getattr(transport, "SIMULATED", False) is True else None


@router.get("/devices/discover")
def discover_devices(device_type: str | None = Query(default=None, max_length=32)):
    """Enumerate devices Lumira already knows about.

    This is registry/profile enumeration, not a radio scan: physical
    discovery still requires a configured transport adapter. Simulated
    devices are clearly flagged when the simulator is enabled.
    """
    try:
        registry = DeviceRegistryService()
        devices = registry.list_devices(device_type=device_type, limit=200)
        from app.services.devices.device_profile_service import DeviceProfileService
        profiles = {p.get("profile_id"): p for p in DeviceProfileService().list()}
        transport = _simulated_transport()
        simulated_ids = set()
        if transport is not None:
            simulated_ids = {d["device_id"] for d in transport.list_devices()
                             if device_type is None or d.get("device_type") == device_type}
        items = []
        for device in devices:
            items.append({**device,
                          "simulated_transport": device.get("device_id") in simulated_ids,
                          "profile": profiles.get(device.get("device_id"))})
        registered_ids = {d.get("device_id") for d in devices}
        if transport is not None:
            for sim_device in transport.list_devices():
                if sim_device["device_id"] in registered_ids:
                    continue
                if device_type is not None and sim_device.get("device_type") != device_type:
                    continue
                items.append({**sim_device, "registered": False, "simulated": True})
        return {"success": True, "devices": items,
                "simulated_transport": transport is not None,
                "scope": "Known registered devices, profiles and simulator state only; no radio/network scan is performed."}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Device discovery is unavailable") from exc


class EstopRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: bool = False
    reason: str = Field(default="", max_length=200)


@router.get("/devices/estop")
def device_estop_status():
    from app.services.devices.device_safety_service import DeviceSafetyService
    return {"success": True, **DeviceSafetyService().status()}


@router.post("/devices/estop")
def device_estop_engage(request: EstopRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Confirmation required to engage the device emergency stop")
    from app.services.devices.device_safety_service import DeviceSafetyService
    return {"success": True, **DeviceSafetyService().engage(request.reason)}


@router.post("/devices/estop/release")
def device_estop_release(request: EstopRequest):
    if request.confirmed is not True:
        raise HTTPException(status_code=409, detail="Confirmation required to release the device emergency stop")
    from app.services.devices.device_safety_service import DeviceSafetyService
    return {"success": True, **DeviceSafetyService().release()}


@router.get("/devices/commands/audit")
def device_command_audit(limit: int = Query(default=50, ge=0, le=200)):
    from app.services.devices.device_safety_service import DeviceCommandAudit
    try:
        return {"success": True, "entries": DeviceCommandAudit().list(limit)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class SimDeviceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=1, max_length=128)
    device_type: str = Field(min_length=1, max_length=32)


@router.get("/devices/simulation")
def simulation_status():
    transport = _simulated_transport()
    if transport is None:
        return {"success": True, "enabled": False,
                "note": "Set LUMIRA_DEVICE_SIMULATION_ENABLED=1 and restart to enable the device simulator."}
    return {"success": True, "enabled": True, "simulated": True,
            "devices": transport.list_devices(), "events": transport.events(50)}


@router.post("/devices/simulation/devices", status_code=201)
def simulation_create_device(request: SimDeviceRequest):
    transport = _simulated_transport()
    if transport is None:
        raise HTTPException(status_code=409, detail="Device simulation is not enabled")
    try:
        device = transport.create_device(request.device_id, request.device_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"success": True, "simulated": True, "device": device}


class SimMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_id: str = Field(min_length=1, max_length=128)
    device_type: str = Field(min_length=1, max_length=32)
    message_type: str = Field(min_length=1, max_length=32)
    payload: dict[str, Any] = Field(default_factory=dict)


@router.post("/devices/simulation/messages", status_code=202)
def simulation_inject_message(request: SimMessageRequest):
    transport = _simulated_transport()
    if transport is None:
        raise HTTPException(status_code=409, detail="Device simulation is not enabled")
    result = transport.inject_message(request.device_id, request.device_type,
                                      request.message_type, request.payload)
    if result.get("success") is not True:
        raise HTTPException(status_code=422, detail=result)
    return {"success": True, "simulated": True, **result}
