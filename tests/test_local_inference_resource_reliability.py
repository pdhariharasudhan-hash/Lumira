import io
import json
import sys
import threading
import time
from types import ModuleType

import pytest

from app.services.resources.local_inference_gate import (
    LocalInferenceDeferred,
    LocalInferenceGate,
)
from app.services.providers.ollama_summary_provider import OllamaSummaryProvider
from app.services.providers.ollama_chat_provider import OllamaChatProvider
from app.services.providers.ollama_vision_provider import OllamaVisionProvider
from app.services.voice.microphone_capture_service import MicrophoneCaptureService
from app.services.resources.resource_budget_service import ResourceBudgetService


@pytest.fixture(autouse=True)
def normal_resource_guidance(monkeypatch):
    monkeypatch.setattr(
        ResourceBudgetService,
        "execution_guidance",
        lambda self: {
            "resource_profile": "low_memory",
            "resource_pressure": "normal",
            "max_concurrent_agents": 1,
            "max_concurrent_local_model_requests": 1,
            "max_provider_files": 6,
            "max_context_characters": 30000,
            "max_file_characters": 12000,
            "avoid_loading_multiple_local_models": True,
            "defer_optional_heavy_media_work": False,
        },
    )


def test_local_inference_gate_allows_one_and_defers_second():
    release = threading.Event()

    def slow():
        release.wait(timeout=2)
        return {"success": True}

    thread = threading.Thread(
        target=lambda: LocalInferenceGate.run("test", "test", slow),
    )
    thread.start()
    time.sleep(0.05)
    with pytest.raises(RuntimeError, match="active"):
        LocalInferenceGate.run("test", "test", lambda: {"success": True})
    release.set()
    thread.join(timeout=2)
    assert not thread.is_alive()


def test_local_inference_gate_status_is_bounded():
    status = LocalInferenceGate.status()
    assert status["max_concurrent"] == 1
    assert len(status["recent_events"]) <= 50


@pytest.mark.parametrize("pressure", ["constrained", "critical", "unknown"])
def test_local_inference_gate_defers_when_memory_is_not_normal(monkeypatch, pressure):
    monkeypatch.setattr(
        ResourceBudgetService,
        "execution_guidance",
        lambda self: {"resource_pressure": pressure},
    )
    calls = []

    with pytest.raises(LocalInferenceDeferred):
        LocalInferenceGate.run(
            "test",
            "test",
            lambda: calls.append("inference"),
        )

    assert calls == []
    assert LocalInferenceGate.status()["recent_events"][-1]["detail"] == (
        f"resource_pressure_{pressure}"
    )


def test_ollama_summary_empty_response_is_rejected(monkeypatch):
    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *args, **kwargs: Response(json.dumps({"choices": [{"message": {"content": ""}}]}).encode()),
    )
    with pytest.raises(ValueError, match="empty summary"):
        OllamaSummaryProvider().summarize("Short transcript")


def test_ollama_chat_timeout_is_reported(monkeypatch):
    def timeout(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr("urllib.request.urlopen", timeout)
    with pytest.raises(RuntimeError, match="unavailable"):
        OllamaChatProvider().chat("Hello")


def test_ollama_vision_empty_response_is_rejected(monkeypatch):
    class Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    opener = type("Opener", (), {
        "open": lambda self, *args, **kwargs: Response(json.dumps({"response": ""}).encode())
    })()
    monkeypatch.setattr(
        "app.services.providers.ollama_vision_provider.urllib.request.build_opener",
        lambda *args, **kwargs: opener,
    )
    with pytest.raises(ValueError, match="empty or oversized"):
        OllamaVisionProvider().analyze(
            b"\x89PNG\r\n\x1a\nfake"
        )


def test_microphone_devices_dependency_failure_is_structured(monkeypatch):
    import builtins
    original = builtins.__import__

    def missing_sounddevice(name, *args, **kwargs):
        if name == "sounddevice":
            raise ImportError("missing")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing_sounddevice)
    result = MicrophoneCaptureService().devices()
    assert result["success"] is False
    assert result["code"] == "microphone_dependency_unavailable"


def test_microphone_capture_stops_recording_when_wait_times_out(monkeypatch):
    sounddevice = ModuleType("sounddevice")
    stop_calls = []
    sounddevice.rec = lambda *args, **kwargs: object()
    sounddevice.wait = lambda **kwargs: (_ for _ in ()).throw(TimeoutError("timeout"))
    sounddevice.stop = lambda: stop_calls.append(True)
    monkeypatch.setitem(sys.modules, "sounddevice", sounddevice)
    monkeypatch.setitem(sys.modules, "numpy", ModuleType("numpy"))

    class Artifacts:
        def create_binary_artifact(self, *args, **kwargs):
            raise AssertionError("timed-out audio must not be stored")

    result = MicrophoneCaptureService(artifacts=Artifacts()).record(0.25)

    assert result["success"] is False
    assert result["code"] == "microphone_recording_failed"
    assert result["error"] == "TimeoutError"
    assert stop_calls == [True]


@pytest.mark.parametrize("pressure", ["constrained", "critical", "unknown"])
def test_microphone_capture_defers_without_verified_memory_headroom(monkeypatch, pressure):
    monkeypatch.setattr(
        ResourceBudgetService,
        "execution_guidance",
        lambda self: {"resource_pressure": pressure},
    )
    import builtins
    original = builtins.__import__

    def reject_capture_import(name, *args, **kwargs):
        if name == "sounddevice":
            raise AssertionError("microphone must not be accessed without safe headroom")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_capture_import)

    result = MicrophoneCaptureService(artifacts=object()).record(0.25)

    assert result["success"] is False
    assert result["state"] == "deferred"
    assert result["code"] == (
        "resource_pressure_unknown"
        if pressure == "unknown"
        else f"resource_pressure_{pressure}"
    )
