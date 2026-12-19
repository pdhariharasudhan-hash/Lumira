"""
constraint_module.py

BrainModule implementation for the Constraint Analysis Engine.

This module updates the runtime ConstraintState
inside BrainState.

Ownership:
Handoff 11 - Constraint Analysis
"""

from app.services.brain.brain_module import BrainModule
from app.services.brain.brain_state import BrainState
from app.services.command_parser_service import CommandParserService

from app.services.constraints.constraint_service import (
    ConstraintService,
)


class ConstraintModule(BrainModule):
    """
    Brain module responsible for analyzing
    all constraints affecting execution.
    """

    def __init__(self):

        self.service = ConstraintService()

    @property
    def name(self) -> str:

        return "constraints"

    @property
    def order(self) -> int:

        return 5

    def execute(
        self,
        state: BrainState,
    ) -> BrainState:
        """
        Execute the Constraint Analysis stage.
        """

        parsed = CommandParserService().parse(state.user_input)
        # Research, search and content tasks do not require a programming
        # language/framework. Provider and execution authorization checks
        # remain mandatory and unchanged.
        capability = parsed.get("capability") if parsed.get("success") is True else None
        meta = getattr(getattr(state, "execution_context", None), "metadata", None)
        operation = meta.get("operation") if isinstance(meta, dict) else None
        non_coding_operations = {
            "image.analyze",
            "image.analyze_artifact",
            "plugin.execute",
        }
        state.constraints = self.service.analyze(
            conversation=state.conversation,
            goal=state.goal,
            objective=state.objective,
            context=state.context,
            state=state.constraints,
            requires_software_stack=(
                operation not in non_coding_operations
                and capability not in {"document_generation", "video_generation", "technical_research", "knowledge_retrieval", "comparison", "search",
                    "local_sound_artifact", "local_music_artifact", "local_geometry_artifact", "local_project_export", "local_speech_artifact", "local_voice_turn"}
            ),
        )

        return state