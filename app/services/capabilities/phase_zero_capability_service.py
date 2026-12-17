from __future__ import annotations

from typing import Any


_SYSTEMS = (
    ("Main Brain", ("Natural-language understanding", "Goal understanding", "Autonomous decision-making", "Intelligent orchestration", "Complex problem-solving", "Self-evaluation")),
    ("Intelligence Engine", ("Multi-model management", "Provider management", "Context optimization", "Intelligent model routing", "Tool selection", "Structured reasoning and output")),
    ("Memory Engine", ("Episodic memory", "Semantic memory", "Personal knowledge memory", "Long-term memory", "Memory prioritization", "Memory consolidation", "Memory evolution")),
    ("Voice Intelligence", ("Wake-word detection", "Continuous voice interaction", "Voice activity detection", "Multilingual speech recognition", "Speech generation", "Speaker recognition", "Voice conversation management")),
    ("Autonomous Agent Engine", ("Specialized agent creation", "Dynamic agent allocation", "Agent collaboration", "Agent communication", "Agent optimization", "Agent self-evaluation")),
    ("Workflow Engine", ("Dynamic task decomposition", "Workflow scheduling", "Dependency management", "Conditional execution", "Long-running workflow management", "Workflow optimization")),
    ("Research Engine", ("Deep research", "Multi-source investigation", "Evidence verification", "Information extraction", "Trend analysis", "Knowledge graph")),
    ("Creation Studio", ("Image generation", "Video generation", "Audio generation", "Original music generation", "Diagram generation", "Blueprint and schematic generation", "3D model generation", "Presentation and document generation")),
    ("Development Studio", ("Autonomous software development", "Code generation", "Application generation", "Website generation", "Database generation and management", "API generation and integration", "Debugging and optimization", "Git, build, testing, and deployment management")),
    ("Learning Engine", ("Experience-based learning", "Adaptive workflow improvement", "User preference learning", "Performance optimization", "Skill acquisition", "Knowledge improvement")),
    ("Personal Assistant", ("Calendar management", "Email management", "Scheduling and reminders", "Personal finance assistance", "File and document management", "Notifications and alerts", "Productivity and task management")),
    ("Desktop Intelligence", ("Windows application control", "Desktop automation", "Application interaction", "File operations", "Process and resource management", "Desktop observation and understanding", "Desktop task execution and recovery")),
    ("Security Intelligence", ("Permission management", "Autonomous action policy", "Sandboxing and isolation", "Secrets and credential protection", "Threat and unsafe-operation detection", "Security monitoring and audit logging")),
    ("Device Intelligence", ("Universal supported-device communication", "ESP32 integration", "Raspberry Pi integration", "Sensor and actuator integration, including supported IoT automation")),
    ("Robotics Intelligence", ("Robot vision", "Object recognition", "Environmental perception", "Navigation", "Obstacle avoidance", "Motion planning", "Robotic arm control", "Object manipulation", "Multi-robot coordination")),
)

_BLOCKED = {
    "Wake-word detection", "Continuous voice interaction", "Voice activity detection",
    "Speech generation", "Speaker recognition", "Video generation", "Audio generation",
    "Original music generation", "3D model generation", "Calendar management",
    "Email management", "Windows application control", "Desktop automation",
    "Application interaction", "Desktop observation and understanding",
    "ESP32 integration", "Raspberry Pi integration", "Robot vision", "Object recognition",
    "Environmental perception", "Navigation", "Obstacle avoidance", "Motion planning",
    "Robotic arm control", "Object manipulation", "Multi-robot coordination",
}

_NOT_STARTED = {
    "Knowledge graph", "Trend analysis", "Personal finance assistance",
    "Speaker recognition", "Threat and unsafe-operation detection",
}

_MAIN_BRAIN_EVIDENCE = {
    "Natural-language understanding": (
        "TESTED",
        ["tests/test_pipeline.py", "tests/test_validation.py"],
    ),
    "Goal understanding": (
        "TESTED",
        ["tests/test_pipeline.py", "app/services/goals/goal_module.py"],
    ),
    "Autonomous decision-making": (
        "TESTED",
        ["tests/test_verification_service.py", "tests/test_brain_execution_coordinator.py"],
    ),
    "Intelligent orchestration": (
        "TESTED",
        ["tests/test_brain_execution_coordinator.py", "app/services/brain/brain_service.py"],
    ),
}

_MILESTONE_EVIDENCE = {
    "Natural-language understanding": ("VERIFIED", ["tests/test_pipeline.py", "tests/test_validation.py"]),
    "Goal understanding": ("VERIFIED", ["tests/test_pipeline.py", "tests/test_memory_lifecycle.py"]),
    "Autonomous decision-making": ("VERIFIED", ["tests/test_verification_service.py", "tests/test_brain_execution_coordinator.py"]),
    "Intelligent orchestration": ("VERIFIED", ["tests/test_brain_execution_coordinator.py", "tests/test_brain_agent_orchestrator.py"]),
    "Multi-model management": ("VERIFIED", ["tests/test_multi_model_orchestrator.py"]),
    "Provider management": ("VERIFIED", ["tests/test_multi_model_orchestrator.py", "tests/test_provider_boundaries.py"]),
    "Context optimization": ("VERIFIED", ["tests/test_pipeline.py", "tests/test_intelligence_routes.py"]),
    "Intelligent model routing": ("VERIFIED", ["tests/test_multi_model_orchestrator.py"]),
    "Structured reasoning and output": ("VERIFIED", ["tests/test_pipeline.py", "tests/test_intelligence_batch.py"]),
    "Episodic memory": ("VERIFIED", ["tests/test_memory_lifecycle.py"]),
    "Semantic memory": ("VERIFIED", ["tests/test_memory_lifecycle.py"]),
    "Personal knowledge memory": ("VERIFIED", ["tests/test_memory_lifecycle.py"]),
    "Long-term memory": ("VERIFIED", ["tests/test_memory_lifecycle.py", "tests/test_validation.py"]),
    "Memory prioritization": ("VERIFIED", ["tests/test_memory_lifecycle.py"]),
    "Memory consolidation": ("VERIFIED", ["tests/test_memory_lifecycle.py"]),
    'Wake-word detection': ('VERIFIED', ['tests/test_milestone_85_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalVoiceDevicePanel.test.tsx', 'docs/milestone_85_acceptance.md', 'app/routes/local_voice_device.py', 'app/services/voice/offline_voice_session_service.py']),
    'Multilingual speech recognition': ('VERIFIED', ['tests/test_milestone_85_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalVoiceDevicePanel.test.tsx', 'docs/milestone_85_acceptance.md', 'app/routes/local_voice_device.py', 'app/services/voice/offline_voice_session_service.py', 'tests/test_voice_interactions.py']),
    'Continuous voice interaction': ('VERIFIED', ['tests/test_milestone_85_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalVoiceDevicePanel.test.tsx', 'docs/milestone_85_acceptance.md', 'app/routes/local_voice_device.py', 'app/services/voice/offline_voice_session_service.py']),
    'Universal supported-device communication': ('VERIFIED', ['tests/test_milestone_85_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalVoiceDevicePanel.test.tsx', 'docs/milestone_85_acceptance.md', 'app/routes/local_voice_device.py', 'app/services/devices/laptop_bridge_service.py', 'tests/test_local_http_device_transport.py']),
    'Object recognition': ('VERIFIED', ['tests/test_milestone_85_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalVoiceDevicePanel.test.tsx', 'docs/milestone_85_acceptance.md', 'app/routes/local_voice_device.py', 'app/services/image/educational_shape_recognition_service.py', 'tests/test_educational_shape_recognition.py']),
    'Video generation': ('VERIFIED', ['tests/test_milestone_75_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/MilestoneStudioPanel.test.tsx', 'docs/milestone_75_acceptance.md', 'app/services/creator/visual_studio_service.py']),
    'Voice activity detection': ('VERIFIED', ['tests/test_milestone_75_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/MilestoneStudioPanel.test.tsx', 'docs/milestone_75_acceptance.md', 'app/services/voice/voice_activity_service.py']),
    'Desktop task execution and recovery': ('VERIFIED', ['tests/test_milestone_75_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/MilestoneStudioPanel.test.tsx', 'docs/milestone_75_acceptance.md', 'app/services/personal/diagnostic_recovery_service.py', 'app/services/personal/local_workbench_service.py']),
    "Speech generation": ("VERIFIED", ["tests/test_windows_sapi_speech_provider.py", "tests/test_local_media_export_acceptance.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/LocalMediaPanel.test.tsx", "docs/local_media_export_acceptance.md"]),
    "Audio generation": ("VERIFIED", ["app/services/creator/local_media_service.py", "tests/test_local_media_export_acceptance.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/LocalMediaPanel.test.tsx", "docs/local_media_export_acceptance.md"]),
    "Original music generation": ("VERIFIED", ["app/services/creator/local_media_service.py", "tests/test_local_media_export_acceptance.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/LocalMediaPanel.test.tsx", "docs/local_media_export_acceptance.md"]),
    "3D model generation": ("VERIFIED", ["app/services/creator/local_media_service.py", "tests/test_local_media_export_acceptance.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/LocalMediaPanel.test.tsx", "docs/local_media_export_acceptance.md"]),
    "File operations": ("VERIFIED", ["app/services/projects/project_export_service.py", "tests/test_local_media_export_acceptance.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/ProjectExportPanel.test.tsx", "docs/local_media_export_acceptance.md"]),
    'Voice conversation management': ('VERIFIED', ['tests/test_local_workbench.py', 'tests/test_local_operations_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalWorkbenchPanel.test.tsx', 'app/services/personal/local_workbench_service.py', 'docs/local_workbench_milestone_acceptance.md', 'tests/test_voice_interactions.py', 'app/services/sessions/session_manager_service.py', 'app/routes/voice_capture.py']),
    "Specialized agent creation": ("VERIFIED", ["tests/test_agents.py"]),
    "Dynamic agent allocation": ("VERIFIED", ["tests/test_agents.py", "tests/test_brain_agent_orchestrator.py"]),
    "Dynamic task decomposition": ("VERIFIED", ["tests/test_workflow_agent_execution.py", "tests/test_pipeline.py"]),
    "Workflow scheduling": ("VERIFIED", ["tests/test_modes_workflows.py", "tests/test_workflow_agent_execution.py"]),
    "Dependency management": ("VERIFIED", ["tests/test_modes_workflows.py", "tests/test_workflow_insights.py"]),
    "Conditional execution": ("VERIFIED", ["tests/test_workflow_agent_execution.py"]),
    "Long-running workflow management": ("VERIFIED", ["tests/test_run_recovery.py", "tests/test_workflow_recovery_intelligence.py"]),
    "Deep research": ("VERIFIED", ["tests/test_research.py"]),
    "Multi-source investigation": ("VERIFIED", ["tests/test_research.py", "tests/test_research_library_service.py"]),
    "Evidence verification": ("VERIFIED", ["tests/test_research.py"]),
    "Information extraction": ("VERIFIED", ["tests/test_research.py"]),
    "Image generation": ("VERIFIED", ['tests/test_milestone_75_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/MilestoneStudioPanel.test.tsx', 'docs/milestone_75_acceptance.md', 'tests/test_generator_artifacts.py', 'tests/test_image_generation_resource_budget.py', 'app/services/creator/visual_studio_service.py']),
    "Diagram generation": ("VERIFIED", ["tests/test_modes_workflows.py", "tests/test_generator_artifacts.py"]),
    "Blueprint and schematic generation": ("VERIFIED", ["tests/test_modes_workflows.py", "tests/test_generator_artifacts.py"]),
    "Presentation and document generation": ("VERIFIED", ["tests/test_modes_workflows.py", "tests/test_generator_artifacts.py"]),
    "Autonomous software development": ("VERIFIED", ["tests/test_revision_app_builder.py", "tests/test_study_grid_proxy.py", "lumira_desktop/src/__tests__/RevisionBuilderPanel.test.tsx", "app/services/desktop/revision_app_builder.py", "app/routes/revision_builder.py", "docs/revision_builder_acceptance.md", "tests/test_autonomous_development.py", "tests/test_development_backlog.py"]),
    "Database generation and management": ("VERIFIED", ["tests/test_generated_database_api_contract.py", "tests/test_generation.py", "app/services/code/code_service.py", "generated_templates/sqlite.json", "docs/local_agent_database_policy_acceptance.md"]),
    "API generation and integration": ("VERIFIED", ["tests/test_generated_database_api_contract.py", "tests/test_generation.py", "app/routes/code.py", "app/services/code/code_service.py", "docs/local_agent_database_policy_acceptance.md"]),
    "Autonomous action policy": ("VERIFIED", ["tests/test_local_agent_policy_acceptance.py", "tests/test_autonomy_permissions.py", "tests/test_permission_safety.py", "tests/test_brain_execution_coordinator.py", "tests/test_workflow_agent_execution.py", "app/routes/workflows.py", "app/services/brain/brain_execution_coordinator.py", "docs/local_agent_database_policy_acceptance.md"]),
    "Code generation": ("VERIFIED", ["tests/test_generation.py", "tests/test_project_pipeline_capability.py"]),
    "Application generation": ("VERIFIED", ["tests/test_generation.py"]),
    "Website generation": ("VERIFIED", ["tests/test_generation.py"]),
    "Automated debugging and optimization": ("VERIFIED", ["tests/test_autonomous_development.py"]),
    'Windows application control': ('VERIFIED', ['tests/test_milestone_80_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx', 'docs/milestone_80_acceptance.md', 'app/routes/desktop_tools.py', 'app/services/desktop/companion_service.py', 'app/services/desktop/companion_worker.py']),
    'Application interaction': ('VERIFIED', ['tests/test_milestone_80_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx', 'docs/milestone_80_acceptance.md', 'app/routes/desktop_tools.py', 'app/services/desktop/companion_service.py', 'app/services/desktop/companion_worker.py']),
    'Desktop observation and understanding': ('VERIFIED', ['tests/test_milestone_80_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx', 'docs/milestone_80_acceptance.md', 'app/routes/desktop_tools.py', 'app/services/desktop/companion_service.py', 'app/services/desktop/companion_worker.py']),
    'Desktop automation': ('VERIFIED', ['tests/test_milestone_80_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx', 'docs/milestone_80_acceptance.md', 'app/routes/desktop_tools.py', 'app/services/desktop/companion_service.py']),
    'Git, build, testing, and deployment management': ('VERIFIED', ['tests/test_milestone_80_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx', 'docs/milestone_80_acceptance.md', 'app/routes/desktop_tools.py', 'app/services/desktop/local_release_service.py', 'tests/test_autonomous_development.py', 'tests/test_development_backlog.py']),
    "Experience-based learning": ("VERIFIED", ["tests/test_memory_lifecycle.py", "tests/test_outcome_learning_features.py"]),
    "Adaptive workflow improvement": ("VERIFIED", ["tests/test_outcome_learning_features.py", "tests/test_intelligence_batch.py"]),
    # Local user-confirmed task preference reuse; no implicit inference.
    "User preference learning": ("VERIFIED", ["tests/test_preference_task_integration.py", "app/services/personal/preference_profile_service.py", "lumira_desktop/src/__tests__/PersonalTodoPanel.test.tsx", "docs/personal_assistant_acceptance.md"]),
    "Scheduling and reminders": ("VERIFIED", ["tests/test_reminder_notification_lifecycle.py", "app/services/reminders/reminder_service.py", "lumira_desktop/src/__tests__/ReminderInboxPanel.test.tsx", "docs/personal_assistant_acceptance.md"]),
    "Notifications and alerts": ("VERIFIED", ["tests/test_reminder_notification_lifecycle.py", "app/services/notifications/notification_service.py", "lumira_desktop/src/__tests__/ReminderInboxPanel.test.tsx", "docs/personal_assistant_acceptance.md"]),
    "Performance optimization": ("VERIFIED", ["tests/test_resource_optimization_acceptance.py", "tests/test_local_capability_http_proxy.py", "app/services/resources/local_inference_gate.py", "lumira_desktop/src/__tests__/ResourceOptimizationPanel.test.tsx", "docs/local_capability_acceptance.md"]),
    "Calendar management": ("VERIFIED", ["tests/test_calendar_service.py", "tests/test_local_capability_integration.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/CalendarPanel.test.tsx", "docs/local_capability_acceptance.md"]),
    "File and document management": ("VERIFIED", ["tests/test_personal_document_management.py", "tests/test_local_capability_integration.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/DocumentLibraryPanel.test.tsx", "docs/local_capability_acceptance.md"]),
    # Verified scope: saved local research activity and explicit metadata links.
    "Trend analysis": ("VERIFIED", ["tests/test_research_library_service.py", "tests/test_research_library_routes.py", "app/routes/research_library.py", "lumira_desktop/src/__tests__/ResearchAnalyticsPanel.test.tsx", "docs/research_analytics_acceptance.md"]),
    "Knowledge graph": ("VERIFIED", ["tests/test_research_library_service.py", "tests/test_research_library_routes.py", "app/routes/research_library.py", "lumira_desktop/src/__tests__/ResearchAnalyticsPanel.test.tsx", "docs/research_analytics_acceptance.md"]),
    "Memory evolution": ("VERIFIED", ["tests/test_memory_lifecycle.py", "app/routes/memory.py", "lumira_desktop/src/__tests__/MemoryCorrectionForm.test.tsx", "docs/memory_task_acceptance.md"]),
    "Productivity and task management": ("VERIFIED", ["tests/test_personal_todo_service.py", "app/routes/personal_todos.py", "lumira_desktop/src/__tests__/PersonalTodoPanel.test.tsx", "docs/memory_task_acceptance.md"]),
    "Agent collaboration": ("VERIFIED", ["tests/test_agent_collaboration.py", "tests/test_real_agent_collaboration.py", "tests/test_agents.py", "app/routes/agents.py", "app/agents/agent_collaboration_service.py", "lumira_desktop/src/__tests__/AgentCollaborationPanel.test.tsx", "docs/local_agent_database_policy_acceptance.md"]),
    "Agent communication": ("VERIFIED", ["tests/test_agent_collaboration.py", "tests/test_agent_mailbox.py", "tests/test_real_agent_collaboration.py", "tests/test_local_capability_http_proxy.py", "app/agents/agent_mailbox_service.py", "lumira_desktop/src/__tests__/AgentMailboxPanel.test.tsx", "docs/local_agent_database_policy_acceptance.md"]),
    "Agent self-evaluation": ("VERIFIED", [
        "tests/test_agent_collaboration.py", "tests/test_agent_outcome_review.py",
        "tests/test_local_capability_http_proxy.py", "app/agents/agent_outcome_review_service.py",
        "lumira_desktop/src/__tests__/AgentRuntimeReviewPanel.test.tsx", "docs/local_budget_security_review_acceptance.md",
    ]),
    "Tool selection": (
        "VERIFIED",
        [
            "tests/test_tool_selection.py",
            "tests/test_brain_agent_orchestrator.py",
            "tests/test_agent_command_integration.py",
            "tests/test_agents.py",
            "app/agents/agent_manager.py",
            "app/services/multi_model/multi_model_orchestrator.py",
        ],
    ),
    "Workflow optimization": ("VERIFIED", [
        "tests/test_workflow_optimization.py", "app/agents/workflow_engine.py",
        "app/routes/run.py", "lumira_desktop/src/__tests__/WorkflowPlanPreview.test.tsx",
        "docs/workflow_optimization_acceptance.md",
    ]),
    "Complex problem-solving": ("VERIFIED", ["tests/test_brain_execution_coordinator.py", "tests/test_workflow_agent_execution.py"]),
    "Self-evaluation": ("VERIFIED", ["tests/test_pipeline.py", "tests/test_brain_execution_control.py"]),
    "Agent optimization": ("VERIFIED", ['tests/test_milestone_75_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/MilestoneStudioPanel.test.tsx', 'docs/milestone_75_acceptance.md', 'tests/test_agent_collaboration.py', 'app/routes/agents.py', 'app/agents/agent_collaboration_service.py', 'app/routes/local_operations.py', 'app/services/personal/local_operations_service.py']),
    'Skill acquisition': ('VERIFIED', ['tests/test_local_workbench.py', 'tests/test_local_operations_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalWorkbenchPanel.test.tsx', 'app/services/personal/local_workbench_service.py', 'docs/local_workbench_milestone_acceptance.md', 'tests/test_learning_evolution.py', 'app/services/learning/learning_evolution_service.py']),
    'Email management': ('VERIFIED', ['tests/test_local_workbench.py', 'tests/test_local_operations_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalWorkbenchPanel.test.tsx', 'app/services/personal/local_workbench_service.py', 'docs/local_workbench_milestone_acceptance.md']),
    'Debugging and optimization': ('VERIFIED', ['tests/test_local_workbench.py', 'tests/test_local_operations_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalWorkbenchPanel.test.tsx', 'app/services/personal/local_workbench_service.py', 'docs/local_workbench_milestone_acceptance.md']),
    'Process and resource management': ('VERIFIED', ['tests/test_local_workbench.py', 'tests/test_local_operations_acceptance.py', 'tests/test_local_capability_http_proxy.py', 'lumira_desktop/src/__tests__/LocalWorkbenchPanel.test.tsx', 'app/services/personal/local_workbench_service.py', 'docs/local_workbench_milestone_acceptance.md', 'app/services/resources/local_inference_gate.py', 'tests/test_resource_optimization_acceptance.py']),
    "Knowledge improvement": ("VERIFIED", ["tests/test_reviewed_knowledge.py", "tests/test_local_capability_integration.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/ReviewedKnowledge.test.tsx", "docs/local_capability_acceptance.md"]),
    "Personal finance assistance": ("VERIFIED", [
        "tests/test_personal_budget.py", "tests/test_local_capability_http_proxy.py",
        "lumira_desktop/src/__tests__/BudgetPanel.test.tsx", "docs/local_budget_security_review_acceptance.md",
    ]),
    "Permission management": ("VERIFIED", [
        "tests/test_autonomy_permissions.py", "tests/test_local_capability_http_proxy.py",
        "lumira_desktop/src/__tests__/PermissionSafetyPanel.test.tsx", "docs/local_budget_security_review_acceptance.md",
    ]),
    "Secrets and credential protection": ("VERIFIED", [
        "tests/test_local_secret_protection.py", "tests/test_local_auth_boundary.py",
        "app/services/auth/local_auth_service.py", "docs/local_budget_security_review_acceptance.md",
    ]),
    "Threat and unsafe-operation detection": ("VERIFIED", [
        "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/SecurityAuditPanel.test.tsx",
        "docs/local_budget_security_review_acceptance.md",
        "tests/test_unsafe_operation_detection.py",
        "tests/test_brain_execution_coordinator.py",
        "app/services/brain/brain_execution_coordinator.py",
        "app/routes/security.py",
    ]),
    "Security monitoring and audit logging": ("VERIFIED", [
        "tests/test_security_audit_log.py",
        "app/services/security/security_audit_log_service.py",
        "app/routes/security.py",
        "tests/test_local_capability_integration.py",
        "tests/test_local_capability_http_proxy.py",
        "lumira_desktop/src/__tests__/SecurityAuditPanel.test.tsx",
        "docs/local_capability_acceptance.md",
    ]),
}


_VERIFICATION_SCOPES = {'Wake-word detection': 'Explicitly uploaded English WAV greeting only; no live microphone or command activation.', 'Multilingual speech recognition': 'Cached local CPU tiny model; English and Spanish acceptance only.', 'Continuous voice interaction': 'Consecutive selected-recording turns with contextual reply; no live streaming.', 'Universal supported-device communication': 'Authenticated same-host laptop telemetry exchange; no external hardware validation.', 'Object recognition': 'Basic filled educational geometric shapes on selected PNG; no general vision or tracking.'}


_EDUCATIONAL_SIMULATION_SCOPES = {'Environmental perception': 'Inspection of explicitly entered board cells only.', 'Navigation': 'Shortest route through an abstract puzzle board.', 'Obstacle avoidance': 'Avoidance of blocked cells in a fictional board.', 'Motion planning': 'Bounded discrete move sequence in a board game.', 'Multi-robot coordination': 'Two fictional tokens with shared-cell and swap checks.'}


_VERIFICATION_SCOPES["Autonomous software development"] = "Fixed offline revision-app family only: structured requirements, generated trusted layout, validation and bounded automatic revision. No arbitrary repository changes or sandbox execution."


_MILESTONE_EVIDENCE.update({'Sandboxing and isolation': ('VERIFIED', ['tests/test_revision_preview_isolation.py', 'tests/test_revision_app_builder.py', 'lumira_desktop/revision-browser-probe.cjs', 'lumira_desktop/src/__tests__/RevisionBuilderPanel.test.tsx', 'app/routes/revision_builder.py', 'app/services/desktop/revision_app_builder.py', 'docs/milestone_88_acceptance.md']), 'Sensor and actuator integration, including supported IoT automation': ('VERIFIED', ['tests/test_local_battery_rule.py', 'tests/test_study_grid_proxy.py', 'lumira_desktop/study-grid-http-probe.cjs', 'lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx', 'app/services/devices/local_battery_rule.py', 'app/services/desktop/companion_worker.py', 'app/routes/desktop_tools.py', 'docs/milestone_88_acceptance.md'])})
_VERIFICATION_SCOPES.update({'Sandboxing and isolation': 'Browser-level isolation of trusted generated revision previews only; native Electron sandbox and opaque iframe acceptance. General OS/project-execution sandbox remains unavailable.', 'Sensor and actuator integration, including supported IoT automation': 'Real Windows laptop battery telemetry to a confirmed, visible owned software indicator only. No charging control, physical actuator or external IoT verification.'})


class PhaseZeroCapabilityService:
    """Expose the 99-capability inventory without overstating verification."""

    def inventory(self) -> list[dict[str, Any]]:
        entries = []
        for system_index, (system, capabilities) in enumerate(_SYSTEMS, start=1):
            for capability_index, name in enumerate(capabilities, start=1):
                evidence_status = _MILESTONE_EVIDENCE.get(name) or _MAIN_BRAIN_EVIDENCE.get(name)
                status = (
                    evidence_status[0]
                    if evidence_status
                    else "BLOCKED" if name in _BLOCKED
                    else "NOT_STARTED" if name in _NOT_STARTED
                    else "IN_PROGRESS"
                )
                evidence = list(evidence_status[1]) if evidence_status else []
                blocker = (
                    "Requires hardware, live provider, packaging, or OS-level acceptance."
                    if status == "BLOCKED"
                    else "Implementation and focused acceptance evidence remain incomplete."
                    if status == "IN_PROGRESS"
                    else "No implementation evidence recorded."
                    if status == "NOT_STARTED"
                    else None
                )
                entries.append({
                    "id": f"system-{system_index:02d}.capability-{capability_index:02d}",
                    "system": system,
                    "capability": name,
                    "status": status,
                    "evidence": evidence,
                    "blocker": blocker,
                    **({"verification_scope": _VERIFICATION_SCOPES[name]} if name in _VERIFICATION_SCOPES else {}),
                    **({"educational_simulation": {"status": "TESTED", "scope": _EDUCATIONAL_SIMULATION_SCOPES[name], "evidence": ["tests/test_study_grid.py", "tests/test_study_grid_proxy.py", "lumira_desktop/src/__tests__/StudyGridPanel.test.tsx", "docs/study_grid_acceptance.md"], "physical_verification": False}} if name in _EDUCATIONAL_SIMULATION_SCOPES else {}),
                })
        return entries

    def summary(self) -> dict[str, Any]:
        entries = self.inventory()
        counts = {status: sum(item["status"] == status for item in entries) for status in ("VERIFIED", "TESTED", "IMPLEMENTED", "IN_PROGRESS", "NOT_STARTED", "BLOCKED")}
        return {
            "success": True,
            "total": len(entries),
            "verified": counts["VERIFIED"],
            "counts": counts,
            "progress_percent": round(counts["VERIFIED"] / len(entries) * 100, 2),
            "systems": [
                {"system": system, "total": len(capabilities), "verified": sum(item["status"] == "VERIFIED" for item in entries if item["system"] == system)}
                for system, capabilities in _SYSTEMS
            ],
        }
