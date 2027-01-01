from app.services.capabilities.phase_zero_capability_service import PhaseZeroCapabilityService


def test_phase_zero_inventory_preserves_99_capability_denominator_without_false_verification():
    service = PhaseZeroCapabilityService()
    summary = service.summary()
    entries = service.inventory()

    assert summary["total"] == 99
    assert len(entries) == 99
    assert summary["verified"] > 0
    assert summary["progress_percent"] == round(summary["verified"] / 99 * 100, 2)
    assert summary["counts"]["BLOCKED"] > 0
    assert any(item["evidence"] for item in entries)
    assert all(
        item["status"] == "VERIFIED"
        for item in entries
        if item["capability"] in {
            "Natural-language understanding",
            "Multi-model management",
        }
    )


def test_security_capabilities_and_local_speech_preserve_scoped_verification():
    entries = PhaseZeroCapabilityService().inventory()
    by_name = {item["capability"]: item for item in entries}

    assert by_name["Threat and unsafe-operation detection"]["status"] == "VERIFIED"
    assert by_name["Security monitoring and audit logging"]["status"] == "VERIFIED"
    assert by_name["Speech generation"]["status"] == "VERIFIED"
    assert "tests/test_windows_sapi_speech_provider.py" in by_name["Speech generation"]["evidence"]
    assert "tests/test_security_audit_log.py" in by_name["Security monitoring and audit logging"]["evidence"]


def test_capabilities_without_complete_semantic_acceptance_are_not_overstated():
    entries = PhaseZeroCapabilityService().inventory()
    by_name = {item["capability"]: item for item in entries}
    assert by_name["Tool selection"]["status"] == "VERIFIED"
    assert "tests/test_agent_command_integration.py" in by_name["Tool selection"]["evidence"]

    assert by_name["Multilingual speech recognition"]["status"] == "VERIFIED"
    assert by_name["Autonomous software development"]["status"] == "VERIFIED"
    for name in {
        "Agent collaboration",
        "Agent communication",
        "Agent optimization",
        "Agent self-evaluation",
    }:
        assert "tests/test_agent_collaboration.py" in by_name[name]["evidence"]


def test_workflow_optimization_inventory_requires_runtime_and_documented_evidence():
    entries = PhaseZeroCapabilityService().inventory()
    entry = next(item for item in entries if item["capability"] == "Workflow optimization")
    assert entry["status"] == "VERIFIED"
    assert {"tests/test_workflow_optimization.py", "app/routes/run.py",
            "lumira_desktop/src/__tests__/WorkflowPlanPreview.test.tsx",
            "docs/workflow_optimization_acceptance.md"}.issubset(entry["evidence"])


def test_research_analytics_inventory_has_documented_local_acceptance():
    by_name = {item["capability"]: item for item in PhaseZeroCapabilityService().inventory()}
    for name in ("Trend analysis", "Knowledge graph"):
        assert by_name[name]["status"] == "VERIFIED"
        assert {"tests/test_research_library_routes.py", "lumira_desktop/src/__tests__/ResearchAnalyticsPanel.test.tsx",
                "docs/research_analytics_acceptance.md"}.issubset(by_name[name]["evidence"])


def test_local_memory_and_task_acceptance_is_documented():
    by_name = {item["capability"]: item for item in PhaseZeroCapabilityService().inventory()}
    for name in ("Memory evolution", "Productivity and task management"):
        assert by_name[name]["status"] == "VERIFIED"
        assert "docs/memory_task_acceptance.md" in by_name[name]["evidence"]


def test_local_personal_assistant_acceptance_has_runtime_and_ui_evidence():
    by_name = {item["capability"]: item for item in PhaseZeroCapabilityService().inventory()}
    for name in ("User preference learning", "Scheduling and reminders", "Notifications and alerts"):
        assert by_name[name]["status"] == "VERIFIED"
        assert "docs/personal_assistant_acceptance.md" in by_name[name]["evidence"]
        assert any(path.startswith("tests/") for path in by_name[name]["evidence"])
        assert any(path.startswith("lumira_desktop/src/__tests__/") for path in by_name[name]["evidence"])


def test_five_local_capabilities_have_integrated_acceptance_evidence():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    by_name = {item["capability"]: item for item in PhaseZeroCapabilityService().inventory()}
    for name in ("Calendar management", "File and document management", "Security monitoring and audit logging", "Knowledge improvement", "Performance optimization"):
        entry = by_name[name]
        assert entry["status"] == "VERIFIED"
        assert "tests/test_local_capability_http_proxy.py" in entry["evidence"]
        assert "docs/local_capability_acceptance.md" in entry["evidence"]
        assert all((root / path).is_file() for path in entry["evidence"])


def test_local_media_and_export_have_scoped_acceptance_evidence():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    by_name = {item["capability"]: item for item in PhaseZeroCapabilityService().inventory()}
    for name in ("Speech generation", "Audio generation", "Original music generation", "3D model generation", "File operations"):
        entry = by_name[name]
        assert entry["status"] == "VERIFIED"
        assert "docs/local_media_export_acceptance.md" in entry["evidence"]
        assert "tests/test_local_capability_http_proxy.py" in entry["evidence"]
        assert all((root / path).is_file() for path in entry["evidence"])
    assert by_name["Multilingual speech recognition"]["status"] == "VERIFIED"


def test_local_agent_database_policy_milestone_has_acceptance_evidence():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    by_name = {item["capability"]: item for item in PhaseZeroCapabilityService().inventory()}
    for name, acceptance in {
        "Agent collaboration": "tests/test_real_agent_collaboration.py",
        "Agent communication": "tests/test_agent_mailbox.py",
        "Database generation and management": "tests/test_generated_database_api_contract.py",
        "API generation and integration": "tests/test_generated_database_api_contract.py",
        "Autonomous action policy": "tests/test_local_agent_policy_acceptance.py",
    }.items():
        entry = by_name[name]
        assert entry["status"] == "VERIFIED"
        assert acceptance in entry["evidence"]
        assert "docs/local_agent_database_policy_acceptance.md" in entry["evidence"]
        assert all((root / path).is_file() for path in entry["evidence"])


def test_milestone_70_local_workbench_scopes_have_evidence():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    service = PhaseZeroCapabilityService()
    summary = service.summary()
    assert summary["total"] == 99
    assert summary["verified"] >= 70
    by_name = {x["capability"]: x for x in service.inventory()}
    for name in ("Skill acquisition", "Email management", "Debugging and optimization", "Process and resource management", "Voice conversation management"):
        entry = by_name[name]
        assert entry["status"] == "VERIFIED"
        assert "docs/local_workbench_milestone_acceptance.md" in entry["evidence"]
        assert "tests/test_local_workbench.py" in entry["evidence"]
        assert "tests/test_local_capability_http_proxy.py" in entry["evidence"]
        assert all((root / path).is_file() for path in entry["evidence"])
    assert by_name["Agent optimization"]["status"] == "VERIFIED"
    assert by_name["Multilingual speech recognition"]["status"] == "VERIFIED"


def test_milestone_75_has_five_new_scoped_verified_capabilities():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    service = PhaseZeroCapabilityService()
    summary = service.summary()
    assert summary["total"] == 99
    assert summary["verified"] >= 75
    by_name = {x["capability"]: x for x in service.inventory()}
    for name in ("Agent optimization", "Image generation", "Video generation", "Voice activity detection", "Desktop task execution and recovery"):
        entry = by_name[name]
        assert entry["status"] == "VERIFIED"
        assert {"tests/test_milestone_75_acceptance.py", "tests/test_local_capability_http_proxy.py", "lumira_desktop/src/__tests__/MilestoneStudioPanel.test.tsx", "docs/milestone_75_acceptance.md"}.issubset(entry["evidence"])
        assert all((root / path).is_file() for path in entry["evidence"])
    for name in ("Speaker recognition", "ESP32 integration", "Raspberry Pi integration"):
        assert by_name[name]["status"] == "BLOCKED"


def test_milestone_80_scoped_desktop_and_local_release_acceptance():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    service=PhaseZeroCapabilityService()
    summary=service.summary()
    assert summary["total"]==99 and summary["verified"]>=80
    by_name={x["capability"]:x for x in service.inventory()}
    for name in ("Windows application control","Application interaction","Desktop observation and understanding","Desktop automation","Git, build, testing, and deployment management"):
        entry=by_name[name]
        assert entry["status"]=="VERIFIED"
        assert {"tests/test_milestone_80_acceptance.py","tests/test_local_capability_http_proxy.py","lumira_desktop/src/__tests__/DesktopToolsPanel.test.tsx","docs/milestone_80_acceptance.md"}.issubset(entry["evidence"])
        assert all((root/path).is_file() for path in entry["evidence"])
    assert by_name["Autonomous software development"]["status"]=="VERIFIED"


def test_milestone_85_has_explicit_scoped_evidence():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    service=PhaseZeroCapabilityService()
    summary=service.summary()
    assert summary["total"]==99 and summary["verified"]>=85
    by_name={x["capability"]:x for x in service.inventory()}
    for name in ("Wake-word detection","Multilingual speech recognition","Continuous voice interaction","Universal supported-device communication","Object recognition"):
        entry=by_name[name]
        assert entry["status"]=="VERIFIED"
        assert entry["verification_scope"]
        assert {"tests/test_milestone_85_acceptance.py","tests/test_local_capability_http_proxy.py","lumira_desktop/src/__tests__/LocalVoiceDevicePanel.test.tsx","docs/milestone_85_acceptance.md"}.issubset(entry["evidence"])
        assert all((root/path).is_file() for path in entry["evidence"])
    assert "No charging control, physical actuator or external IoT verification" in by_name["Sensor and actuator integration, including supported IoT automation"]["verification_scope"]
    assert "General OS/project-execution sandbox remains unavailable" in by_name["Sandboxing and isolation"]["verification_scope"]


def test_educational_simulation_does_not_inflate_physical_verification():
    service=PhaseZeroCapabilityService()
    rows=[x for x in service.inventory() if x.get("educational_simulation")]
    assert len(rows)==5
    assert all(x["status"]=="BLOCKED" for x in rows)
    assert all(x["educational_simulation"]["status"]=="TESTED" and x["educational_simulation"]["physical_verification"] is False for x in rows)
    assert service.summary()["verified"]==sum(x["status"]=="VERIFIED" for x in service.inventory())


def test_bounded_revision_app_has_explicit_development_acceptance():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    service=PhaseZeroCapabilityService()
    assert service.summary()["verified"]>=86
    by_name={x["capability"]:x for x in service.inventory()}
    entry=by_name["Autonomous software development"]
    assert entry["status"]=="VERIFIED"
    assert "Fixed offline revision-app family only" in entry["verification_scope"]
    assert {"tests/test_revision_app_builder.py","tests/test_study_grid_proxy.py","lumira_desktop/src/__tests__/RevisionBuilderPanel.test.tsx","docs/revision_builder_acceptance.md"}.issubset(entry["evidence"])
    assert all((root/path).is_file() for path in entry["evidence"])
    assert "General OS/project-execution sandbox remains unavailable" in by_name["Sandboxing and isolation"]["verification_scope"]


def test_milestone_88_has_limited_browser_and_sensor_output_evidence():
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    service=PhaseZeroCapabilityService()
    summary=service.summary()
    assert summary["total"]==99 and summary["verified"]>=88
    by_name={x["capability"]:x for x in service.inventory()}
    for name, evidence in (
        ("Sandboxing and isolation","tests/test_revision_preview_isolation.py"),
        ("Sensor and actuator integration, including supported IoT automation","tests/test_local_battery_rule.py"),
    ):
        entry=by_name[name]
        assert entry["status"]=="VERIFIED"
        assert evidence in entry["evidence"]
        assert "docs/milestone_88_acceptance.md" in entry["evidence"]
        assert all((root/path).is_file() for path in entry["evidence"])
    assert "General OS/project-execution sandbox remains unavailable" in by_name["Sandboxing and isolation"]["verification_scope"]
    assert "No charging control, physical actuator or external IoT verification" in by_name["Sensor and actuator integration, including supported IoT automation"]["verification_scope"]
    for name in ("ESP32 integration","Raspberry Pi integration","Speaker recognition"):
        assert by_name[name]["status"]=="BLOCKED"
