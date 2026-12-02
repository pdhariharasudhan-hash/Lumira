# W02 Mediator Execution Boundary

Status: **Backend prototype implemented; n8n workflow import/runtime integration and repository-wide verification remain pending.**

## Purpose
Mediator is a narrow coordination boundary for W02 evidence collection. It is not Lumira's Main Brain and is not an unrestricted agent.

## Backend implementation
- Request/result contracts: `app/services/mediator/mediator_models.py`
- Read-only evidence service: `app/services/mediator/mediator_service.py`
- Local API: `POST /mediator/w02/run`
- Router registration: `app/router_registry.py`
- Focused tests: `tests/test_mediator_service.py`

The route obtains actor identity from the authenticated request principal; the request body cannot assert its own identity.

## Request/result contract
Request: `{ request_id, operation, target, evidence_scope, budget }`
Operations: `inventory_read`, `evidence_review`, `reconcile`, `report`
Target: `W02` only.

Result: `{ request_id, status, operation, result, evidence, blockers, errors, audit_reference }`

Important: the current backend prototype performs bounded evidence collection and reports file metadata/content-inspection evidence. The operation names `reconcile` and `report` are accepted as request intents, but **semantic requirement reconciliation, report-file generation, and n8n handoff are not implemented or certified yet**. A `completed` status means only that the requested evidence collection completed; it does not mean a feature was verified.

## Policy and scope
- Repository-relative paths only.
- Read allowlist roots: `workflows/n8n/` and `app/`.
- Allowed extensions: `.md`, `.json`, `.py`.
- Denies traversal, paths outside the repository/allowlist, symlink-resolved escapes, runtime logs, VCS/dependency folders, and known secret/state filenames.
- No arbitrary path or shell argument is accepted.
- No source writes, shell command dispatch, tests/build execution by the Mediator, network browsing, credentials, external providers, device commands, or feature toggles.
- Requester identity comes from server authentication context, never from client-supplied actor fields.

## Budgets
- Max 20 files per request.
- Max 128 KiB per file.
- Max 5 seconds per evidence request.
- Max 20 scoped paths in the request.
- File reads are chunked and deadline-checked.

## Audit and failure behavior
- Existing hash-chained `SecurityAuditLogService` is reused.
- Both start and outcome events are persisted.
- If start audit persistence fails, no evidence collection starts.
- If outcome audit persistence fails, the response is blocked and not certified.
- Audit event details avoid file contents and raw filesystem paths.
- Mediator does not write feature registry, project memory, or source files.

## Current verification
- Python compilation passed for Mediator models/service/route and router registry.
- Focused model checks passed for valid input, unknown operation, unexpected fields, traversal, and excessive budgets.
- Focused service checks passed for allowlisted evidence collection, deny-by-default path behavior, and audit-failure blocking.
- FastAPI app import confirmed `/mediator/w02/run` is registered.
- `git diff --check` passed.
- These checks do not certify the entire repository or n8n integration.

## Remaining integration gates
1. Run the focused pytest module and retain its final result.
2. Exercise the API through the app's auth middleware and verify audit persistence in the intended runtime data directory.
3. Implement real requirement-to-source reconciliation and structured W02 report generation with traceable evidence.
4. Import and execute the reconciliation workflow in n8n, then verify the bridge's authenticated, bounded request/response path.
5. Add end-to-end tests for authorization, timeout, audit failure, path escape, and workflow failure.
6. Owner review and acceptance.

## W02 baseline
The documentation/requirements baseline remains closed as recorded in `W02_EXECUTION_CHECKPOINT.md`. The backend Mediator is now a bounded read-only prototype, not a fully operational autonomous Mediator and not repository-wide certification.
