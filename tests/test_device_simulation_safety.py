"""Device simulation, emergency stop and command audit coverage."""
from fastapi.testclient import TestClient

from app.main import app
from app.services.devices.device_gateway_service import DeviceGatewayService
from app.services.devices.device_safety_service import DeviceSafetyService, DeviceCommandAudit
from app.services.providers.provider_registry import ProviderRegistry
from app.services.providers.simulated_device_transport import SimulatedDeviceTransport


def _sim_transport():
    return SimulatedDeviceTransport()


def test_simulated_device_full_command_cycle(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    transport = _sim_transport()
    ProviderRegistry.register("device_transport", transport)
    try:
        client = TestClient(app)
        created = client.post("/devices/simulation/devices", json={
            "device_id": "sim-esp32-1", "device_type": "esp32"})
        assert created.status_code == 201
        assert created.json()["simulated"] is True

        registered = client.post("/devices/register", json={
            "device_id": "sim-esp32-1", "device_type": "esp32",
            "capabilities": ["led.toggle", "telemetry.read"],
            "permissions": ["commands.receive", "telemetry.read"],
            "connection": "local",
        })
        assert registered.status_code == 200

        # Before any heartbeat the command must be refused.
        early = client.post("/devices/sim-esp32-1/commands", json={
            "device_type": "esp32", "action": "led.toggle", "payload": {}})
        assert early.status_code == 409

        beat = client.post("/devices/simulation/messages", json={
            "device_id": "sim-esp32-1", "device_type": "esp32",
            "message_type": "heartbeat", "payload": {"simulated": True}})
        assert beat.status_code == 202

        sent = client.post("/devices/sim-esp32-1/commands", json={
            "device_type": "esp32", "action": "led.toggle", "payload": {}})
        assert sent.status_code == 200
        assert sent.json()["success"] is True
        assert sent.json()["command_id"].startswith("sim-")

        # Command result + heartbeat were injected by the simulator.
        messages = client.get("/devices/messages").json()["messages"]
        assert any(m["message_type"] == "command_result" for m in messages)

        audit = client.get("/devices/commands/audit").json()["entries"]
        assert audit and audit[0]["action"] == "led.toggle" and audit[0]["success"] is True

        discover = client.get("/devices/discover").json()
        assert discover["simulated_transport"] is True
        matches = [d for d in discover["devices"] if d["device_id"] == "sim-esp32-1"]
        assert len(matches) == 1
        assert matches[0]["simulated_transport"] is True
    finally:
        ProviderRegistry.clear()


def test_actuator_commands_are_never_acknowledged_by_simulator(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    transport = _sim_transport()
    ProviderRegistry.register("device_transport", transport)
    try:
        client = TestClient(app)
        client.post("/devices/simulation/devices", json={"device_id": "sim-robot", "device_type": "robotics"})
        client.post("/devices/register", json={
            "device_id": "sim-robot", "device_type": "robotics",
            "capabilities": ["motor.forward"], "permissions": ["commands.receive", "robot.motion"],
            "connection": "local"})
        client.post("/devices/simulation/messages", json={
            "device_id": "sim-robot", "device_type": "robotics",
            "message_type": "heartbeat", "payload": {}})
        result = client.post("/devices/sim-robot/commands", json={
            "device_type": "robotics", "action": "motor.forward", "payload": {"speed": 50}})
        assert result.status_code == 422
        assert result.json()["detail"]["code"] == "actuator_not_simulated"
    finally:
        ProviderRegistry.clear()


def test_emergency_stop_blocks_then_release_restores(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    transport = _sim_transport()
    ProviderRegistry.register("device_transport", transport)
    safety = DeviceSafetyService()
    try:
        client = TestClient(app)
        client.post("/devices/simulation/devices", json={"device_id": "sim-pico", "device_type": "raspberry_pi_pico"})
        client.post("/devices/register", json={
            "device_id": "sim-pico", "device_type": "raspberry_pi_pico",
            "capabilities": ["self_test"], "permissions": ["commands.receive"],
            "connection": "local"})
        client.post("/devices/simulation/messages", json={
            "device_id": "sim-pico", "device_type": "raspberry_pi_pico",
            "message_type": "heartbeat", "payload": {}})

        # Estop requires explicit confirmation.
        assert client.post("/devices/estop", json={"confirmed": False}).status_code == 409
        engaged = client.post("/devices/estop", json={"confirmed": True, "reason": "test halt"})
        assert engaged.status_code == 200 and engaged.json()["active"] is True

        blocked = client.post("/devices/sim-pico/commands", json={
            "device_type": "raspberry_pi_pico", "action": "self_test", "payload": {}})
        assert blocked.status_code == 503
        assert blocked.json()["detail"]["code"] == "emergency_stop_active"
        # Inbound device messages are still accepted during estop.
        assert client.post("/devices/simulation/messages", json={
            "device_id": "sim-pico", "device_type": "raspberry_pi_pico",
            "message_type": "telemetry", "payload": {"temp": 21}}).status_code == 202

        released = client.post("/devices/estop/release", json={"confirmed": True})
        assert released.json()["active"] is False
        sent = client.post("/devices/sim-pico/commands", json={
            "device_type": "raspberry_pi_pico", "action": "self_test", "payload": {}})
        assert sent.status_code == 200
        assert DeviceSafetyService().status()["history"]
    finally:
        ProviderRegistry.clear()


def test_gateway_records_audit_for_failed_transport(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    class FailingTransport:
        provider_scope = "local"
        def send_command(self, *args):
            return {"success": False, "code": "device_offline"}

    gateway = DeviceGatewayService(transport=FailingTransport(),
                                   audit=DeviceCommandAudit())
    result = gateway.send_command("dev-1", "esp32", "ping", {})
    assert result["success"] is False
    entries = DeviceCommandAudit().list(10)
    assert entries[0]["action"] == "ping" and entries[0]["success"] is False


def test_simulated_devices_auto_heartbeat_and_overview_flag(tmp_path, monkeypatch):
    import time
    monkeypatch.chdir(tmp_path)
    transport = SimulatedDeviceTransport(heartbeat_interval_s=0.05)
    ProviderRegistry.register("device_transport", transport)
    try:
        client = TestClient(app)
        client.post("/devices/simulation/devices", json={"device_id": "sim-auto", "device_type": "esp32"})
        client.post("/devices/register", json={
            "device_id": "sim-auto", "device_type": "esp32",
            "capabilities": ["self_test"], "permissions": ["commands.receive"],
            "connection": "local"})
        # No manual heartbeat: the background loop must keep it fresh.
        deadline = time.time() + 5
        fresh = False
        while time.time() < deadline:
            overview = client.get("/devices/ecosystem/overview").json()
            device = next((d for d in overview["devices"] if d["device_id"] == "sim-auto"), None)
            if device and device.get("heartbeat_fresh") is True:
                fresh = True
                break
            time.sleep(0.1)
        assert fresh is True
        assert device["simulated"] is True
        assert overview["transport"]["simulated"] is True
        # Auto-heartbeats must not flood the simulation event log.
        events = client.get("/devices/simulation").json()["events"]
        assert not any(e.get("kind") == "inbound_heartbeat" for e in events)
    finally:
        transport._heartbeat_stop.set()
        ProviderRegistry.clear()


def test_simulation_routes_report_disabled_without_transport(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ProviderRegistry.clear()
    client = TestClient(app)
    status = client.get("/devices/simulation").json()
    assert status["enabled"] is False
    assert client.post("/devices/simulation/devices", json={
        "device_id": "x", "device_type": "esp32"}).status_code == 409
