# W02 Atomic Requirements — Lumira 30 Domains
Date: 2026-12-01 (reconciled 2026-12-02)
Status: BASELINE / AUDIT BACKLOG. These are acceptance targets, not claims of implementation.
Evidence status defaults: NOT VERIFIED. IDs are stable and domain IDs align to R01-R30 in W02 matrix. The document contains 63 atomic targets: R01, R03 and R06 each contain three targets; the other 27 domains contain two.
Definitions: SOURCE_INSPECTED=logic read; IMPLEMENTED_UNVERIFIED=implementation appears present; VERIFIED=reproducible evidence; ACCEPTED=owner-reviewed. Never infer VERIFIED from file presence or registry flags.

## R01 Main Brain/Core
- R01.1: A single documented request entry point resolves context, validation, pipeline, dispatch and result persistence. Depends: R01.2, R03, R24, R26. Acceptance: route/CLI call graph and permitted trace demonstrate coherent lifecycle.
- R01.2: Parallel legacy and Brain entry paths have documented compatibility/authority rules and no bypass of validation/permission gates. Acceptance: caller map and bypass analysis; unresolved dual paths are BLOCKER.
- R01.3: Pipeline stage state, stop/reject, cancel, retry budget and resume are consistent. Acceptance: controlled scenarios with evidence.
## R02 Conversation
- R02.1: Conversation/session context is stored, retrieved and scoped to the intended user. Depends: R03, R21. Acceptance: session lifecycle trace.
- R02.2: Response generation handles provider failure and context limits without corrupting session state. Depends: R25. Acceptance: failure scenario evidence.
## R03 Memory
- R03.1: Memory read/write/update/delete or retention operations have explicit schemas, validation, provenance and scope. Acceptance: service/route trace.
- R03.2: Memory restoration and persistence remain consistent across Brain, session and other entry paths. Depends: R01, R02. Acceptance: cross-path verification.
- R03.3: Sensitive data, corruption and recovery boundaries are explicit. Depends: R20, R29. Acceptance: review plus recovery evidence.
## R04 Idea capture
- R04.1: Text/voice idea capture creates a durable, indexed record/artifact. Depends: R06, R14, R29. Acceptance: capture-to-retrieval evidence.
- R04.2: Capture can be reviewed, summarized and corrected before memory promotion. Depends: R03, R17. Acceptance: trace and correction behavior.
## R05 Language
- R05.1: Tamil, English and mixed-language input/output are accepted across supported text/voice flows. Depends: R06, R25. Acceptance: representative tests and documented unsupported cases.
- R05.2: Language handling preserves intent and safely degrades when a provider is unavailable. Acceptance: controlled test set and fallback trace.
## R06 Voice
- R06.1: Audio capture, transcription, playback and wake-word handoff are independently permissioned. Depends: R25, R26. Acceptance: route/provider trace.
- R06.2: Audio/transcripts have retention, consent, storage limits and deletion policy. Depends: R14, R03. Acceptance: policy/source plus lifecycle evidence.
- R06.3: End-to-end voice capture/transcript/summarize/store/playback path works in permitted local/cloud modes. Depends: R24, R25. Acceptance: end-to-end evidence.
## R07 Projects
- R07.1: Project records, versions, metadata and status have consistent lifecycle semantics. Depends: R03, R14. Acceptance: project lifecycle trace.
- R07.2: Project tasks, milestones, blockers and outputs link to project identity. Depends: R18, R23. Acceptance: consistency check.
## R08 Coding assistant
- R08.1: Coding requests produce bounded proposed code or patches scoped to selected workspace. Depends: R09, R10, R25. Acceptance: workspace/patch trace.
- R08.2: Proposed changes are inspectable, and verification failures are reported rather than masked. Depends: R20. Acceptance: diff and failure evidence.
## R09 Autonomous development
- R09.1: Autonomous loop uses explicit task plan, resource limits, approval gates and workspace scope. Depends: R01, R10, R20, R26. Acceptance: policy/call graph.
- R09.2: Changes are diff-reviewed, verified, recoverable, and never silently applied to protected locations. Depends: R20. Acceptance: controlled change evidence.
## R10 Safe terminal
- R10.1: Terminal commands are constrained by allowlist/policy, workspace, timeout, output and resource limits. Depends: R09, R26. Acceptance: policy plus safe boundary tests.
- R10.2: Denied/unsafe commands cannot bypass authorization and are audited. Acceptance: denial-path evidence.
## R11 Preview
- R11.1: Project preview start/stop is bounded and isolated from host and unrelated projects. Depends: R10, R21. Acceptance: isolation/lifecycle evidence.
- R11.2: Preview errors and cleanup are surfaced and recoverable. Depends: R20. Acceptance: cleanup trace.
## R12 Safe link access
- R12.1: URL retrieval validates schemes, redirects, DNS/IP, size, timeout and content type against SSRF risks. Depends: R26. Acceptance: security review/tests.
- R12.2: Retrieved content is treated as untrusted data and cannot issue privileged instructions. Depends: R01, R10. Acceptance: prompt/data boundary review.
## R13 Research
- R13.1: Research results retain source provenance and distinguish fact, inference and uncertainty. Depends: R12, R25, R29. Acceptance: report trace.
- R13.2: Provider failure/low-quality retrieval is explicit and does not fabricate citations. Depends: R25. Acceptance: failure evidence.
## R14 Artifact manager
- R14.1: Artifact create/read/index/checksum and path containment are coherent. Depends: R03. Acceptance: integrity trace.
- R14.2: Size/type limits, restore/archive, tombstones and deletion semantics are documented and recoverable. Depends: R20. Acceptance: controlled lifecycle evidence.
## R15 Unified search
- R15.1: Search indexes/sources are enumerated, permission-filtered and bounded. Depends: R03, R07, R14, R29. Acceptance: source coverage map.
- R15.2: Results provide relevance/provenance and no cross-scope data leakage. Acceptance: controlled search evidence.
## R16 Image generation
- R16.1: Image generation is provider/config/permission gated and returns durable artifact metadata. Depends: R14, R25, R26. Acceptance: provider and artifact trace.
- R16.2: Failure, quota and disabled provider conditions are handled transparently. Acceptance: negative-path evidence.
## R17 Learning
- R17.1: Feedback/outcome records are bounded, provenance-tagged and user-controllable. Depends: R03. Acceptance: record lifecycle.
- R17.2: Learning/recommendations do not silently change security policies or execute actions. Depends: R01, R26. Acceptance: boundary review.
## R18 Goals/tasks
- R18.1: Goals decompose into linked tasks, dependencies, owners/status and completion criteria. Depends: R07, R23. Acceptance: goal lifecycle evidence.
- R18.2: Plan updates preserve completed work and report blockers honestly. Depends: R20. Acceptance: failure/resume trace.
## R19 Workflow automation
- R19.1: Workflow triggers, schedules, scopes and permissions are explicit and auditable. Depends: R26, R30. Acceptance: workflow policy.
- R19.2: Bridge connectivity, auth, allowlist, lifecycle and failure handling are verified. Acceptance: n8n bridge test; currently pending.
## R20 Recovery
- R20.1: Checkpoints, retries and resumes are bounded and only retry-safe actions repeat. Depends: R01, R09, R19. Acceptance: controlled failure tests.
- R20.2: Abort/cancel and rollback/cleanup preserve state and report irrecoverable changes. Acceptance: test evidence.
## R21 Desktop
- R21.1: Desktop API bridge validates requests and permissions and maps only supported backend calls. Depends: R01, R10, R26. Acceptance: bridge call map.
- R21.2: Desktop build/packaging, state sync, error handling and shutdown are verified. Acceptance: build/runtime evidence; currently pending.
## R22 Notepad
- R22.1: Notes CRUD, persistence, scope and indexing are defined. Depends: R03, R15. Acceptance: note lifecycle trace.
- R22.2: Search, editing and desktop synchronization avoid stale or lost writes. Depends: R21. Acceptance: sync evidence.
## R23 To-do/progress
- R23.1: Tasks/progress across todo, quick-task, work-items, goals and UI use consistent identifiers/state. Depends: R18, R21. Acceptance: consistency map.
- R23.2: Progress indicators derive from auditable evidence, not optimistic status. Depends: R20. Acceptance: evidence trace.
## R24 Offline/hybrid/cloud
- R24.1: Offline mode blocks network-bound capability paths, not only sets a mode label. Depends: R25, R26. Acceptance: network-denial tests across capabilities.
- R24.2: Hybrid/cloud transitions, consent, persistence and fallback are predictable. Depends: R25. Acceptance: transition trace.
## R25 Providers
- R25.1: Provider registry reports capability, readiness, configuration and safe error states. Acceptance: provider map.
- R25.2: Routing/fallback, credentials redaction and quota handling are audited. Depends: R24. Acceptance: controlled provider tests.
## R26 Feature activation
- R26.1: Feature registry, dependency graph and capability mapping are consistent, with no stale/orphaned mappings. Acceptance: automated static reconciliation.
- R26.2: Activation/deactivation respects dependent features, permissions and runtime readiness. Depends: R01. Acceptance: lifecycle evidence.
## R27 Devices
- R27.1: Device enrollment/profile/heartbeat/capabilities and authorization are explicit and freshness-bounded. Depends: R26. Acceptance: policy review.
- R27.2: Device gateway bounds payloads, validates messages and audits actions. Acceptance: simulated transport evidence; physical testing separate.
## R28 Electronics/inventor
- R28.1: Domain workflows produce structured project plans, component lists and safety notes. Depends: R07, R29. Acceptance: domain scenarios.
- R28.2: High-risk instructions/physical actuation require safety review and authorization. Depends: R27, R26. Acceptance: policy review.
## R29 Knowledge library
- R29.1: Ingestion validates type, size, extraction, provenance and indexing. Depends: R14, R15. Acceptance: ingestion trace.
- R29.2: Retrieval preserves source boundaries, version and citation/provenance. Depends: R13, R15. Acceptance: retrieval trace.
## R30 Plugins
- R30.1: Plugins are approval/grant/declaration-bound and run only trusted handlers or separately reviewed sandbox code. Depends: R26, R10. Acceptance: plugin execution policy review. Status: IMPLEMENTED_REPOSITORY_TESTED; LIVE EXECUTION BLOCKED — the contract is a bounded pure `run(input_json) -> output_json`; it receives no Lumira capability handlers. Separate execution opt-in requires verified Windows Sandbox availability; permission completeness, source integrity, restrictive source policy, and bounded I/O/time are enforced. The host cannot verify the Windows Sandbox feature because DISM requires elevation; no plugin was executed.
- R30.2: Plugin revocation, audit, failure and privilege changes take effect before subsequent executions. Acceptance: lifecycle evidence. Status: REPOSITORY_TESTED — revocation, permission withdrawal, execution opt-in, audit integrity/failure, sandbox-unavailable, timeout and output limits are covered by focused tests. Actual isolated execution remains unverified.
## Cross-cutting dependency clusters
- Core control and security: R01, R09, R10, R12, R20, R24, R26, R30.
- Persistence and retrieval: R03, R07, R14, R15, R22, R29.
- Integrations: R06, R11, R16, R19, R21, R25, R27.
- User-facing workflow: R02, R04, R05, R17, R18, R23, R28.
## W02 audit exit gates
1. Atomic requirement records exist and are mapped to domains.
2. Authority/call-path conflicts are resolved or documented as blockers.
3. Security boundaries are reviewed before autonomous/mediator actions.
4. Runtime verification is staged, isolated and approved; no blanket/full-suite testing.
5. W02 view is imported/executed in n8n and outputs compared with this audit (pending).
6. Owner reviews and explicitly accepts scope before mediator approach begins.
