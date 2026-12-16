from types import SimpleNamespace

from app.services.brain.pipeline_guard import PipelineGuard


def test_verification_guard_allows_ready_state():
    state = SimpleNamespace(
        verification=SimpleNamespace(
            ready_for_execution=True,
            passed_checks=["ok"],
            failed_checks=[],
            warnings=[],
        ),
        verification_result=None,
    )
    assert PipelineGuard.should_stop("verification", state) is False
    assert state.verification_result["ready_for_execution"] is True


def test_verification_guard_stops_failed_state():
    state = SimpleNamespace(
        verification=SimpleNamespace(
            ready_for_execution=False,
            passed_checks=[],
            failed_checks=["plan"],
            warnings=[],
        ),
        verification_result=None,
    )
    assert PipelineGuard.should_stop("verification", state) is True
    assert state.verification_result["failed_checks"] == ["plan"]


def test_execution_readiness_requires_literal_true_and_stops_protected_pipeline():
    state = SimpleNamespace(
        verification=SimpleNamespace(
            ready_for_execution="true",
            passed_checks=[],
            failed_checks=[],
            warnings=[],
        ),
        verification_result=None,
        execution_context=SimpleNamespace(
            metadata={"require_execution_ready": True},
        ),
    )

    assert PipelineGuard.should_stop("verification", state) is True
    assert state.verification_result["ready_for_execution"] is False


def test_execution_readiness_rejection_stops_later_brain_stages():
    from app.services.brain.brain_executor import BrainExecutor
    from app.services.brain.brain_state import BrainState

    calls = []

    class Verification:
        name = "verification"
        order = 1

        def execute(self, state):
            calls.append(self.name)
            state.verification.ready_for_execution = False
            return state

    class Learning:
        name = "learning"
        order = 2

        def execute(self, state):
            calls.append(self.name)
            return state

    class Registry:
        def get_modules(self):
            return [Verification(), Learning()]

    state = BrainState()
    state.execution_context.metadata["require_execution_ready"] = True
    result = BrainExecutor(Registry()).execute_with_trace(state)

    assert calls == ["verification"]
    assert result["state"].status == "rejected"
