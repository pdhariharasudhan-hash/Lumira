from __future__ import annotations

import pytest

from app.services.brain.brain_authority import run_through_main_brain
from app.services.brain.operation_plans import OPERATION_TO_PLAN
from app.services.planner.plan_registry import PlanRegistry


def test_every_declared_operation_maps_to_a_registered_plan() -> None:
    registry = PlanRegistry()
    for operation, plan_name in OPERATION_TO_PLAN.items():
        steps = registry.get_plan(plan_name)
        assert isinstance(steps, list) and len(steps) >= 1, (
            f"Operation {operation!r} maps to missing/empty plan {plan_name!r}"
        )


@pytest.mark.parametrize(
    ("message", "operation"),
    [
        ("Generate a diagram of an ESP32 pinout", "image.generate"),
        ("Fetch approved web resource https://example.com", "web.fetch"),
        ("Plan electronics project Blink LED: blink an LED", "electronics.plan"),
        ("Create a bill-of-materials template for 2 components", "electronics.bom_template"),
        ("Plan circuit voltage divider", "electronics.circuit.plan"),
        ("Scaffold ESP32 blink project", "electronics.microcontroller.scaffold"),
        ("Transcribe uploaded voice note note-1", "voice.transcribe"),
        ("Summarize voice transcript note-1", "voice.summary"),
        ("Save selected local voice artifacts", "voice.save_result"),
        ("Record microphone audio clip", "voice.microphone.record"),
        ("Export project demo text files", "project.export_text"),
        ("Read this image", "image.analyze"),
        ("Analyze image artifact report-1", "image.analyze_artifact"),
        ("Execute approved plugin lumira.test", "plugin.execute"),
        ("Send command to device esp32-1", "device.command"),
        ("Collaborate agents on plan", "agent.collaborate"),
        ("Orchestrate multiple models for query", "multi_model.orchestrate"),
        ("Create audio asset beep", "creator.audio"),
        ("Create local media asset", "creator.local_media"),
        ("Create creator artifact", "creator.artifact"),
        ("Run mediator w02 task", "mediator.w02.run"),
    ],
)
def test_declared_non_coding_operation_authorizes_through_full_brain(
    message: str,
    operation: str,
) -> None:
    result = run_through_main_brain(message, metadata={"operation": operation})
    assert result["authorized"] is True, f"{operation} blocked: {result['brain']}"
    trace = result["brain"]["trace"]
    modules = [item["module"] for item in trace]
    assert "verification" in modules
    assert "constraints" in modules
    assert "planner" in modules


@pytest.mark.parametrize(
    ("message", "operation"),
    [
        ("Build an application", "unknown.custom_op"),
        ("Create a new system", "code.generate"),
        ("Build something", None),
    ],
)
def test_unknown_or_coding_operations_still_require_software_stack(
    message: str,
    operation: str | None,
) -> None:
    meta = {"operation": operation} if operation is not None else {}
    result = run_through_main_brain(message, metadata=meta)
    assert result["authorized"] is False
