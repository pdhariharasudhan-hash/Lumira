"""Exercise the real desktop proxy against the real FastAPI app on loopback."""
from pathlib import Path
from threading import Thread
import shutil
import socket
import subprocess
import time

import pytest
import uvicorn


def test_new_local_capabilities_over_real_desktop_proxy(tmp_path, monkeypatch):
    from app.main import app
    from app.services.memory.memory_service import MemoryService
    from app.services.learning.learning_evolution_service import LearningEvolutionService
    from app.services.security.security_audit_log_service import SecurityAuditLogService

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for desktop HTTP acceptance")
    script = Path(__file__).resolve().parents[1] / "lumira_desktop" / "local-capability-http-probe.cjs"
    monkeypatch.chdir(tmp_path)
    # This is a transport/integration fixture, not a RAM-threshold test.
    # Retain measured telemetry in /resources/runtime; stabilize guidance for
    # its tiny bounded diagnostics/animation fixture. Separate resource tests
    # exercise real deferral logic, including constrained/critical responses.
    from app.services.resources.resource_budget_service import ResourceBudgetService
    measured = ResourceBudgetService().execution_guidance()
    if measured["resource_pressure"] == "critical":
        pytest.skip("Insufficient host memory for the fixed integration fixture")
    monkeypatch.setattr(ResourceBudgetService, "execution_guidance", lambda self: {
        **measured, "resource_pressure": "normal", "defer_optional_heavy_media_work": False,
    })
    experience = MemoryService().record_experience("success", "Verified study observation", "Reviewed", verified=True)
    service = LearningEvolutionService()
    proposal = service.improve_knowledge("Study", "probeanchor observation", "Local experience",
        source_experience_ids=[experience["experience_id"]])
    service.review_knowledge(proposal["update_id"], True)
    SecurityAuditLogService().append(event_type="acceptance_probe", action="review", outcome="allowed")
    from app.agents.agent_manager import AgentManager
    from app.routes import autonomy as autonomy_route
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    monkeypatch.setattr(autonomy_route, "service", AutonomyPermissionService())
    # An actual dispatcher rejection, with no agent process or protected action.
    assert AgentManager().run("planner_agent", " ")["outcome_review_storage"] == "stored"
    project = tmp_path / "generated" / "probe-study" / "v1"
    project.mkdir(parents=True)
    (project / "README.md").write_text("Local study project", encoding="utf-8")
    import os
    from app.services.work_items.work_item_service import WorkItemService
    from app.services.sessions.session_manager_service import SessionManagerService
    from app.services.artifacts.artifact_manager_service import ArtifactManagerService
    from app.services.personal.local_workbench_service import LearnedPlaybooks
    work = WorkItemService()
    source = work.create_workflow("operations", "Proxy study checklist", "Review", ["Read", "Recall"])
    for task in source["tasks"]:
        work.update_task(source["workflow_id"], task["task_id"], "completed", result="Reviewed")
    session = SessionManagerService().create_session()
    audio = ArtifactManagerService().create_binary_artifact("audio", b"RIFF\x00\x00\x00\x00WAVE", "voice_capture", "wav")
    SessionManagerService().append_message(session["session_id"], "assistant", "Proxy saved voice turn", metadata={"voice_capture":{"audio_artifact_id":audio["artifact_id"]}})
    extra_args = ["--workbench-workflow=" + source["workflow_id"], "--workbench-session=" + session["session_id"]]
    if os.name == "nt":
        from app.services.providers.provider_registry import ProviderRegistry
        from app.services.providers.windows_sapi_speech_provider import WindowsSapiSpeechProvider
        monkeypatch.setitem(ProviderRegistry._providers, "speech_synthesis", WindowsSapiSpeechProvider())
        extra_args.append("--speech")
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(32)
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off", access_log=False))
    worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    worker.start()
    try:
        deadline = time.monotonic() + 15
        while not server.started and worker.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started, "Local acceptance backend did not start"
        result = subprocess.run([node, str(script), str(port), *extra_args], capture_output=True, text=True, timeout=180)
        assert result.returncode == 0, result.stderr
        assert "LOCAL_CAPABILITY_HTTP_PROBE_OK" in result.stdout
    finally:
        server.should_exit = True
        worker.join(10)
        sock.close()
    assert not worker.is_alive(), "Acceptance backend did not shut down"
