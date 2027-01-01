# Lumira — Known Issues and Release Blockers

**Reviewed:** 2026-12-18

## Release-blocking

1. **Windows Sandbox host-memory gate is not currently satisfied.** The live provider reports `windows_sandbox_host_memory_low`. Host free RAM was 1.16 GiB; provider requires at least 3 GiB for a 2-GiB guest plus 1-GiB reserve. Do not bypass the gate or launch a guest under this condition.
2. **Project terminal execution remains fail-closed.** A Windows Sandbox provider implementation and desktop/backend gates exist, but real production-route guest execution and complete isolation acceptance are not established. Keep the feature disabled.
3. **Generated-code execution is not independently accepted.** The existence of code-generation, project-preview or browser-iframe isolation does not prove general OS-level process isolation. The current preview route can register a URL without proving it launches a preview process.
4. **Fresh comprehensive tests are pending.** The current session did not run backend pytest, desktop Vitest, the TypeScript/Vite build or full E2E testing.
5. **Latest packaged Windows release is not accepted.** Existing executable/release directories were found, but this session did not prove that the latest source was packaged, installed, launched from the desktop shortcut, upgraded or recovered.

## Provider and hardware acceptance

6. **Live AI provider acceptance is incomplete.** Local and optional online provider adapters exist, but installed-model inference, fallback behavior and chosen cloud-provider operation must be tested with the user's chosen configuration and consent.
7. **Research and direct web access require runtime acceptance.** The optional research provider requires configuration. The custom connect-time DNS pinning transport requires isolated runtime verification before broad exposure.
8. **Voice acceptance is incomplete.** Real microphone/speaker behavior, wake-word activation, continuous listening, voice interruption and Tamil/English speech quality have not been fully demonstrated on the target hardware.
9. **Multimodal providers are configuration-dependent.** Image generation, image understanding, transcription, speech and video operations must report unavailable when required providers/models are not configured. Model interfaces and mocks are not evidence of a successful real operation.
10. **Tamil/Hindi/mixed-language semantic acceptance is incomplete.** Language labels/detection do not prove correct task understanding for real workflows.

## Performance and reliability

11. **8-GB resource acceptance is incomplete.** A low-memory readiness gate exists; comprehensive sustained RAM/CPU, model lifecycle, offline and crash-recovery measurements remain to be performed.
12. **Background scheduling is bounded.** Existing background-task support is not proof of a durable recurring scheduler that fires while the desktop application is closed.
13. **Desktop lint has two warnings** as recorded in `LUMIRA_TEST_REPORT.md`; they are non-fatal today but should be resolved or documented with targeted rationale.
14. **Historical completion scores are not interchangeable.** The 90.24% V9 scoped estimate is not the weighted 14-module V1.0 completion score. The latter remains uncomputed until criterion-level evidence is reconciled.

## Preservation rules

- Keep modified runtime JSON, user memory, cognitive sessions, command history, artifacts, local model state and private test snapshots out of source commits.
- Do not delete untracked owner data, change security settings, close personal applications or bypass memory limits to force tests through.
- Do not enable terminal execution, online providers or other consequential capabilities solely to make a score increase.
