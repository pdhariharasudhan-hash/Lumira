# W02 Source Reconciliation — Working Notes

Date: 2026-12-01
Scope: structural/source inspection only; no runtime tests performed.

## Evidence inspected
- app/main.py: FastAPI app startup/lifespan, provider registrations, managed scheduled worker, plugin runtime binding, background task recovery, local auth middleware, response annotation, static mount, router registration.
- app/router_registry.py: central imports and ROUTERS list; registration loop checks duplicate router identity and includes each configured router.
- app/core/lumira_core.py: plan/build/execute/generate/run/status/context entry methods. understand() and run() route through BrainService. Legacy direct service registry paths coexist.
- app/core/service_registry.py: default seven service registrations (planner, builder, execute, code, memory, workspace, dashboard), lock, custom injection and register/get/list methods.
- app/services/brain/brain_factory.py: assembles BrainRegistry, BrainExecutor, BrainValidator.
- app/services/brain/brain_registry.py: deterministic 12 default cognitive modules, validates unique module/order, limits 12.
- app/services/brain/brain_pipeline.py: ordered 12-stage pipeline and execution/tracing delegation.
- app/services/brain/brain_executor.py: sequential module execution, verification stop gate, bounded retry/recovery (retry-safe only), attempt budget, resume logic.
- app/services/brain/brain_execution_coordinator.py: capability dispatch after verified state, permission/autonomy and security checks (full file read output partially truncated; further inspection needed).
- app/routes/brain.py: Brain endpoints, cancel, core-context, state, and plugin execution gated by confirmation, runtime handler binding, Brain success and mutating-capability verification.
- app/routes/run.py: workflow run preflight gate; inspect/list/resume/cancel workflow run endpoints.
- app/routes/validate.py: validation route file identified; full implementation needs targeted review.
- workflows/n8n/W02_Lumira_Requirement_Inventory.json: W02 is currently manual trigger -> Code node generating 30-domain inventory; no repo reconciliation or writes; inactive workflow.
- memory/feature_registry.json: registry metadata has 39 keys, with entries reporting enabled/AVAILABLE/EXPERIMENTAL; health/tests fields are self-reported metadata and are not independent verification.

## Structural wiring evidence
- app/main.py imports register_routes and calls register_routes(app).
- router_registry.py imports and includes a large set of route modules through ROUTERS; duplicate router identity is guarded.
- Main Brain route calls BrainService.
- BrainService is described as coordinating request/state, validation, pipeline, dispatch, history and response; additional targeted reading of its full flow is required.
- LumiraCore also exposes legacy service-registry-based plan/build/execute/generate methods and Brain-based understand/run paths. This suggests overlapping entry paths; assess whether intentional/used before recommending consolidation.

## Provisional risks / gaps to investigate
1. Two apparent orchestration/entry patterns: LumiraCore legacy ServiceRegistry operations and BrainService/BrainPipeline orchestration. Determine which is authoritative and how routes/CLI use each.
2. The 30-domain W02 inventory is not yet reconciled against source, dependencies, permissions, integrations, or acceptance evidence.
3. Desktop app, provider/mode architecture, feature activation, and plugin integration require source-level mapping beyond filenames and registry metadata.
4. Feature registry health/tests flags are not evidence of current working behavior.
5. No tests or runtime executions were performed during this audit.

## Next audit tasks
- Inspect BrainService main execute flow and capability routing/feature gating in bounded chunks.
- Map 30 requirement groups to source locations and observable evidence.
- Audit provider registration, mode/offline/hybrid support, feature activation dependencies, plugin lifecycle and Desktop shell.
- Build atomic requirement IDs, dependencies, blockers, acceptance checks, and evidence references.
- Keep this workflow read-only until W02 reconciliation is reviewed.


## Additional targeted inspection (2026-12-01)
- BrainService initialization assembles BrainFactory components and uses the same executor inside BrainPipeline; also instantiates session/memory/intent/events/notifications/execution coordinator services.
- Brain request flow observed in targeted sections: context/memory rehydration, mode resolution, command record, initial validation, pipeline execute_with_trace with registered cancellation control, final verification and explicit capability dispatch, persistence/outcome, control release.
- CapabilityRouterService has a CAPABILITY_FEATURE_REQUIREMENTS mapping tying capabilities to feature IDs, including activation system, planner, goals, agents, workflows, recovery, projects, autonomous development, code, preview, artifacts, memory, unified search, research, image/video generation, etc. Full 2512-line router still needs bounded capability-family review.
- FeatureActivationService supports dependency plans, activation with dependency chain, dependency checks, deactivation, status and listing. Its registry-based behavior is source-inspected but not runtime verified.
- Optional provider startup registration is lazy and configuration-gated; providers register without startup network calls. Supports configurable local/cloud transcription/speech, image generation/vision, research, market data, wake-word and local-device transport.
- Multi-model startup registration supports opt-in local Ollama and cloud OpenAI-compatible chat adapters; reports zero startup network calls in its registration result. This is source evidence, not runtime verification.
- Plugin runtime source-inspected: in-process trusted handlers only; requires approved plugin metadata and granted/declared permissions; rechecks approval and grants, capability declaration and audit/approval execution policy; does not import plugin packages or run manifest-supplied code. Main app startup binds approved builtin handlers and disables plugin subsystem if binding fails.
- This evidence strengthens source mapping for Main Brain, provider support, feature activation, multi-model/provider architecture and plugin system. Still no runtime tests or end-to-end verification.


## W02 deliverables added (2026-12-01)
- W02_RECONCILIATION_MATRIX.md created: domain-level 30-capability source audit draft with source evidence, gaps, status rules and backlog.
- W02_Lumira_Source_Reconciliation_View.json created as a separate n8n workflow revision. It is manual-trigger/read-only and produces a structured 30-domain source reconciliation view with source references, blockers, evidence statuses and acceptance criteria.
- Original W02 inventory workflow was not overwritten.
- The new n8n JSON was written but was NOT imported or executed in n8n. Import/parse/runtime validation is still pending.
- Source audit notes are not runtime verification. Atomic requirement breakdown remains pending.


## Atomic requirements and handoff (2026-12-01)
- W02_ATOMIC_REQUIREMENTS.md created: 60 atomic acceptance targets across 30 domains, cross-domain dependency clusters and exit gates. These are targets, not implementation certification.
- W02_MEDIATOR_HANDOFF.md created: baseline audit checkpoint and Mediator readiness guardrails.
- Docker/n8n health check: Docker reports lumira-n8n running; local HTTP healthz returned 200. Import/execution of reconciliation workflow remains pending.
- CLI import attempt was investigated but not confirmed; do not claim workflow imported.
- W02 baseline documentation phase is complete; full source/runtime/security verification is NOT complete. Next phase may start Mediator design only, not unrestricted execution.
