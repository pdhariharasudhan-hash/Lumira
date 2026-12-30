"""Single source of truth for declared non-coding Main Brain route operations.

Each entry maps a route-declared ``metadata["operation"]`` identifier to a
registered bounded plan name and its explicit execution steps.

Security invariant:
- Only explicitly listed operations skip software-stack (language/framework)
  constraints. Unknown operations and software-generation requests continue to
  require full constraint analysis and missing-information gating.
- Inclusion here NEVER bypasses the 10-stage Main Brain pipeline or downstream
  route/service permission, consent, provider-policy, URL-safety, or sandbox
  enforcement.
"""

from __future__ import annotations

OPERATION_TO_PLAN: dict[str, str] = {
    "agent.background": "agent_background",
    "agent.collaborate": "agent_collaboration",
    "business.evaluate": "business_evaluation",
    "business.generate": "business_generation",
    "creator.artifact": "creator_artifact",
    "creator.audio": "creator_audio",
    "creator.local_media": "creator_local_media",
    "creator.video": "video_generation",
    "device.command": "device_command",
    "documentation.generate": "document_generation",
    "electronics.bom_template": "electronics_bom",
    "electronics.circuit.plan": "electronics_circuit_plan",
    "electronics.microcontroller.scaffold": "electronics_microcontroller_scaffold",
    "electronics.plan": "electronics_plan",
    "image.analyze": "image_analysis",
    "image.analyze_artifact": "image_artifact_analysis",
    "image.generate": "generate_image",
    "mediator.w02.run": "mediator_run",
    "multi_model.orchestrate": "multi_model_orchestration",
    "plugin.execute": "plugin_execution",
    "project.export_text": "local_project_export",
    "research.compare": "comparison",
    "voice.activation": "voice_activation",
    "voice.idea_pipeline": "voice_idea_pipeline",
    "voice.idea_pipeline.retry_summary": "voice_summary",
    "voice.microphone.record": "voice_capture",
    "voice.playback": "voice_playback",
    "voice.process": "voice_process",
    "voice.retry_memory": "voice_memory_retry",
    "voice.retry_summary": "voice_summary",
    "voice.save_result": "local_voice_turn",
    "voice.summary": "voice_summary",
    "voice.transcribe": "voice_transcription",
    "voice.upload": "voice_upload",
    "voice.wake_word.start": "voice_wake_word",
    "web.fetch": "web_fetch",
}

OPERATION_PLAN_STEPS: dict[str, list[str]] = {
    "agent_background": ["validate_agent_task", "authorize_provider", "enqueue_background_task"],
    "agent_collaboration": ["validate_collaboration_tasks", "authorize_agents", "dispatch_bounded_batch"],
    "business_evaluation": ["validate_evaluation_request", "score_business_idea"],
    "business_generation": ["validate_business_request", "authorize_provider", "generate_deliverables", "save_artifacts"],
    "creator_artifact": ["validate_creator_request", "authorize_provider", "save_artifact"],
    "creator_audio": ["validate_audio_request", "authorize_provider", "generate_audio", "save_artifact"],
    "creator_local_media": ["validate_local_media_request", "render_local_media", "save_artifact"],
    "device_command": ["validate_device_request", "authorize_device_transport", "dispatch_command"],
    "electronics_bom": ["validate_component_list", "generate_bom_template"],
    "electronics_circuit_plan": ["validate_circuit_request", "generate_circuit_plan"],
    "electronics_microcontroller_scaffold": ["validate_microcontroller_request", "generate_scaffold"],
    "electronics_plan": ["validate_electronics_request", "generate_electronics_plan"],
    "image_analysis": ["validate_image_request", "authorize_provider", "analyze_image"],
    "image_artifact_analysis": ["validate_artifact_request", "authorize_provider", "analyze_image"],
    "mediator_run": ["validate_mediator_request", "execute_bounded_step"],
    "multi_model_orchestration": ["validate_prompt_request", "authorize_providers", "orchestrate_models"],
    "plugin_execution": ["validate_plugin_policy", "authorize_plugin_permissions", "execute_plugin_sandbox"],
    "voice_activation": ["validate_voice_activation", "check_microphone_policy"],
    "voice_idea_pipeline": ["validate_audio_input", "transcribe_audio", "summarize_transcript", "save_artifact"],
    "voice_memory_retry": ["validate_voice_artifact", "save_memory_record"],
    "voice_playback": ["validate_speech_request", "authorize_provider", "synthesize_audio"],
    "voice_process": ["validate_voice_artifact", "process_voice_note", "save_artifact"],
    "voice_summary": ["validate_transcript_artifact", "authorize_provider", "summarize_transcript", "save_artifact"],
    "voice_transcription": ["validate_audio_artifact", "authorize_provider", "transcribe_audio", "save_artifact"],
    "voice_upload": ["validate_audio_upload", "save_artifact"],
    "voice_wake_word": ["validate_wake_word_policy", "check_audio_device"],
    "web_fetch": ["validate_public_url", "fetch_bounded_resource", "validate_content"],
}

NON_CODING_CAPABILITIES: frozenset[str] = frozenset({
    "document_generation",
    "video_generation",
    "technical_research",
    "knowledge_retrieval",
    "comparison",
    "search",
    "local_sound_artifact",
    "local_music_artifact",
    "local_geometry_artifact",
    "local_project_export",
    "local_speech_artifact",
    "local_voice_turn",
})

# CommandParserService capabilities that never produce source code. These are
# planning, business, productivity, research and media intents; they must not
# be blocked by the software-stack (language/framework) missing-information
# gate. Coding-adjacent capabilities (project_generation, project_pipeline,
# project_engineering, debugging, scripts, code_agent, agent_task,
# project_versioning) intentionally still require a stack. continue_project
# is exempt because the active project's recorded stack supplies the context;
# follow-up turns must not re-prompt for language/framework.
NON_CODING_COMMAND_CAPABILITIES: frozenset[str] = NON_CODING_CAPABILITIES | frozenset({
    "activate_feature",
    "activate_mode",
    "business_operations",
    "business_plan",
    "clarify_project",
    "competitive_analysis",
    "content_planning",
    "conversation",
    "continue_project",
    "daily_planning",
    "deactivate_feature",
    "email",
    "feature_status",
    "generate_image",
    "goals",
    "growth_strategy",
    "list_features",
    "market_analysis",
    "marketing_assets",
    "monitoring",
    "notes",
    "notifications",
    "optimization",
    "personal_context",
    "personal_organization",
    "planner_agent",
    "planning",
    "posters",
    "presentations",
    "product_improvement",
    "read_system_prompt",
    "reminders",
    "research_agent",
    "resume_project",
    "revenue_analysis",
    "scheduled_tasks",
    "scheduling",
    "self_upgrade_plan",
    "tasks",
    "thumbnails",
    "user_growth",
    "voice",
    "workflow_automation",
})

REGISTERED_PLAN_NAMES: frozenset[str] = NON_CODING_CAPABILITIES | frozenset(OPERATION_TO_PLAN.values())


def resolve_operation_plan(operation: object) -> str | None:
    """Return the registered plan name for a declared non-coding route operation."""
    if not isinstance(operation, str):
        return None
    return OPERATION_TO_PLAN.get(operation)
