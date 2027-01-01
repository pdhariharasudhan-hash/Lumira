# W02 — Lumira Capability Reconciliation (Source Audit)

Date: 2026-12-01
Repository: E:\\Hari\\personal_ai_core
Audit mode: source inspection; no runtime tests; no production source changes.

## Evidence rules
- SOURCE-INSPECTED: implementation logic was read, not executed.
- STRUCTURAL: filename/router/module presence only.
- METADATA: feature registry flags only; not independent proof.
- NOT VERIFIED: runtime, end-to-end, device/network or UI behavior not exercised.
- GAP: missing, incomplete or insufficient evidence for requirement.

## Capability map (30 approved domains)
| ID | Domain | Source evidence | Assessment |
|---|---|---|---|
| R01 | Main Brain/Core | app/services/brain (factory, registry, pipeline, executor, service); routes/brain.py; app/core/lumira_core.py | SOURCE-INSPECTED. Two entry patterns coexist; authority/usage reconciliation needed. |
| R02 | Conversation | brain state/service, sessions routes/service, assistant route/service | STRUCTURAL + targeted inspection; conversation integration/runtime NOT VERIFIED. |
| R03 | Memory | memory routes/services; Brain memory rehydration and persist flow | SOURCE-INSPECTED partial; integrity and cross-path behavior NOT VERIFIED. |
| R04 | Idea capture | voice_capture, text_ideas, voice_idea_capture, idea_summarization services/routes | STRUCTURAL; voice pipeline end-to-end NOT VERIFIED. |
| R05 | Language support | language route/service, transcript services/providers | STRUCTURAL; Tamil/English/mixed quality and fallback NOT VERIFIED. |
| R06 | Voice | voice routes, providers/startup_registration.py, transcript/playback/wakeword providers | SOURCE-INSPECTED provider registration; complete voice chain NOT VERIFIED. |
| R07 | Project management | project routes, project discovery/writer/continuation, work-items/goals/planner | SOURCE-INSPECTED partial; end-to-end lifecycle NOT VERIFIED. |
| R08 | Coding assistant | code routes/services, provider adapters, project writer | STRUCTURAL; generation quality and workflow NOT VERIFIED. |
| R09 | Autonomous development | autonomous_development loop/service/worker/provider/workspace boundary | SOURCE-INSPECTED structural; execution and change verification NOT VERIFIED. |
| R10 | Safe terminal | project_terminal/execution boundary/security policy | STRUCTURAL; containment/authorization runtime NOT VERIFIED. |
| R11 | Project preview | project_preview route/service and desktop workspace | STRUCTURAL; launch/preview behavior NOT VERIFIED. |
| R12 | Safe link access | web/link routes and web services; security policies | STRUCTURAL; link-fetching defenses NOT VERIFIED. |
| R13 | Research | research capability/comparison/library; web provider | SOURCE-INSPECTED partial; retrieval quality and provider readiness NOT VERIFIED. |
| R14 | Artifact manager | artifact_manager_service: path containment, index, integrity/checksum, archive/restore, recovery | SOURCE-INSPECTED; no artifact runtime tests. |
| R15 | Unified search | unified_search_service.py covers projects, versions, files, docs, artifacts, memory, history, notes, workflows, devices, sessions/conversations | SOURCE-INSPECTED; search integration runtime NOT VERIFIED. |
| R16 | Image generation | image route + openai-compatible image provider registration | STRUCTURAL; provider disabled/configured behavior NOT VERIFIED. |
| R17 | Learning | learning routes/services, outcome and feedback loops | STRUCTURAL; effectiveness and persisted learning NOT VERIFIED. |
| R18 | Goals/tasks | goal service, planner, work items, scheduler/tasks routes | SOURCE-INSPECTED partial. GoalService uses deterministic heuristics; broader goal flow NOT VERIFIED. |
| R19 | Workflow automation | workflows routes, scheduler, work-items, n8n files/bridge | STRUCTURAL; n8n bridge execution and cross-system reliability NOT VERIFIED. |
| R20 | Recovery | workflow_recovery services, Brain retry/resume and checkpoints | SOURCE-INSPECTED partial; recovery runtime NOT VERIFIED. |
| R21 | Desktop app | lumira_desktop/src structure, React/Tauri-related workspace files | STRUCTURAL only; backend bridge and packaged build NOT VERIFIED. |
| R22 | Notepad | notepad route/service, unified search notes | STRUCTURAL; persistence/runtime NOT VERIFIED. |
| R23 | To-do/progress | personal_todos, quick_tasks, goals, work_items, progress/observability routes/services | STRUCTURAL; cross-view consistency NOT VERIFIED. |
| R24 | Offline/hybrid/cloud | ai_mode_service.py explicitly supports offline/hybrid/cloud policy; local/cloud provider startup registration | SOURCE-INSPECTED; provider enforcement across all capability paths NOT VERIFIED. |
| R25 | AI provider support | providers/startup_registration.py and multi_model/startup_registration.py; Ollama and OpenAI-compatible adapters | SOURCE-INSPECTED; configured providers and task routing NOT VERIFIED. |
| R26 | Feature activation | feature_activation_service.py dependency planning/activation; feature registry; capability requirements mapping | SOURCE-INSPECTED; registry consistency and live activation NOT VERIFIED. |
| R27 | Device integration | device ecosystem/gateway/profile/registry, transport provider, authorization and audit | SOURCE-INSPECTED; no physical devices or transport tests. |
| R28 | Electronics/inventor assistant | electronics_assistant/microcontroller routes, inventor/creator services | STRUCTURAL; domain quality and project workflows NOT VERIFIED. |
| R29 | Knowledge library | knowledge_library_service, personal library, document ingestion, search/artifact integration | SOURCE-INSPECTED partial; ingestion and retrieval behavior NOT VERIFIED. |
| R30 | Plugin system | plugin registry, explicit execution policy, source integrity, restrictive runner, Windows Sandbox provider and focused tests | PARTIAL / LIVE BLOCKED: lifecycle and sandbox boundary are repository-tested; actual plugin execution is blocked until Windows Sandbox readiness and an isolated run are independently verified. |

## Source-inspected details
### Main Brain
BrainService flow inspected in relevant sections: context/memory restoration, mode resolution, command record, validation, pipeline execution with execution control/cancellation, completion verification, capability dispatch, persistence/outcome and release. Pipeline factory/registry/executor modules were read. The full BrainService source was not read end-to-end in this pass.

### Dual entry path
LumiraCore contains legacy service-registry-backed planner/builder/execute/code-style methods and Brain-based run/understand paths. Do not refactor until routes/CLI call sites and intended compatibility are mapped.

### Feature activation
FeatureActivationService exposes status/list, dependency plan, activate/deactivate and activate-with-dependencies. CapabilityRouterService has a capability-to-feature requirement map; its full source is large and only bounded/targeted inspection occurred.

### Provider and mode support
Optional provider startup is feature/config gated and uses lazy factories. Multi-model registration supports opt-in Ollama and cloud OpenAI-compatible profiles, without startup network calls in inspected code. AIModeService persists offline/hybrid/cloud policy and cloud_enabled; enforcement across every service/route remains a verification task.

### Plugins
PluginRuntimeService does not import plugin packages or execute manifest-supplied code. It binds trusted in-process handlers, checks approval, permission declarations and grants, and execution policy; rechecks registry state at execution. App startup attempts approved builtin bindings. Runtime binding not exercised.

### Devices
DeviceEcosystemService relies on explicitly registered devices and profiles, heartbeat freshness, granted capability and permissions, and configured transport; its overview explicitly avoids nearby scanning. DeviceGateway has bounded payload, device-type/message validation, authorization/audit mechanisms. Physical commands NOT tested.

### Unified Search
Bounded search covers projects and versions, generated project files, source workspace files, documentation, artifacts, memory, pipeline/feature history, notes, work-items workflows, devices, sessions and conversation summaries. Search limits are encoded. Runtime relevance and coverage NOT VERIFIED.

### Artifact Manager
Inspected portions show artifact metadata/content checks, type/extension validation, binary signatures, bounded sizes, safe path containment, checksum verification, archiving/restoring, retryable deletion tombstones and integrity reports. Audit of the entire service and its runtime NOT completed.

### Desktop
React/TypeScript source tree and files identified, but source bridge/desktop runtime, build, packaging and tests are not independently verified in this pass.

## Integration gaps and audit backlog
1. Resolve and document the authoritative Brain/Core entry path; trace CLI, routes and direct callers before consolidating.
2. Build atomic requirements (sub-requirements) per R01-R30 with dependencies and observable acceptance criteria; this table is only domain-level.
3. Cross-check every route against router_registry and route-to-service call chain; filename existence is not proof.
4. Review security policy boundaries for terminal, web fetch, code execution, autonomy, provider access and device commands; no live tests yet.
5. Verify offline mode actually blocks external calls across all capability routes; verify cloud-enabled transitions and persisted policy.
6. Verify provider registration and routing/readiness for each provider; inspect fallback and credential redaction.
7. Verify feature-registry entries, dependencies and capability mapping; identify stale/orphaned features.
8. Inspect desktop backend API bridge and route usage; identify UI-only/placeholder panels and missing backend support.
9. Inspect knowledge ingestion formats, indexing, retrieval, citation/source provenance and limits.
10. Inspect research/web safeguards, URL restrictions, provenance and provider fallback.
11. Inspect autonomous-development change application, workspace boundaries, approvals, diff safeguards and rollback/recovery.
12. Verify n8n bridge IP allowlist assumptions and connection lifecycle; bridge has not been tested in this audit.
13. Add W02 reconciliation outputs: requirement ID, domain, expected behavior, source references, dependency IDs, status, evidence type, acceptance check, blocker, owner approval. Keep inventory read-only.
14. After review, separate W02 discovery/audit from future implementation workflow; do not allow W02 to mark runtime status VERIFIED without evidence.

## Suggested evidence status values
UNMAPPED | STRUCTURAL | SOURCE_INSPECTED | IMPLEMENTED_UNVERIFIED | VERIFIED | BLOCKED | ACCEPTED

## Completion state
W02 reconciliation remains INCOMPLETE. This report is an evidence-backed source audit draft, not a 30-domain implementation certification. No runtime tests, comprehensive test suite, device/network operations or source-code modifications were performed.


## Baseline checkpoint update
- Atomic acceptance targets: 60 documented in W02_ATOMIC_REQUIREMENTS.md (2 per domain).
- Handoff and Mediator guardrails: W02_MEDIATOR_HANDOFF.md.
- Docker n8n health endpoint: HTTP 200; container reported running.
- Reconciliation view import/execution: PENDING.
- Source/runtime certification: INCOMPLETE; this remains an audit baseline, not a completion certificate.
