"""Simulated device transport for development and acceptance testing.

Registered only when LUMIRA_DEVICE_SIMULATION_ENABLED is set and no real
local-HTTP transport is configured. Virtual devices live in
memory/simulated_devices.json; every simulated command is recorded and a
command_result plus heartbeat message is injected so the normal registry
freshness checks exercise the same code path as physical hardware.

Simulation never claims physical hardware was contacted.
"""
from __future__ import annotations

import json
import re
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.services.devices.device_registry_service import DeviceRegistryService
from app.services.persistence.atomic_json_store import AtomicJsonStore

SIM_STORE_SCHEMA_VERSION = 1
MAX_SIMULATED_DEVICES = 50
MAX_EVENT_LOG = 200
# Simulated devices heartbeat well inside the 120s registry freshness window
# so demos do not go stale while the application is running.
HEARTBEAT_INTERVAL_S = 30.0
# Actions a simulated device may acknowledge. Anything else is rejected so
# tests cannot accidentally imply actuator control that does not exist.
SIM_ACTIONS = {
    "telemetry.read", "status.read", "ping", "self_test",
    "led.toggle", "buzzer.beep", "sensor.read",
}
_ACTUATOR_ACTIONS = {"motor.forward", "motor.reverse", "motor.stop", "relay.on", "relay.off"}


class SimulatedDeviceTransport:
    """In-process device simulator; provider_scope stays local and honest."""

    provider_scope = "local"
    SIMULATED = True

    def __init__(self, registry: DeviceRegistryService | None = None,
                 gateway=None, store_path: str | Path = "memory/simulated_devices.json",
                 heartbeat_interval_s: float = HEARTBEAT_INTERVAL_S):
        self.registry = registry or DeviceRegistryService()
        self._gateway = gateway  # lazy to avoid import cycles
        self.store = AtomicJsonStore(Path(store_path))
        if not Path(store_path).exists():
            self.store.write({"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []})
        self._heartbeat_lock = threading.Lock()
        self._heartbeat_stop = threading.Event()
        self._heartbeat_thread = None
        self.heartbeat_interval_s = heartbeat_interval_s
        self._ensure_heartbeat_loop()

    def _ensure_heartbeat_loop(self):
        with self._heartbeat_lock:
            if self._heartbeat_thread is not None and self._heartbeat_thread.is_alive():
                return
            self._heartbeat_stop.clear()
            self._heartbeat_thread = threading.Thread(
                target=self._heartbeat_loop, name="lumira-sim-heartbeat", daemon=True,
            )
            self._heartbeat_thread.start()

    def _heartbeat_loop(self):
        """Keep simulated devices fresh while the app runs. Heartbeats go
        through the normal gateway path but are not written to the event log
        so periodic beats do not flood the audit view."""
        while not self._heartbeat_stop.wait(self.heartbeat_interval_s):
            try:
                for record in self.list_devices():
                    device_id = record.get("device_id")
                    device_type = record.get("device_type")
                    if not device_id or not device_type:
                        continue
                    try:
                        self._gateway_service().receive({
                            "device_id": device_id, "device_type": device_type,
                            "message_type": "heartbeat",
                            "payload": {"simulated": True, "auto": True},
                        })
                        self.registry.record_message_seen(device_id, device_type)
                    except Exception:
                        continue
            except Exception:
                continue

    # ---------------- virtual device management ----------------

    @staticmethod
    def _validate_store(document):
        if not isinstance(document, dict) or document.get("schema_version") != SIM_STORE_SCHEMA_VERSION:
            from app.services.persistence.atomic_json_store import PersistenceIntegrityError
            raise PersistenceIntegrityError("Simulated device store schema is invalid")
        if not isinstance(document.get("devices"), dict) or len(document["devices"]) > MAX_SIMULATED_DEVICES:
            from app.services.persistence.atomic_json_store import PersistenceIntegrityError
            raise PersistenceIntegrityError("Simulated device store is invalid")
        if not isinstance(document.get("events"), list) or len(document["events"]) > MAX_EVENT_LOG:
            from app.services.persistence.atomic_json_store import PersistenceIntegrityError
            raise PersistenceIntegrityError("Simulated device event log is invalid")
        return document

    def _gateway_service(self):
        if self._gateway is None:
            from app.services.devices.device_gateway_service import DeviceGatewayService
            self._gateway = DeviceGatewayService(transport=self)
        return self._gateway

    def create_device(self, device_id: str, device_type: str) -> dict:
        """Create a virtual device. It still needs registry registration,
        permissions and a heartbeat before commands are accepted — the same
        gates as physical hardware."""
        if not isinstance(device_id, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", device_id):
            raise ValueError("device_id is invalid")
        if device_type not in DeviceRegistryService.DEVICE_TYPES:
            raise ValueError("device_type is unsupported")
        record = {"device_id": device_id, "device_type": device_type,
                  "state": {"uptime_s": 0, "led": False, "rssi": -55},
                  "created_at": datetime.now(UTC).isoformat()}

        def mutate(document):
            self._validate_store(document)
            document["devices"][device_id] = record
            return dict(record)

        return self.store.update(mutate, {"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []})

    def remove_device(self, device_id: str) -> bool:
        def mutate(document):
            self._validate_store(document)
            existed = document["devices"].pop(device_id, None) is not None
            return existed
        return self.store.update(mutate, {"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []})

    def list_devices(self) -> list[dict]:
        document = self._validate_store(self.store.read({"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []}))
        return [{**record, "simulated": True} for record in document["devices"].values()]

    def _log_event(self, kind: str, device_id: str, detail: dict):
        def mutate(document):
            self._validate_store(document)
            document["events"].append({
                "event_id": str(uuid4()), "kind": kind, "device_id": device_id,
                "detail": detail, "at": datetime.now(UTC).isoformat(),
            })
            document["events"] = document["events"][-MAX_EVENT_LOG:]
            return True
        self.store.update(mutate, {"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []})

    def events(self, limit: int = 50) -> list[dict]:
        document = self._validate_store(self.store.read({"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []}))
        return list(reversed(document["events"]))[:limit]

    # ---------------- transport protocol ----------------

    def is_device_configured(self, device_id: str, device_type: str) -> bool:
        document = self._validate_store(self.store.read({"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []}))
        record = document["devices"].get(device_id)
        return isinstance(record, dict) and record.get("device_type") == device_type

    def send_command(self, device_id: str, device_type: str, action: str, payload: dict) -> dict:
        if not self.is_device_configured(device_id, device_type):
            return {"success": False, "code": "simulated_device_missing"}
        # Actuator-class actions are never acknowledged by the simulator.
        if action in _ACTUATOR_ACTIONS:
            self._log_event("command_rejected", device_id, {"action": action, "reason": "actuator_not_simulated"})
            return {"success": False, "code": "actuator_not_simulated"}
        command_id = "sim-" + uuid4().hex[:16]
        state_update = {}
        if action == "led.toggle":
            current = self._device_state(device_id).get("led", False)
            state_update["led"] = not current if payload.get("state") is None else bool(payload["state"])
        elif action == "self_test":
            state_update["self_test"] = "passed"
        result = {"success": True, "command_id": command_id, "simulated": True,
                  "action": action, "state": state_update or None}
        self._apply_state(device_id, state_update)
        self._log_event("command", device_id, {"action": action, "command_id": command_id})
        # Simulated devices report a result and heartbeat so registry
        # freshness checks behave exactly like a real device would.
        try:
            gateway = self._gateway_service()
            gateway.receive({
                "device_id": device_id, "device_type": device_type,
                "message_type": "command_result",
                "message_id": command_id + "-result",
                "payload": {"action": action, "command_id": command_id,
                            "acknowledged": True, "simulated": True},
            })
            gateway.receive({
                "device_id": device_id, "device_type": device_type,
                "message_type": "heartbeat",
                "payload": {"simulated": True},
            })
            self.registry.record_message_seen(device_id, device_type)
        except Exception:
            pass  # logging must never mask the transport result
        return result

    def inject_message(self, device_id: str, device_type: str, message_type: str, payload: dict) -> dict:
        """Inject a simulated inbound device message (telemetry/heartbeat)."""
        if not self.is_device_configured(device_id, device_type):
            return {"success": False, "code": "simulated_device_missing"}
        if message_type not in {"telemetry", "heartbeat", "command_result"}:
            return {"success": False, "code": "invalid_message_type"}
        try:
            result = self._gateway_service().receive({
                "device_id": device_id, "device_type": device_type,
                "message_type": message_type, "payload": payload or {},
            })
            if message_type == "heartbeat":
                self.registry.record_message_seen(device_id, device_type)
        except ValueError as exc:
            return {"success": False, "code": "invalid_message", "detail": str(exc)}
        self._log_event("inbound_" + message_type, device_id, {"keys": sorted((payload or {}).keys())})
        return {"success": True, "duplicate": result.get("duplicate", False)}

    def _device_state(self, device_id: str) -> dict:
        document = self._validate_store(self.store.read({"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []}))
        record = document["devices"].get(device_id)
        return dict(record.get("state", {})) if isinstance(record, dict) else {}

    def _apply_state(self, device_id: str, state_update: dict):
        if not state_update:
            return

        def mutate(document):
            self._validate_store(document)
            record = document["devices"].get(device_id)
            if record is not None:
                record["state"].update(state_update)
                record["state"]["uptime_s"] = int(record["state"].get("uptime_s", 0)) + 1
            return True

        self.store.update(mutate, {"schema_version": SIM_STORE_SCHEMA_VERSION, "devices": {}, "events": []})
