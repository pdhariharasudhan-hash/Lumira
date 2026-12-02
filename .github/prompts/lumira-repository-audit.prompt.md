---
name: lumira-repository-audit
description: Perform the first read-only engineering audit of Lumira and produce an evidence-backed prioritized gap report. Do not modify source code.
agent: ask
---

# First Copilot Task — Lumira Repository Audit (READ ONLY)

You are performing the initial baseline audit for Lumira. The only project repository is https://github.com/pdhariharasudhan-hash/Lumira.

## Hard constraints
- READ ONLY. Do not edit, create, delete, move, format, or generate repository files.
- Do not install packages, run migrations, start services, invoke external providers, access devices, or modify configuration.
- Do not commit, push, create branches, or open/merge pull requests.
- Do not inspect or print secrets, tokens, credentials, private memory content, runtime databases, or local environment files.
- Do not claim features are working merely because source files exist.
- If a command might be expensive or mutate state, do not run it. Prefer targeted static inspection.
- Follow the repository's `.github/copilot-instructions.md`.

## Read first
1. `README.md`
2. Relevant sections of `HANDOFF_CURRENT.md`
3. `LUMIRA_CONTINUATION_ADDENDUM.md`
4. `ULTRON_COMPLETION_STATUS.md`
5. `app/main.py`, `app/router_registry.py`, and the relevant service/route/test structure
6. Existing verification workflow under `.github/workflows/`

Treat dated handoff and completion statements as claims to check, not current proof.

## Audit goals
A. Map the current architecture:
- Application entry points and startup lifecycle
- Main Brain / command routing / policy boundaries
- Validate-builder-execute-code-memory-learn pipeline
- Services, routes, models, persistence and registries
- Agent dispatch and autonomy permissions
- Security, audit, sandboxing and resource limits
- Memory, artifacts, unified search and recovery
- Voice, language, image/multimodal and provider integrations
- Device/hardware interfaces
- Desktop workbench and backend API integration
- Tests and CI verification

B. Identify gaps:
- Missing or duplicated responsibilities
- Dead, disconnected, placeholder or partially integrated code paths
- Routes without meaningful authorization or tests
- Services not wired into the Main Brain or router registry
- Provider adapters without live verification
- Failure paths without tests
- Inconsistent documentation and stale status claims
- Packaging, offline, OS isolation, hardware and deployment blockers

C. Assess risk:
- Critical: security, data loss, privilege escalation, arbitrary execution, exposed secrets
- High: broken core workflow, incorrect state transitions, unsafe autonomy, persistence corruption
- Medium: missing integration, poor recovery, incomplete tests
- Low: documentation, maintainability, non-critical UX

## Evidence rules
For every material finding, cite exact repository paths and relevant symbol names. Include line numbers where available.
Classify each capability as one of:
- STRUCTURAL
- SOURCE_INSPECTED
- IMPLEMENTED_UNVERIFIED
- VERIFIED
- BLOCKED
- ACCEPTED

Only label VERIFIED if the repository contains reproducible test/runtime evidence you actually inspected. Do not label ACCEPTED; that requires owner review. If evidence is missing, say so.

## Required report in your response
1. Executive summary (no guessed completion percentage).
2. Architecture map.
3. Capability matrix with evidence state, source references and blockers.
4. Critical/high/medium/low risk findings.
5. Test and CI map, including what was actually run (ideally nothing beyond safe static inspection).
6. Top 10 prioritized engineering tasks, each with acceptance criteria and dependencies.
7. Questions requiring owner decisions.
8. Explicit list of areas you could not verify.

Do not implement any fixes during this first task. Return the audit in chat for review. Wait for approval before creating implementation tasks or editing files.
