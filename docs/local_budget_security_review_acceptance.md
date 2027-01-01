# Local budget, security and runtime review acceptance — 2026-12-16

Scope: five registered capability entries, verified for the bounded local implementation below, not the complete approved-system contract.

## Personal finance assistance
Manual INR income and expense records, exact integer-paise arithmetic, month filtering, category totals, and explicit voiding with preserved history. Operations workspace and local HTTP API share the same bounded atomic store. Main Brain budget_summary is read-only and returns aggregate values, not personal notes. No account access, transactions, investments, financial advice, or currency conversion.

## Agent self-evaluation
AgentManager records actual supported-agent dispatcher attempts and accepted/nonaccepted runtime outcomes. Records contain bounded metadata, not prompts or generated output. Inconsistent terminal states are not accepted. The Agents workspace retrieves persisted outcomes and conservative review recommendations. A real planner worker and a rejected request were tested on Windows. Runtime acceptance does not establish semantic or factual correctness. Recommendations never change policy, tool authority, concurrency, or execution budget; agent optimization remains separately unverified.

## Permission management
Inspect current autonomous permission state and explicitly revoke all supported autonomous-operation permissions. UI validates the persisted response, requires confirmation and does not grant permissions. A disposable fixture tests revocation and subsequent denial before agent dispatch. No production permissions were granted, revoked, or changed during acceptance. Already-running work is not stopped by revocation. This does not verify a complete OS-level permission or isolation model.

## Secrets and credential protection
Local API signing-key initialization is atomic within a process, concurrent token issuance preserves verification, invalid key state is rejected without replacement, and synthetic secret markers are redacted from new audit records and public audit reads. No real credentials were inspected. This verifies local authentication and audit redaction only, not an encrypted vault, Windows ACL enforcement, cross-process key initialization, comprehensive secret detection, or every application data flow.

## Threat and unsafe-operation detection
Deterministic bounded preflight inspects protected Main Brain operation inputs as well as the display instruction. Invalid or over-limit inputs fail closed; security audit records the decision before dispatch. The Observability panel reviews an instruction without executing it. Rules are not a complete security classifier, do not guarantee safety, and are not a substitute for isolation. No blocked operation was executed.

## Verification on target Windows machine
- Earlier budget/task/calendar regression: 7 passed; budget Main Brain regression: 3 passed; desktop budget/MainLayout: 29 passed, build and lint passed.
- Security/auth/coordinator regression: 38 passed; runtime review/agent collaboration and related regression: 38 passed.
- Final combined backend regression: 47 passed in 17.11 seconds, including real spawned planner execution, actual application routes, local persistence, synthetic credential protection, permission denial, and real loopback FastAPI/Node desktop HTTP proxy for budget, preflight, runtime review and revocation.
- Final desktop component/MainLayout regression: 38 passed in 75.43 seconds; UI tests mock HTTP while real proxy integration is independently exercised. TypeScript errors in the permission panel were corrected. Production build and lint exit 0. Vite warns that the main minified bundle exceeds 500 kB; code splitting is an outstanding optimization.
- Suites overlap; counts are not added as unique tests. Packaged Electron and exhaustive whole-contract acceptance remain outstanding. No git commit or push, live financial services, production permissions change, or external model calls required.
