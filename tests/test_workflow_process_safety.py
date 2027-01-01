import app.agents.workflow_engine as workflow_module
from app.agents.workflow_engine import (
    WorkflowEngine,
    _terminate_workflow_process,
    _workflow_stage_worker,
)


def test_workflow_child_exception_does_not_expose_raw_details(monkeypatch):
    class ExplodingRouter:
        def execute_step(self, step, goal, context):
            raise RuntimeError("API_KEY=secret-value at C:\\Users\\private\\project.py")

    class Output:
        value = None

        def put(self, value):
            self.value = value

    monkeypatch.setattr(workflow_module, "WorkflowStepRouter", lambda: ExplodingRouter())
    output = Output()

    _workflow_stage_worker("search", "private query", {}, output)

    assert output.value == {"ok": False, "error_type": "RuntimeError"}
    assert "secret-value" not in str(output.value)
    assert "C:\\Users\\private" not in str(output.value)


def test_workflow_process_cleanup_escalates_and_confirms_exit():
    class StubbornProcess:
        def __init__(self):
            self.alive = True
            self.terminated = 0
            self.killed = 0
            self.joins = []

        def is_alive(self):
            return self.alive

        def terminate(self):
            self.terminated += 1

        def kill(self):
            self.killed += 1
            self.alive = False

        def join(self, timeout=None):
            self.joins.append(timeout)

    process = StubbornProcess()

    assert _terminate_workflow_process(process, grace_seconds=0.01) is True
    assert process.terminated == 1
    assert process.killed == 1
    assert process.is_alive() is False
    assert len(process.joins) == 2


def test_workflow_process_cleanup_does_not_kill_after_cooperative_termination():
    class CooperativeProcess:
        def __init__(self):
            self.alive = True
            self.killed = 0

        def is_alive(self):
            return self.alive

        def terminate(self):
            self.alive = False

        def kill(self):
            self.killed += 1

        def join(self, timeout=None):
            pass

    process = CooperativeProcess()

    assert _terminate_workflow_process(process, grace_seconds=0.01) is True
    assert process.killed == 0
    assert process.is_alive() is False

class _FakeQueue:
    def __init__(self, outcome):
        self.outcome = outcome

    def get(self, timeout=None):
        return self.outcome() if callable(self.outcome) else self.outcome

    def close(self):
        pass


class _FakeProcess:
    def start(self):
        pass


class _FakeContext:
    def __init__(self, outcome):
        self.outcome = outcome

    def Queue(self, maxsize=1):
        return _FakeQueue(self.outcome)

    def Process(self, target=None, args=(), daemon=None):
        return _FakeProcess()


def _make_isolated_engine(monkeypatch, outcome, cleanup_confirmed):
    context = _FakeContext(outcome)
    monkeypatch.setattr(
        workflow_module.multiprocessing,
        "get_context",
        lambda method: context,
    )
    monkeypatch.setattr(
        workflow_module,
        "_terminate_workflow_process",
        lambda process, grace_seconds=2.0: cleanup_confirmed,
    )
    gate_state = {"released": 0, "quarantined": 0}
    monkeypatch.setattr(
        workflow_module.LocalExecutionGate,
        "acquire",
        lambda operation: {
            "allowed": True,
            "token": "test-workflow-token",
            "capacity": 1,
            "active": 1,
        },
    )
    monkeypatch.setattr(
        workflow_module.LocalExecutionGate,
        "release",
        lambda token: gate_state.__setitem__("released", gate_state["released"] + 1) or True,
    )
    monkeypatch.setattr(
        workflow_module.LocalExecutionGate,
        "quarantine",
        lambda token: gate_state.__setitem__("quarantined", gate_state["quarantined"] + 1) or True,
    )
    engine = WorkflowEngine.__new__(WorkflowEngine)
    engine.isolated = True
    engine.timeout_seconds = 1
    engine.worker_target = lambda *args: None
    engine._test_gate_state = gate_state
    return engine


def test_workflow_stage_failure_withholds_child_exception_text(monkeypatch):
    engine = _make_isolated_engine(
        monkeypatch,
        {
            "ok": False,
            "error_type": "RuntimeError",
            "error": "API_KEY=secret-value at C:\\Users\\private",
        },
        cleanup_confirmed=True,
    )

    result = engine._execute_stage("run-sanitized", "search", "goal", {})

    assert result["success"] is False
    assert result["code"] == "capability_execution_failed"
    assert result["error"]["type"] == "RuntimeError"
    assert "secret-value" not in str(result)
    assert "C:\\Users\\private" not in str(result)
    assert result["process_cleanup"] == "confirmed"


def test_workflow_stage_rejects_success_when_process_exit_is_unconfirmed(monkeypatch):
    engine = _make_isolated_engine(
        monkeypatch,
        {"ok": True, "result": {"success": True, "status": "completed"}},
        cleanup_confirmed=False,
    )

    result = engine._execute_stage("run-stuck", "search", "goal", {})

    assert result["success"] is False
    assert result["code"] == "capability_process_cleanup_failed"
    assert result["process_cleanup"] == "unconfirmed"
    assert "result was rejected" in result["message"]
    assert engine._test_gate_state == {"released": 0, "quarantined": 1}


def test_workflow_cancel_records_request_for_executor_owned_cleanup():
    class LiveProcess:
        def __init__(self):
            self.terminated = 0

        def is_alive(self):
            return True

        def terminate(self):
            self.terminated += 1

    run_id = "cancel-owned-cleanup-test"
    process = LiveProcess()
    WorkflowEngine._active_processes[run_id] = process
    WorkflowEngine._cancelled_runs.discard(run_id)
    try:
        assert WorkflowEngine.cancel(run_id) is True
        assert run_id in WorkflowEngine._cancelled_runs
        assert process.terminated == 0
    finally:
        WorkflowEngine._active_processes.pop(run_id, None)
        WorkflowEngine._cancelled_runs.discard(run_id)


def test_workflow_cancel_racing_with_result_prevents_result_acceptance(monkeypatch):
    run_id = "run-cancel-result-race"

    def return_result_after_cancel():
        WorkflowEngine._cancelled_runs.add(run_id)
        return {"ok": True, "result": {"success": True, "status": "completed"}}

    engine = _make_isolated_engine(
        monkeypatch,
        return_result_after_cancel,
        cleanup_confirmed=True,
    )

    result = engine._execute_stage(run_id, "search", "goal", {})

    assert result["success"] is False
    assert result["code"] == "capability_cancelled"
    assert result["process_cleanup"] == "confirmed"
    assert run_id not in WorkflowEngine._cancelled_runs
