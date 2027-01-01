from collections import deque
from threading import Event, Thread
from fastapi.testclient import TestClient
import pytest

from app.services.resources.local_inference_gate import LocalInferenceDeferred, LocalInferenceGate
from app.services.resources.resource_budget_service import ResourceBudgetService


def test_occupied_slot_skips_redundant_memory_samples(monkeypatch):
    samples = []
    monkeypatch.setattr(ResourceBudgetService, "execution_guidance", lambda self: samples.append(1) or {"resource_pressure": "normal"})
    monkeypatch.setattr(LocalInferenceGate, "_events", deque(maxlen=500))
    started, release = Event(), Event()
    def work():
        started.set()
        assert release.wait(5)
        return "done"
    thread = Thread(target=lambda: LocalInferenceGate.run("test", "local", work))
    thread.start()
    try:
        assert started.wait(3)
        for _ in range(20):
            with pytest.raises(LocalInferenceDeferred, match="active"):
                LocalInferenceGate.run("test", "local", lambda: pytest.fail("occupied slot ran"))
        assert len(samples) == 1
        assert LocalInferenceGate.status()["occupied_slot_deferrals"] == 20
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive()
    assert LocalInferenceGate.status()["active"] == 0
    assert LocalInferenceGate.status()["outcome_counts"] == {"completed": 1, "failed": 0, "deferred": 20}


def test_actual_host_resource_gate_and_api_metrics(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(LocalInferenceGate, "_events", deque(maxlen=500))
    calls = []
    try:
        LocalInferenceGate.run("acceptance_probe", "local_test", lambda: calls.append(True))
        assert calls == [True]
        outcome = "completed"
    except LocalInferenceDeferred:
        assert calls == []
        outcome = "deferred"
    response = TestClient(app).get("/resources/runtime")
    assert response.status_code == 200
    data = response.json()
    assert data["memory"]["available"] is True
    assert data["memory"]["total_gib"] > 0
    assert data["resource_pressure"] in {"normal", "constrained", "critical"}
    gate = data["local_inference"]
    assert gate["active"] == 0 and gate["max_concurrent"] == 1
    assert gate["outcome_counts"][outcome] == 1
    assert gate["sample_count"] == 1
    assert gate["recent_events"][0]["operation"] == "acceptance_probe"
