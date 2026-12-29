"""Regression tests: natural-language personal memory commands via /command.

Covers the Directive-26 defect where "Remember that my favorite ..." was
intercepted by project-reference resolution and answered with
"I do not have an active project to resolve that reference."
"""
from fastapi.testclient import TestClient

from app.main import app
from app.services.personal.personal_memory_command_service import (
    PersonalMemoryCommandService,
)
from app.services.personal.personal_os_service import PersonalMemory


def _client(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    return TestClient(app)


def _post(client, session_id, text):
    payload = {"input": text}
    if session_id:
        payload["session_id"] = session_id
    return client.post("/command", json=payload)


def test_remember_that_no_longer_hits_project_reference_resolution(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = _post(
        client, None,
        "Remember that my favorite engineering project is building robots using Arduino and ESP32.",
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["result"]["capability"] == "personal_memory"
    assert body["result"]["action"] == "remember"
    assert "saved" in body["message"]
    assert body.get("reference_resolution") is None
    stored = PersonalMemory().list("robots")
    assert len(stored) == 1
    assert "Arduino" in stored[0]["text"]


def test_remember_persists_across_service_reinstantiation(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    _post(client, None, "Remember that I prefer dark mode in every app.")
    # A fresh service instance reads the same on-disk store (simulated restart).
    items = PersonalMemory().list("dark mode")
    assert len(items) == 1
    assert items[0]["kind"] == "preference"


def test_recall_returns_saved_memory(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    _post(client, None, "Remember that my favorite engineering project is building robots using Arduino and ESP32.")
    response = _post(client, None, "What do you remember about robots?")
    body = response.json()
    assert body["success"] is True
    assert body["result"]["action"] == "recall"
    assert body["result"]["items"]
    assert "robots" in body["message"]


def test_recall_with_no_match_reports_empty(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    response = _post(client, None, "What do you remember about underwater basket weaving?")
    body = response.json()
    assert body["success"] is True
    assert body["result"]["action"] == "recall"
    assert body["result"]["items"] == []


def test_forget_requires_confirmation_then_removes(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    first = _post(client, None, "Remember that my favorite engineering project is building robots using Arduino and ESP32.")
    session_id = first.json()["session_id"]

    pending = _post(client, session_id, "Forget my favorite engineering project")
    body = pending.json()
    assert body["result"]["action"] == "forget_pending"
    assert "confirm" in body["message"].lower()
    # Nothing removed yet — approval gate held.
    assert PersonalMemory().list("robots")

    confirmed = _post(client, session_id, "confirm")
    assert confirmed.json()["result"]["action"] == "forget"
    assert confirmed.json()["success"] is True
    assert PersonalMemory().list("robots") == []


def test_forget_cancel_keeps_memory(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    first = _post(client, None, "Remember that I love espresso.")
    session_id = first.json()["session_id"]
    _post(client, session_id, "Forget the espresso memory")
    cancelled = _post(client, session_id, "cancel")
    assert cancelled.json()["result"]["action"] == "cancel"
    assert PersonalMemory().list("espresso")


def test_forget_without_match_falls_through_to_normal_routing(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    # No memory exists; the request must not be claimed by the memory handler.
    response = _post(client, None, "Forget the dentist appointment")
    body = response.json()
    assert body.get("result", {}).get("capability") != "personal_memory" or body["result"].get("action") != "forget"


def test_bare_confirm_without_pending_falls_through(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    class FakeConversationRouter:
        def chat(self, message, history=None, **kwargs):
            return "Sure — what would you like to confirm?"
    monkeypatch.setattr("app.routes.command.ConversationProviderRouter", FakeConversationRouter)
    response = _post(client, None, "yes")
    body = response.json()
    assert body["result"]["capability"] == "conversation"


def test_update_memory(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    _post(client, None, "Remember that my favorite engineering project is building robots using Arduino and ESP32.")
    response = _post(client, None, "Update my favorite engineering project to building robots using Raspberry Pi Pico")
    body = response.json()
    assert body["success"] is True
    assert body["result"]["action"] == "update"
    items = PersonalMemory().list("robots")
    assert len(items) == 1
    assert "Raspberry Pi Pico" in items[0]["text"]


def test_project_commands_still_use_reference_resolution(monkeypatch, tmp_path):
    """A genuine project-reference follow-up must keep working."""
    client = _client(monkeypatch, tmp_path)
    # "continue it" contains an anaphora; with no active project it should
    # still produce the reference-resolution clarification, not a memory reply.
    response = _post(client, None, "continue it")
    body = response.json()
    assert body.get("reference_resolution", {}).get("status") == "unresolved"
    assert "project" in body["message"].lower()


def test_remember_active_project_reference_falls_through(monkeypatch, tmp_path):
    """'Remember that this project ...' is a project decision, not a
    personal-memory write; it must reach normal command routing."""
    client = _client(monkeypatch, tmp_path)
    service = PersonalMemoryCommandService()
    assert service.try_handle(
        "Remember that this project should use JWT authentication.", "s1"
    ) is None
    assert service.try_handle(
        "Remember that the project deadline is Friday.", "s1"
    ) is None
    # Personal phrasing must still be captured as memory.
    assert service.try_handle(
        "Remember that my favorite engineering project is building robots.", "s1"
    ) is not None
