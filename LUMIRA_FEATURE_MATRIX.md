# Lumira V1.0 — 14-Module Acceptance Matrix

**Baseline date:** 2026-12-18
**Repository:** `E:\Hari\personal_ai_core`
**Branch / commit:** `codex/w02-mediator-next` / `2e13768`
**Scoring rule:** Use the weights supplied in the Lumira Master Development System Prompt. Only criteria classified VERIFIED after an acceptance test receive credit. IMPLEMENTED and PARTIAL receive no verified credit. BLOCKED criteria remain in the denominator.

## Scoring integrity

The earlier project handoff records a **90.24% scoped V9 estimate** for a narrower 41-family inventory. That historical estimate is not a score for these 14 weighted V1.0 modules and must not be copied into the V1.0 score.

The current V1.0 weighted percentage is **NOT YET COMPUTED**. The 14-module contract is newly introduced and its individual criteria have not yet been reconciled line-by-line against current source, test evidence, provider availability, and packaged-app acceptance. Reporting a numeric V1.0 percentage now would be fabricated.

For each module, divide the number of VERIFIED criteria by the total criteria in that module, then multiply by the module weight. Sum all 14 weighted contributions. Keep all criteria and weights fixed; add or split criteria only through a documented scope revision approved by the owner.

Status meanings:
- **MISSING** — no implementation exists.
- **PARTIAL** — some of the required behavior exists, but the acceptance contract is not complete.
- **IMPLEMENTED** — code and application integration exist; behavioral verification is pending.
- **VERIFIED** — the stated acceptance criteria pass in the actual target environment with recorded evidence.
- **BLOCKED** — a concrete technical or environmental dependency prevents acceptance.

## Weighted module register

| ID | Module | Weight | Current module status | Main acceptance gap |
|---|---|---:|---|---|
| M01 | Core AI intelligence | 12% | PARTIAL | Live model quality, multilingual journeys, streaming and broad reasoning acceptance |
| M02 | Long-term memory | 8% | PARTIAL | Full restart, semantic retrieval, correction/deletion and privacy acceptance |
| M03 | Autonomous AI agent | 12% | PARTIAL | End-to-end multi-step execution, cancellation/recovery and safe parallelism |
| M04 | Computer control | 10% | PARTIAL | General authorized desktop control and independently verified OS isolation |
| M05 | Internet and deep research | 7% | PARTIAL | Live sourced research and isolated verification of direct fetch |
| M06 | Advanced coding assistant | 10% | PARTIAL | End-to-end repository repair and tests inside verified isolation |
| M07 | Website, app and game development | 8% | PARTIAL | Broader generated app coverage, process-backed preview and release validation |
| M08 | Voice assistant | 6% | PARTIAL | Real microphone/speaker/wake-word and Tamil/English speech acceptance |
| M09 | Multimodal and file intelligence | 8% | PARTIAL | Real provider coverage and full document/audio/video journeys |
| M10 | Personal productivity | 4% | PARTIAL | Complete restart-safe reminder, timer, alarm and calendar journeys |
| M11 | Premium desktop interface | 5% | PARTIAL | Every control and packaged-app user journey verified |
| M12 | Performance and offline support | 4% | PARTIAL | Repeatable 8-GB memory, offline, recovery and model-unload tests |
| M13 | Security and reliability | 3% | PARTIAL | Full threat/permission audit and OS-level execution isolation |
| M14 | Testing, installer and final release | 3% | PARTIAL | Fresh comprehensive suites and packaged Windows installation acceptance |

Module-level PARTIAL is deliberately conservative. It does not mean that no implementation exists; see the evidence and blockers below.

## Acceptance criteria

### M01 — Core AI intelligence (12%)

- [ ] **M01-01 Conversation and context:** Complete real multi-turn conversations, follow-ups, instruction following, context assembly, response streaming and stop-generation behavior through the normal desktop request path.
- [ ] **M01-02 Provider selection and resilience:** Verify local model selection, optional online model selection only under explicit policy/consent, model fallback, missing-model behavior, timeouts and provider recovery.
- [ ] **M01-03 Language and answer quality:** Run a fixed golden set covering English, Tamil Unicode, romanized Tamil, Tamil-English mixed language and Hindi; include mathematics, science, coding, translation, summarization and long-document questions.
- [ ] **M01-04 Truthfulness and usability:** Verify uncertainty handling, source-grounded answers, structured output, malformed-provider response handling and no fabricated success.

**Known implementation evidence:** Main Brain-gated conversation routing, conversation-context and context-budget services, local/optional provider adapters and language-detection/guidance surfaces are documented in the existing roadmap and handoff. Real provider inference and the full language-quality suite remain unverified.

### M02 — Long-term memory (8%)

- [ ] **M02-01 Lifecycle:** Create, read, update and delete memory through the application; verify data survives application and backend restart.
- [ ] **M02-02 Retrieval:** Demonstrate relevant semantic retrieval and context injection across conversations and projects, with source/provenance and bounded context.
- [ ] **M02-03 Integrity:** Verify duplicate prevention, correction, stale-record handling, export, backup/restore and corrupted-store recovery.
- [ ] **M02-04 Privacy:** Delete a memory and prove it is not subsequently retrieved; verify temporary conversations and user-controlled retention/deletion.

**Known implementation evidence:** Persistent memory stores, cognitive memory, project/context retrieval, selected-record review, backup and recovery surfaces exist. Full restart/deletion acceptance on the current packaged app is still required.

### M03 — Autonomous AI agent (12%)

- [ ] **M03-01 Planning:** Convert a real complex goal into bounded tasks with dependencies, tools, prerequisites, deadlines and explicit completion conditions.
- [ ] **M03-02 Execution:** Execute an authorized multi-step workflow through the Brain gate; verify sequential execution and any supported safe parallel execution.
- [ ] **M03-03 Lifecycle:** Pause, resume and cancel work; verify checkpoints, retry limits, failure recovery and no repeated unsafe side effects.
- [ ] **M03-04 Accountability:** Show task queue, progress, blocker, tool activity and final output; enforce permissions, resource budgets and execution limits.

**Known implementation evidence:** Planner, WorkItemService/workflows, Brain orchestration, bounded agent collaboration, durable one-shot background tasks and recovery controls are present in the repository history. A complete live end-to-end autonomous task is not yet accepted.

### M04 — Computer control (10%)

- [ ] **M04-01 Desktop operations:** Demonstrate authorized application launch/window identification, keyboard/mouse actions and clipboard use with visible user controls.
- [ ] **M04-02 File operations:** Create/read/edit/search/organize/rename/move files; demonstrate backup and restore before any destructive operation.
- [ ] **M04-03 Browser and screen:** Demonstrate controlled browser automation, screenshot capture, screen understanding and OCR with bounded permissions.
- [ ] **M04-04 Safety and isolation:** Demonstrate permission checks, confirmation for consequential actions, emergency stop, command allowlists, timeout/resource limits and a real per-run OS sandbox.

**Known blocker:** Project terminal execution remains fail-closed. The Windows Sandbox provider currently reports `windows_sandbox_host_memory_low`; the host has 1.16 GiB free, below the 3-GiB readiness threshold (2-GiB guest plus 1-GiB reserve). No guest was launched.

### M05 — Internet and deep research (7%)

- [ ] **M05-01 Search and retrieval:** Perform current web search, read permitted pages and handle inaccessible sites, redirects and timeouts.
- [ ] **M05-02 Research quality:** Complete a multi-source research plan with comparison, fact verification, genuine citations and an exported report.
- [ ] **M05-03 Specialized sources:** Demonstrate current news, documentation, GitHub and PDF research, including retrieval history and source traceability.
- [ ] **M05-04 Safety:** Verify private/local address rejection, DNS-rebinding protection, redirect revalidation and explicit unavailable states under isolated tests.

**Known implementation evidence:** Web access/research routes and an optional Tavily adapter exist. The provider is configuration-dependent; the direct-fetch transport requires fresh isolated runtime verification before production exposure.

### M06 — Advanced coding assistant (10%)

- [ ] **M06-01 Repository work:** Inspect an existing repository, explain its architecture, make a bounded multi-file change and present the exact diff.
- [ ] **M06-02 Repair loop:** Reproduce a genuine defect, diagnose it, patch it, run targeted regression tests and verify the fix without claiming success on a failed run.
- [ ] **M06-03 Toolchain:** Demonstrate dependency management, supported-language handling, terminal/Git/GitHub operations and project documentation.
- [ ] **M06-04 Safe execution:** Run generated code and tests only in verified isolation; enforce file/network/CPU/memory/process/time limits and cleanup.

**Known implementation evidence:** Code generation/modification, project lifecycle and Git-backed development work exist. Safe arbitrary generated-code execution is not accepted while the per-run OS sandbox is blocked.

### M07 — Website, app and game development (8%)

- [ ] **M07-01 Generation:** Generate original websites, web applications, desktop/mobile project scaffolds, APIs, dashboards and game prototypes from explicit requirements.
- [ ] **M07-02 Preview and debugging:** Launch a real supervised preview process, verify responsive behavior, detect build errors and support bounded correction.
- [ ] **M07-03 Game behavior:** Create and play an original game with controls, state transitions, win/loss conditions and reproducible behavior.
- [ ] **M07-04 Delivery:** Export project source/assets, create a ZIP, validate contents and provide reproducible installation/run instructions.

**Known implementation evidence:** The project-generation pipeline and V11 Game Studio/Tideway browser racing workflow are in the current branch. The V11 test files are present, but their current-session behavioral run is pending. The older project-preview route registers a loopback URL; that alone is not proof of process launch.

### M08 — Voice assistant (6%)

- [ ] **M08-01 Audio input:** Select a real microphone, record, stop, detect silence and handle noise/device failure with a visible microphone indicator.
- [ ] **M08-02 Speech and conversation:** Complete real speech-to-text and speech output in supported languages; verify interruption, playback and voice selection.
- [ ] **M08-03 Activation:** Demonstrate push-to-talk and the configured “Hey Lumira” wake-word/continuous-listening path, including disable and privacy behavior.
- [ ] **M08-04 Language and storage:** Verify Tamil and English capture/transcription quality and linked audio/transcript/summary artifact persistence and deletion.

**Known implementation evidence:** Voice capture, transcript, audio artifact and optional transcription/TTS/wake-word adapters exist. Real microphone, speaker, wake-word credentials/model and language-quality acceptance remain open.

### M09 — Multimodal and file intelligence (8%)

- [ ] **M09-01 Understanding:** Analyze real uploaded images/screenshots and extract supported text/objects; verify the selected local/remote provider and failure state.
- [ ] **M09-02 Creation:** Generate and edit an original image with a configured provider, real output bytes and artifact persistence.
- [ ] **M09-03 Files:** Read and create PDF, Word, Excel, PowerPoint and CSV outputs; verify formulas, tables, charts, file integrity and export.
- [ ] **M09-04 Audio/video and uploads:** Transcribe and summarize supported audio/video, accept multiple files, compare documents and preserve source locations.

**Known implementation evidence:** PDF ingestion, image analysis, image-generation adapters, audio transcription and artifact management are present. Live image-generation/vision provider operations and comprehensive office/audio/video journeys are not verified.

### M10 — Personal productivity (4%)

- [ ] **M10-01 Personal records:** Create/edit/search notes, to-do items, goals and project tasks with persistence after restart.
- [ ] **M10-02 Time-based actions:** Create reminders, timers, alarms and calendar events; verify exact trigger behavior, time zones and cancellation.
- [ ] **M10-03 Planning and study:** Generate a study plan, flashcards and quizzes; verify progress and saved results.
- [ ] **M10-04 Daily workflow:** Demonstrate daily summaries, project organization, calculator/unit conversion and graceful behavior when the app is closed or offline.

**Known implementation evidence:** Notes, tasks, goals, routines, calendar/reminder and study-planning surfaces exist. A reliable scheduler that fires while Lumira is closed is not accepted.

### M11 — Premium desktop interface (5%)

- [ ] **M11-01 Navigation and appearance:** Verify branding, dark/light themes, responsive layouts, navigation, settings and accessibility/keyboard behavior.
- [ ] **M11-02 Conversation:** Verify new chat, history/search/rename/delete/archive, Markdown/math/code rendering, copy, edit/regenerate, streaming and stop.
- [ ] **M11-03 Connected tools:** Verify file attachments, voice, model selector, memory manager, agent activity, task progress, artifact previews and error states.
- [ ] **M11-04 Control integrity:** Exercise every visible control and prove it performs its stated action or clearly reports unavailable; verify backend restart and desktop recovery.

**Known implementation evidence:** React/Vite desktop workbench and Electron packaging infrastructure exist with a broad API proxy and multiple pages. Current lint passes with two warnings; every control and packaged user journey is not yet accepted.

### M12 — Performance and offline support (4%)

- [ ] **M12-01 Resource budget:** Measure startup, idle and peak RAM/CPU on the 8-GB target; refuse model/sandbox workloads that exceed safe headroom.
- [ ] **M12-02 Model lifecycle:** Demonstrate quantized/lazy load, unload, cache and resource-aware fallback without uncontrolled simultaneous models.
- [ ] **M12-03 Network modes:** Verify offline operation with no unintended cloud calls, explicit online consent/policy and clear provider-unavailable behavior.
- [ ] **M12-04 Reliability:** Complete low-memory, disk-pressure, offline-startup and crash/restart tests without data loss.

**Known implementation evidence:** Resource-pressure gates, optional local providers and local/offline policy exist. A full measured 8-GB performance and offline acceptance run is pending.

### M13 — Security and reliability (3%)

- [ ] **M13-01 Data security:** Verify credential protection, secret redaction, private-data handling, file/path validation and safe logs.
- [ ] **M13-02 Trust boundaries:** Verify permission-based tools, prompt-injection/untrusted-content handling, local network restrictions and authorization before consequential actions.
- [ ] **M13-03 Isolation:** Verify actual OS sandbox boundaries and generated-code/plugin execution limits; keep execution disabled unless proven.
- [ ] **M13-04 Recovery and control:** Verify backups, restore, deletion, corruption handling, emergency stop and auditable user-visible failure states.

**Known implementation evidence:** Local auth, provider policy, secret redaction, preview isolation and backup/recovery controls exist. General OS execution isolation is blocked; this is not closed by browser/Electron iframe isolation.

### M14 — Testing, installer and final release (3%)

- [ ] **M14-01 Automated verification:** Run fresh backend unit/integration/regression suites and desktop UI/runtime suites; publish exact commands and results.
- [ ] **M14-02 Real acceptance:** Complete conversation, memory restart, multilingual, file, research, voice, agent, safe computer-control, low-memory and offline user journeys.
- [ ] **M14-03 Windows release:** Build the current installer, install on the target laptop, verify app startup/shortcut/icon, upgrade, restart, data preservation and uninstall/reinstall.
- [ ] **M14-04 Release package:** Verify dependency notices, versioning/update behavior, user manual, install/troubleshooting documentation and final known-issues report.

**Known blocker:** Fresh comprehensive suites and packaged Windows acceptance were not run in this session. Existing release directories are not proof that the latest source was packaged and installed.

## Evidence policy

For every criterion marked VERIFIED, record:
1. Exact source/test files and commit.
2. Exact command or real user journey.
3. Environment/device and date.
4. Pass/fail result and relevant output.
5. Any limitation, skipped case or external dependency.

A mocked provider test does not verify a live provider. A route test does not verify desktop integration. A browser iframe sandbox does not verify Windows OS process isolation. A source file or button does not prove a user-visible capability works.

## Immediate next acceptance sequence

1. Recheck free host memory; do not launch Windows Sandbox until at least 3 GiB is available.
2. Run `tests/test_windows_sandbox_provider.py` and the terminal integration tests in the disposable Windows Sandbox according to the existing project policy.
3. Complete the real production-route sandbox journey and verify filesystem/network/resource/cleanup boundaries before enabling terminal execution.
4. Run focused V11 game, desktop UI, backend and integration acceptance in their prescribed isolated environments.
5. Continue through provider, voice, multilingual, office-file, packaged-app and 8-GB resource acceptance; update criterion statuses only with evidence.


## 2026-12-19 — Reconciliation Update (No Unverified Score Promotion)

- Both sibling branches (`codex/lumira-voice-ui-parallel` and `codex/lumira-builder-session-20261219`) are now merged into `codex/w02-mediator-next`.
- Legacy phase-zero inventory queried live at `GET /capabilities/phase-zero`: **88/99 VERIFIED, 11 BLOCKED** (`88.89%` scoped legacy count).
- **V1.0 14-module weighted score remains NOT YET COMPUTED** pending Windows Sandbox isolation acceptance (currently blocked at `1.51–2.48 GiB` free < `3.00 GiB` required), live model/multilingual/voice/hardware acceptance, and fresh Electron installer repackaging.
- Concrete progress verified on host in this session:
  - **M01 / M09 / M13:** Main Brain authorization bug fixed for `image.analyze`, `image.analyze_artifact`, and `plugin.execute` (`89/89` targeted tests passed; live `/images/analyze` returns `422` on invalid input instead of false `409`).
  - **M03 / M06 / M12:** Unified RAM-aware `local_execution_gate.py` live and reporting `max_concurrent: 1, resource_pressure: constrained`; workflow worker cleanup/sanitization merged; `tests/test_local_development_worker.py` repaired (`3/3` passed); `DevelopmentTaskPlanner` resume/incomplete-audit bug fixed.
  - **M11:** Desktop lint (`0 warnings, 0 errors`), runtime tests (`9/9`), API proxy tests (`4/4`), production build (`tsc -b && vite build`, exit `0`), and 10 merged Vitest files (`44/44`) passed.
