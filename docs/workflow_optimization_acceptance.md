# Bounded workflow optimization — 2026-12-14

Scope: deterministic prerequisite-aware ordering of the registered WorkflowEngine stages. It is not a general-purpose scheduler, a performance benchmark, or a claim of globally optimal scheduling.

## Implementation and integration
- WorkflowEngine.optimize_plan accepts only a bounded, unique list of registered stages, orders selected prerequisites before dependents, reports missing prerequisites, and never inserts new stages.
- Artifact-summary persistence follows all other selected stages so the report includes prior results.
- New execution plans use the optimized ordering before persisting the run. Existing recovery plans are not reordered on resume.
- The real step router rejects execute/code when the required upstream acceptance result is absent.
- POST /runs/optimize-plan and the Operations workspace preview selected stage order and missing prerequisites. Preview does not execute, persist, or authorize a workflow.
- Main Brain authorization remains required for /run. Provider policy and execution isolation boundaries are unchanged.

## Verification evidence on the Windows target
- tests/test_workflow_optimization.py verifies ordering, duplicate/unsupported-stage refusal, missing prerequisites, side-effect-free preview, actual persisted stage order and upstream guard behavior.
- A real local search-to-artifact run uses the production stage router and spawned capability workers, verifies the stored JSON report includes the search result, and inspects the completed recovery record.
- A real /run search request passes Main Brain authorization, applies the optimizer and persists a completed recovery record.
- Regression batches: 73 passed across workflow/agent/recovery tests; 10 passed after the artifact-order change including inventory tests; 50 passed after adding the real /run acceptance test. These runs overlap.
- Desktop preview and MainLayout: 30 passed. Production build and lint exit 0. Desktop component tests use an API mock; the actual API and worker integration tests ran separately on the same Windows target.
- Git diff check exit 0.

## Limitations
- A dependency-ready preview is not an execution approval and does not validate live providers or measure speed. Missing dependencies are advisory in the optimizer; the real execution and code stages enforce their upstream results. Custom stage routers are responsible for their own execution prerequisites.
- Packaged Electron acceptance and complete approved-scope verification remain separate gates.
- No external provider requests, OS changes, untrusted generated-code execution, or commits/push were made.
