# Lumira Architecture

**Updated:** 2026-12-19
**Repository:** `E:\Hari\personal_ai_core`
**Branch:** `codex/w02-mediator-next`
**Detailed references:** [`docs/architecture.md`](docs/architecture.md), [`docs/LUMIRA_BUILDER_ROADMAP.md`](docs/LUMIRA_BUILDER_ROADMAP.md), [`docs/windows_sandbox_terminal.md`](docs/windows_sandbox_terminal.md)

## High-Level System Overview

Lumira is a local-first personal AI operating system designed for a single owner (Hari) on a Windows laptop (7.7 GiB physical RAM, local Ollama runtime).

```text
Electron Desktop (lumira_desktop/electron-main.cjs)
  ├── Loopback HTTP Server & API Proxy (127.0.0.1:5000 -> 127.0.0.1:8000)
  ├── React 19 / Vite 8 / TypeScript Workbench (19 code-split chunks)
  ├── Managed Backend Lifecycle (backend-runtime.cjs)
  └── Owned-Only Ollama Lifecycle (ollama-runtime.cjs -> 127.0.0.1:11434)
                │
                ▼
FastAPI Backend (app/main.py — 568 routes, loopback-only default)
  ├── Middleware: local_auth_boundary (Origin allowlist + Bearer/loopback check)
  ├── Authoritative Main Brain (10-stage cognitive pipeline)
  │     conversation → goal → objective → context → constraints →
  │     reasoning → decision → planner → prediction → verification
  │     (REJECT stops execution; BrainState tracks stage & readiness)
  ├── Execution Pipeline: VALIDATE → BUILDER → EXECUTE → CODE → MEMORY → LEARN
  ├── Unified Resource & Worker Gate (local_execution_gate.py)
  │     Shared RAM-aware admission & fail-closed quarantine for
  │     AgentManager and WorkflowEngine
  ├── Persistence: AtomicJsonStore (strict JSON, duplicate-key & NaN rejection)
  │     + SQLite WAL journal (LocalDevelopmentStateStore)
  ├── Isolation Boundaries
  │     ├── WindowsSandboxProvider (fail-closed; requires >= 3 GiB free RAM)
  │     ├── LocalGitCheckpointService (dedicated lumira/local-dev-* worktree)
  │     └── PluginRegistryService (approval + permission grants + sandbox-only)
  └── Provider Adapters (opt-in, mode-gated: offline / hybrid / cloud)
        ├── Ollama (qwen2.5-coder:3b, moondream:latest)
        ├── optional llama.cpp local chat provider
        ├── faster-whisper (local CPU int8 transcription)
        ├── Windows SAPI (local English speech synthesis)
        ├── python-docx / openpyxl / python-pptx (optional Office generation)
        └── optional OpenAI-compatible & Tavily remote adapters
```

## Key Subsystems

| Layer | Primary Paths | Verified Responsibility |
|---|---|---|
| FastAPI Entry & Auth | `app/main.py`, `app/router_registry.py` | 568 registered routes, provider startup registration, loopback/Bearer auth, untrusted `Origin` HTTP 403 guard (except `/health`). |
| Main Brain Authority | `app/services/brain/brain_authority.py`, `brain_service.py` | Central authorization gate; `ConstraintModule`, `PlannerModule`, `PlannerService`, `PlanRegistry` govern software-stack vs declared non-coding operations. |
| Agents & Workflows | `app/agents/agent_manager.py`, `app/agents/workflow_engine.py`, `app/services/resources/local_execution_gate.py` | Process-isolated worker execution with sanitized exceptions, terminate/kill escalation, exit confirmation, cancellation races, shared RAM-aware admission, and fail-closed quarantine. |
| Autonomous Development | `app/services/autonomous_development/` | Backlog planner, `FeatureMatrixQueueSeeder`, detached local worker (`LocalDevelopmentStateStore`), dedicated Git worktree checkpoints (`LocalGitCheckpointService`), strict OS-sandbox-only gate. |
| Memory & Artifacts | `app/services/memory/`, `app/services/artifacts/`, `app/services/persistence/atomic_json_store.py` | Atomic persistent stores, strict JSON validation, SHA-256 content integrity, 155 active local artifacts indexed with pending-mirror reconciliation. |
| Plugins | `app/services/plugins/plugin_registry_service.py`, `app/routes/plugins.py` | Manifest validation, approval states, per-permission grants, audit trail, Brain-gated sandbox-only execution. |
| Voice & Multimodal | `app/services/voice/`, `app/services/image/`, `app/services/providers/` | `faster-whisper`, Windows SAPI, local voice/image previews, `ImageUnderstandingService` (Brain-authorized `image.analyze` / `image.analyze_artifact`), `ImageGenerationService`. |
| Research, Docs & Web | `app/agents/research_agent.py`, `app/routes/web.py`, `app/services/documents/` | Research library analytics/graph, `DocumentGenerationService` (DOCX/XLSX/PPTX), Brain-gated web fetch. |
| Desktop Application | `lumira_desktop/` | Electron 42.5.1 shell, React 19 + Vite 8 + Tailwind 4 + Zustand 5 UI, Game Studio (Tideway), Autonomous Development panel, Provider Diagnostics, Multimodal previews. |

## Security & Control Principles

- Default AI mode is `offline` (`cloud_enabled: false`, `network_allowed: false`).
- Untrusted browser `Origin` headers receive HTTP `403` on all API routes except `/health`.
- Consequential operations require Main Brain authorization (`ready_for_execution == True`).
- Arbitrary project/plugin code execution fails closed when the Windows Sandbox is unavailable (currently blocked below 3 GiB free physical RAM).
- `LocalGitCheckpointService` excludes `memory/`, `data/`, `artifacts/`, `generated/`, `.env*`, and credential files from isolated worker checkpoints.
- Pre-existing runtime JSON stores remain local and untracked in source commits.
