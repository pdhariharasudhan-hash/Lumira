# Lumira — Capability Expansion Roadmap

## North star

Build Lumira as a local-first personal AI operating system: a conversational system that understands the owner's context, plans work, uses approved capabilities, coordinates specialist agents, manages projects and artifacts, works with voice and vision, and connects to authorized desktop/device integrations.

"Like ChatGPT and Jarvis" is a capability target, not a claim that Lumira already has their breadth or reliability. Progress must be demonstrated through working paths, tests and bounded failure behavior—not endpoint counts or feature names.

## Build principles

- One authoritative Brain/orchestration path. Specialist agents and tools must not bypass it.
- Deterministic gates around consequential operations; model-generated plans are proposals until validated.
- Local-first and zero-cost by default. Review open-source licenses and dependency impact before adoption.
- Fit the 8-GB host: one heavy agent at a time, bounded queues, explicit timeouts, local inference gates and resource-aware model selection.
- No automatic downloads of model weights or binaries; no cloud provider, paid service or LAN listener without explicit approval.
- No unapproved access to private files, accounts, messages, devices or external systems.
- No UI expansion until backend contracts, failure modes and acceptance tests are stable.
- Preserve personal runtime data, credentials, generated artifacts and every other worktree. Never use broad cleanup or stage-all commands.

## Ordered workstreams

### 0. Execution reliability and trust boundaries — current

Finish and verify:
- process lifecycle and cancellation for all worker types;
- safe error envelopes, secret/path redaction and bounded output;
- idempotency for retries and resumed workflows;
- audit evidence for dispatch, approval, execution and result verification.

Current Builder batch hardens workflow worker error handling, kill escalation, exit confirmation and cancellation races. It still requires Windows Sandbox acceptance.

### 1. Unified capability contracts and discovery

Create one typed, inspectable contract for every built-in action:
- stable capability ID, version, summary and input schema;
- read/write/network/device/external-side-effect classification;
- required permission identifiers and approval policy;
- timeout, memory/CPU budget, concurrency limit and execution provider;
- availability/readiness, health and supported model/provider requirements.

Expose a read-only catalog first. Do not let catalog registration itself authorize or execute an action. Reconcile existing feature, provider, plugin and workflow registries instead of creating duplicate authorities.

### 2. Planning, task graphs and orchestration

- Turn natural-language goals into bounded objectives, dependencies and executable task graphs.
- Surface missing information, assumptions, risk, deadlines and resource needs before action.
- Dispatch specialist agents only for tasks with a supported contract.
- Verify each stage's output against its contract and persist checkpoints.
- Resume only when replay is safe; require reconciliation when an external side effect may have occurred.
- Maintain one project focus at a time unless the owner explicitly switches context.

### 3. Safe tool runtime and approvals

- Route every tool call through a single policy-enforcing dispatcher.
- Validate structured inputs and outputs against schemas; reject extra fields by default.
- Use least-privilege permission grants scoped by capability, data/resource and duration.
- Require fresh owner confirmation for consequential external effects by default.
- Keep audit records for requested action, decision, permission, execution state and verified result.
- Provide a global stop/revoke path and reliable cleanup for child processes.

### 4. Reliable personal memory and knowledge

- Separate owner profile/preferences, episodic conversation memory, semantic knowledge, project state and artifact metadata.
- Store provenance, timestamp, source, sensitivity, retention and confidence with each memory.
- Resolve conflicts explicitly; do not turn unverified model output into fact.
- Support bounded retrieval, Tamil/English/mixed-language text, exact phrase matching and citation back to source artifacts.
- Add owner-visible review, export, correction and deletion controls.

### 5. Conversation and reasoning

- Maintain session continuity and context budgets across turns.
- Route between configured local models by capability and available RAM, with deterministic fallback behavior.
- Separate retrieval, reasoning, tool planning and final response generation.
- Treat instructions inside retrieved files, web pages and tool outputs as untrusted data.
- Evaluate factual claims and tool results; state uncertainty instead of pretending success.

### 6. Voice and multimodal interaction

- Complete the voice idea pipeline: wake phrase, capture, playback, transcription, summary and artifact linking.
- Support Tamil, English and natural Tamil-English code switching.
- Make recording state visible; provide explicit stop, delete and retention controls.
- Connect image understanding, image generation and document/media ingestion to the same artifact and memory model.
- Keep microphone, camera and device permissions explicit and observable.

### 7. Authorized desktop, app and hardware integrations

- Use allowlisted local adapters with typed request/response contracts.
- Start read-only: inspect state before enabling actions.
- Require confirmation for sending messages, purchases, deleting files, changing settings, moving hardware or other consequential actions.
- Log device identity, operation, scope, result and cleanup state without storing secrets.
- Keep integrations disabled when credentials, permissions or transport health are unavailable.

### 8. Learning and controlled self-improvement

- Measure agent success using independently verified outcomes, not self-reported scores alone.
- Build regression suites from real failures with private data removed.
- Let Lumira propose code/configuration changes in isolated branches and disposable environments.
- Require tests, static review, resource checks and owner/Integration approval before merge or activation.
- Never let a learning loop silently grant permissions or edit its own security policy.

### 9. Desktop experience — after backend stability

- Build the UI around stable APIs: conversation, memory, tasks, agents, capabilities, approvals, artifacts, voice and device status.
- Show what Lumira is doing, which capability is running, what data it can access and whether owner approval is required.
- Make pause, cancel, revoke and inspect actions first-class.
- Do not build decorative dashboards that imply functionality the backend cannot perform.

## Definition of done for every Builder batch

1. Inspect the existing architecture and avoid duplicate services or authorities.
2. Define input/output contracts, permissions, side effects and failure states.
3. Implement the smallest coherent feature in an isolated worktree.
4. Add regression tests for success, rejection, timeout, cancellation and malformed input as applicable.
5. Run syntax/static checks; run behavioral tests only in the approved disposable Windows Sandbox.
6. Record resource and dependency impact; review all licensing and cost implications.
7. Commit only explicit files, keep the worktree clean, and update a dated handoff for the next chat.

## Immediate next priorities

1. Have Integration/QA review the workflow worker hardening from `BUILDER_HANDOFF_2026-12-19.md` in Windows Sandbox.
2. Audit the existing feature, provider, plugin, workflow and autonomy registries to define the single capability contract without duplicating any.
3. Implement a read-only capability catalog and contract validation.
4. Connect capability selection to Brain authorization and per-operation permission checks.
5. Add end-to-end acceptance tests before enabling autonomous dispatch of additional capabilities.

## Progress evidence — 19 December 2026

- Workflow worker exception sanitization, terminate/kill escalation, exit confirmation and cancellation race handling: implemented; Sandbox behavioral verification pending.
- Shared in-process agent/workflow worker admission with live RAM-profile capacity and fail-closed quarantine: implemented; Sandbox behavioral verification pending.
- Read-only runtime diagnostics for active worker slots and quarantined operations: implemented; endpoint acceptance pending.
- Not yet solved: distributed coordination across multiple API worker processes, admission control for every heavy media/provider consumer, and owner-facing recovery of quarantined workers after independent process-exit verification.
