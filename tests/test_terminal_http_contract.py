"""HTTP contract across terminal router, Brain gate, feature activation, sandbox and durable history.

These tests use a harmless fake sandbox only; they do not prove VM isolation.
"""
from __future__ import annotations

import subprocess

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routes import project_terminal as route
from app.services.workspace.container_sandbox_provider import SandboxStatus
from app.services.workspace.project_terminal_service import ProjectTerminalService


class FakeVerifiedSandbox:
    def __init__(self):
        self.calls = []

    def status(self):
        return SandboxStatus(True, "windows_sandbox", "verified")

    def run(self, command, project_path, *, timeout):
        self.calls.append((tuple(command), str(project_path), timeout))
        return subprocess.CompletedProcess(command, returncode=0, stdout="safe check completed", stderr="")


def setup_terminal(tmp_path, monkeypatch):
    project = tmp_path / "generated" / "demo" / "v1"
    project.mkdir(parents=True)
    (project / "app").mkdir()
    (project / "app" / "example.py").write_text("value = 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    sandbox = FakeVerifiedSandbox()
    service = ProjectTerminalService(
        tmp_path / "runs.json", sandbox=sandbox, execution_opt_in=True,
    )
    monkeypatch.setattr(route, "service", service)
    app = FastAPI()
    app.include_router(route.router)
    return TestClient(app), sandbox, service


def test_http_reports_feature_disabled_until_enabled(tmp_path, monkeypatch):
    client, sandbox, _ = setup_terminal(tmp_path, monkeypatch)
    monkeypatch.setattr(route, "_terminal_feature_enabled", lambda: False)
    monkeypatch.setattr(route, "run_through_main_brain", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("Main Brain must not be contacted when feature is disabled")
    ))

    path = "/projects/demo/v1/terminal"
    response = client.get(path + "/commands")
    assert response.status_code == 200
    assert response.json()["execution_enabled"] is False
    assert response.json()["reason"] == "terminal_feature_not_enabled"
    assert set(response.json()["commands"]) == set(service_command_ids())

    posted = client.post(path + "/run", json={
        "project": "demo", "version": "v1", "command_id": "compileall",
        "trusted_project": True,
    })
    assert posted.status_code == 200
    assert posted.json()["code"] == "terminal_feature_not_enabled"
    assert sandbox.calls == []


def service_command_ids():
    return ProjectTerminalService.COMMANDS


def test_http_requires_user_trust_before_brain_or_provider(tmp_path, monkeypatch):
    client, sandbox, _ = setup_terminal(tmp_path, monkeypatch)
    monkeypatch.setattr(route, "_terminal_feature_enabled", lambda: True)
    monkeypatch.setattr(route, "run_through_main_brain", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("no Brain call without user trust")
    ))

    result = client.post("/projects/demo/v1/terminal/run", json={
        "project": "demo", "version": "v1", "command_id": "compileall",
    }).json()
    assert result["code"] == "trust_confirmation_required"
    assert sandbox.calls == []


def test_http_requires_brain_authorization_for_verified_provider(tmp_path, monkeypatch):
    client, sandbox, service = setup_terminal(tmp_path, monkeypatch)
    monkeypatch.setattr(route, "_terminal_feature_enabled", lambda: True)
    monkeypatch.setattr(route, "run_through_main_brain", lambda *a, **k: {
        "authorized": False, "brain": {"code": "not_authorized"},
    })

    result = client.post("/projects/demo/v1/terminal/run", json={
        "project": "demo", "version": "v1", "command_id": "pytest",
        "trusted_project": True,
    }).json()
    assert result["code"] == "brain_validation_failed"
    assert sandbox.calls == []
    assert service.list_runs() == []


def test_http_persists_allowlisted_success_only_after_brain(tmp_path, monkeypatch):
    client, sandbox, service = setup_terminal(tmp_path, monkeypatch)
    monkeypatch.setattr(route, "_terminal_feature_enabled", lambda: True)
    brain_calls = []

    def approved_brain(*args, **kwargs):
        brain_calls.append((args, kwargs))
        assert len(sandbox.calls) == len(brain_calls) - 1
        return {"authorized": True, "brain": {}}

    monkeypatch.setattr(route, "run_through_main_brain", approved_brain)
    path = "/projects/demo/v1/terminal"
    result = client.post(path + "/run", json={
        "project": "demo", "version": "v1", "command_id": "compileall",
        "trusted_project": True,
    }).json()

    assert result["success"] is True
    assert len(brain_calls) == 1
    assert sandbox.calls[0][0] == ("python", "-m", "compileall", "app")
    assert sandbox.calls[0][2] == 120
    assert service.list_runs("demo", "v1")[0]["status"] == "completed"
    assert len(client.get(path + "/runs").json()["runs"]) == 1
    assert "safe check completed" in result["run"]["output"]

    disallowed = client.post(path + "/run", json={
        "project": "demo", "version": "v1", "command_id": "powershell",
        "trusted_project": True,
    }).json()
    assert disallowed["code"] == "command_not_allowed"
    assert len(sandbox.calls) == 1


def test_http_rechecks_feature_after_main_brain(tmp_path, monkeypatch):
    client, sandbox, service = setup_terminal(tmp_path, monkeypatch)
    state = {"enabled": True}
    monkeypatch.setattr(route, "_terminal_feature_enabled", lambda: state["enabled"])

    def revoked_in_brain(*args, **kwargs):
        state["enabled"] = False
        return {"authorized": True, "brain": {}}

    monkeypatch.setattr(route, "run_through_main_brain", revoked_in_brain)
    result = client.post("/projects/demo/v1/terminal/run", json={
        "project": "demo", "version": "v1", "command_id": "pytest",
        "trusted_project": True,
    }).json()
    assert result["code"] == "terminal_feature_not_enabled"
    assert sandbox.calls == []
    assert service.list_runs() == []


def test_http_rejects_body_url_mismatch(tmp_path, monkeypatch):
    client, sandbox, _ = setup_terminal(tmp_path, monkeypatch)
    result = client.post("/projects/demo/v1/terminal/run", json={
        "project": "other", "version": "v1", "command_id": "pytest",
        "trusted_project": True,
    })
    assert result.status_code == 200
    assert result.json()["code"] == "path_mismatch"
    assert sandbox.calls == []


def test_http_unavailable_never_dispatches_even_if_readiness_changes(tmp_path, monkeypatch):
    client, sandbox, service = setup_terminal(tmp_path, monkeypatch)
    checks = iter([False, True])
    monkeypatch.setattr(service, 'execution_readiness', lambda: {'execution_enabled': next(checks), 'reason': 'sandbox_unverified'})
    def forbidden(*args, **kwargs):
        raise AssertionError('Denied requests must never dispatch')
    monkeypatch.setattr(service, 'run', forbidden)
    monkeypatch.setattr(route, 'run_through_main_brain', forbidden)
    result = client.post('/projects/demo/v1/terminal/run', json={'project': 'demo', 'version': 'v1', 'command_id': 'compileall', 'trusted_project': True}).json()
    assert result['code'] == 'project_execution_disabled'
    assert sandbox.calls == []


def test_http_untrusted_never_invokes_execution_service(tmp_path, monkeypatch):
    client, sandbox, service = setup_terminal(tmp_path, monkeypatch)
    monkeypatch.setattr(route, '_terminal_feature_enabled', lambda: True)
    def forbidden(*args, **kwargs):
        raise AssertionError('Untrusted requests must never dispatch')
    monkeypatch.setattr(service, 'run', forbidden)
    monkeypatch.setattr(route, 'run_through_main_brain', forbidden)
    result = client.post('/projects/demo/v1/terminal/run', json={'project': 'demo', 'version': 'v1', 'command_id': 'compileall'}).json()
    assert result['code'] == 'trust_confirmation_required'
    assert sandbox.calls == []
