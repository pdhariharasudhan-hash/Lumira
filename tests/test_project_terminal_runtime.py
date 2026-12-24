"""End-to-end terminal opt-in and authority boundaries without starting a VM."""
from __future__ import annotations

from app.routes import project_terminal as terminal_route
from app.services.features.feature_registry_service import FeatureRegistryService
from app.services.workspace.container_sandbox_provider import SandboxStatus
from app.services.workspace.project_terminal_service import ProjectTerminalService
from app.services.workspace.terminal_runtime import create_project_terminal_service
from app.services.workspace.windows_sandbox_provider import WindowsSandboxProvider


def test_default_runtime_is_fail_closed(tmp_path, monkeypatch):
    monkeypatch.delenv("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED", raising=False)
    service = create_project_terminal_service(tmp_path / "runs.json")
    assert service.execution_readiness() == {
        "execution_enabled": False, "reason": "execution_disabled"
    }
    assert service.run("demo", "v1", "pytest", trusted_project=True)["code"] == "project_execution_disabled"


def test_windows_opt_in_requires_a_live_verified_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED", "1")
    monkeypatch.setattr(
        WindowsSandboxProvider, "status",
        lambda self: SandboxStatus(False, "windows_sandbox", "feature_unavailable"),
    )
    service = create_project_terminal_service(tmp_path / "runs.json")
    assert isinstance(service.sandbox, WindowsSandboxProvider)
    assert service.execution_readiness() == {
        "execution_enabled": False, "reason": "sandbox_unverified"
    }
    assert service.run("demo", "v1", "pytest", trusted_project=True)["code"] == "project_execution_disabled"


def test_windows_opt_in_reports_ready_only_with_verification(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED", "1")
    monkeypatch.setattr(
        WindowsSandboxProvider, "status",
        lambda self: SandboxStatus(True, "windows_sandbox", "verified"),
    )
    service = create_project_terminal_service(tmp_path / "runs.json")
    assert service.execution_readiness() == {"execution_enabled": True, "reason": "ready"}
    assert service._sandbox_explicit is True
    assert service._execution_opt_in is True


def test_feature_activation_fails_closed_without_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED", "1")
    monkeypatch.setattr(
        WindowsSandboxProvider, "status",
        lambda self: SandboxStatus(False, "windows_sandbox", "feature_unavailable"),
    )
    registry = FeatureRegistryService(str(tmp_path / "features.json"))
    assert registry.can_enable("terminal")[0] is False
    assert registry.can_enable_many(["projects", "terminal"])[0] is False
    assert registry.enable_many(["projects", "terminal"])[0] is False
    assert registry.is_enabled("terminal") is False


def test_feature_activation_accepts_verified_opt_in_and_dependencies(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED", "1")
    monkeypatch.setattr(
        WindowsSandboxProvider, "status",
        lambda self: SandboxStatus(True, "windows_sandbox", "verified"),
    )
    registry = FeatureRegistryService(str(tmp_path / "features.json"))
    allowed, blockers, ordered = registry.can_enable_many(["projects", "terminal"])
    assert allowed is True
    assert blockers == []
    assert ordered == ["projects", "terminal"]
    enabled, blockers, activated = registry.enable_many(["projects", "terminal"])
    assert enabled is True
    assert blockers == []
    assert activated == ["projects", "terminal"]
    assert registry.is_enabled("terminal") is True


def test_disabled_route_returns_capability_block_without_brain_execution(tmp_path, monkeypatch):
    monkeypatch.delenv("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED", raising=False)
    monkeypatch.setattr(
        terminal_route, "service",
        create_project_terminal_service(tmp_path / "runs.json"),
    )

    def brain_must_not_run(*args, **kwargs):
        raise AssertionError("Unavailable terminal must not dispatch Main Brain")

    monkeypatch.setattr(terminal_route, "run_through_main_brain", brain_must_not_run)
    request = terminal_route.TerminalRequest(
        project="demo", version="v1", command_id="pytest", trusted_project=True
    )
    assert terminal_route.terminal_run("demo", "v1", request)["code"] == "project_execution_disabled"


def test_ready_route_requires_brain_before_any_sandbox_dispatch(monkeypatch):
    class StubService:
        calls = 0

        def execution_readiness(self):
            return {"execution_enabled": True, "reason": "ready"}

        def run(self, *args, **kwargs):
            self.calls += 1
            return {"success": True}

    service = StubService()
    monkeypatch.setattr(terminal_route, "service", service)
    monkeypatch.setattr(terminal_route, "_terminal_feature_enabled", lambda: True)
    monkeypatch.setattr(
        terminal_route, "run_through_main_brain",
        lambda *args, **kwargs: {"authorized": False, "brain": {"code": "rejected"}},
    )
    request = terminal_route.TerminalRequest(
        project="demo", version="v1", command_id="pytest", trusted_project=True
    )
    assert terminal_route.terminal_run("demo", "v1", request)["code"] == "brain_validation_failed"
    assert service.calls == 0

    monkeypatch.setattr(
        terminal_route, "run_through_main_brain",
        lambda *args, **kwargs: {"authorized": True, "brain": {}},
    )
    assert terminal_route.terminal_run("demo", "v1", request)["success"] is True
    assert service.calls == 1
