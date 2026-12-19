# Lumira Architecture

## Mission

Lumira is a modular AI Operating System designed to:

* Understand goals
* Plan execution
* Generate projects
* Store memory
* Manage workspaces
* Track history
* Execute workflows

---

# Core Layers

## Planner Layer

Purpose:
Convert goals into executable plans.

Services:

* GoalDecomposer
* PlanRegistry
* PlannerService
* PlanExecutor
* PlanExecutorV2
* PlanExecutorV3

Flow:

Goal
→ Intent
→ Plan
→ Execution

---

## Builder Layer

Purpose:
Transform ideas into implementation steps.

Services:

* BuilderService
* ProjectClassifier

Output:

* Objective
* Suggested Steps
* Scope
* Priority

---

## Execution Layer

Purpose:
Determine execution order.

Services:

* ExecuteService
* ExecutionSessionService

Output:

* Task Order
* Current Task
* Expected Output

---

## Code Generation Layer

Purpose:
Generate project code.

Services:

* CodeService
* FeatureDetector
* FieldInference
* TemplateEngine

Output:

* main.py
* requirements.txt
* Generated Project

---

## Memory Layer

Purpose:
Store long-term system data.

Services:

* MemoryService

Stores:

* Memory
* State
* Configuration

---

## Workspace Layer

Purpose:
Organize projects.

Services:

* WorkspaceService
* SnapshotService
* ArtifactCollectionService

Handles:

* Workspaces
* Snapshots
* Collections

---

## History Layer

Purpose:
Track events.

Services:

* EventLoggerService
* ActivityFeedService
* PlannerHistoryService

Tracks:

* Plans
* Events
* Activity

---

## Dashboard Layer

Purpose:
Provide system overview.

Services:

* DashboardService

Displays:

* Recent Events
* Recent Plans
* Active Workspace
* Metrics

---

# Current Status

Foundation Complete

Next Major Milestone:

Agent Architecture


---

# Current application integration map — 2026-12-18

This section supplements the older conceptual layer diagram above with the currently documented runtime entry points. For setup and operational constraints, `README.md` is the user-facing startup reference.

## Runtime topology

- **Backend:** FastAPI application is `app.main:app`; the supported launch path is `run.py`. The root `main.py` is a legacy sample and is not the current application entry point.
- **Desktop:** `lumira_desktop` is a React/Vite workbench packaged through Electron. Electron's main process, API proxy and backend-runtime modules coordinate the desktop lifecycle.
- **Development proxy:** Vite binds to loopback and forwards the desktop API roots to the local FastAPI backend. Keep both services on trusted loopback interfaces; the backend is not a multi-user authenticated LAN service.
- **Conversation authority:** normal command/conversation requests pass through the Main Brain, mode and capability policy before a selected provider is called. Failed/rejected Brain stages must not be treated as successful provider operations.
- **Project generation:** the documented sequence is validate → builder → execution plan → code generation → source validation → versioned save. Incomplete stages stop the pipeline.
- **State and artifacts:** durable memory, sessions, activity, project metadata and artifact indexes are local application data. Runtime stores and private recordings are user data, not source files for commits.
- **Optional providers:** Ollama summarization/vision, faster-whisper transcription, OpenAI-compatible speech/vision/image/transcription adapters and Tavily research are opt-in or separately configured. Their presence in source does not mean the provider is configured or operational.

## Security boundaries

- Backend defaults to a trusted local interface. Do not bind it to a LAN interface without a separately designed authentication boundary.
- Cloud usage and other network-backed modalities must obey the user's explicit provider policy and consent; an installed adapter alone is not authorization.
- Project terminal execution remains fail-closed unless a concrete provider is supplied and its readiness/isolation checks pass.
- Browser/Electron content sandboxing is narrower than OS process isolation. It must not be used as evidence that arbitrary generated code is safe to execute.
- External repository, website, document and model output is untrusted input; it must not override user policy or tool authorization.

## Current integration blockers

- Windows Sandbox currently fails its host-memory gate: 2-GiB guest plus 1-GiB host reserve, with only about 1.16 GiB free at the 2026-12-18 probe.
- Full end-to-end, real-provider, hardware and packaged Windows acceptance remains incomplete; see `LUMIRA_FEATURE_MATRIX.md`, `LUMIRA_TEST_REPORT.md` and `docs/operational_completion_checklist.md`.
