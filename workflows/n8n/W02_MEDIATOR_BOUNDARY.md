# W02 Mediator Execution Boundary

Status: **Bounded backend and read-only W02 requirement reconciliation implemented; n8n workflow import/runtime integration and repository-wide verification remain pending.**

## Purpose
Mediator is a narrow coordination boundary for W02 evidence collection. It is not Lumira's Main Brain and is not an unrestricted agent.

## Backend implementation
- Request/result contracts: `app/services/mediator/mediator_models.py`
- Read-only evidence service: `app/services/mediator/mediator_service.py`
- W02 requirement reconciliation: `app/services/mediator/w02_reconciliation_service.py`
- Curated source-path map: `workflows/n8n/W02_SOURCE_PATH_MAP.json`
- Local API: `POST /mediator/w02/run`
- Router registration: `app/router_registry.py`
- Focused tests: `tests/test_mediator_service.py`

The route obtains actor identity from the authenticated request principal; the request body cannot assert its own identity.

## Request/result contract
Request: `{ request_id, operation, target, evidence_scope, budget }`
Operations: `inventory_read`, `evidence_review`, `reconcile`, `report`
Target: `W02` only.

Result: `{ request_id, status, operation, result, evidence, blockers, errors, audit_reference }`

Important: `inventory_read` and `evidence_review` perform bounded evidence collection. `reconcile` and `report` now parse the fixed W02 atomic-requirements and reconciliation-matrix documents, map the 63 atomic targets across 30 domains, resolve 29 curated domain source maps and inspect at most 20 source files (one initial file per domain within the budget). R30 now has manifest/lifecycle implementation, but external plugin code execution remains deliberately BLOCKED pending a verified sandbox. The response is an in-memory structured report; no report file is written. The 20-file inspection budget leaves remaining mapped domains STRUCTURAL. Source inspection never assigns VERIFIED or ACCEPTED. A `completed` status means only that the bounded reconciliation operation completed; it does not mean a feature was verified.

## Policy and scope
- Repository-relative paths only.
- Request-supplied evidence allowlist roots: `workflows/n8n/`, `app/`, and `tools/`. The fixed source map additionally permits the `lumira_desktop/` source tree.
- Request-supplied evidence extensions: `.md`, `.json`, `.py`. The fixed W02 source reconciler additionally inspects a limited safe set of text/code suffixes under those roots and the curated `lumira_desktop/` root.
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
- Python compilation passed for Mediator models/service/route, W02 reconciliation service, and router registry.
- Focused pytest module: **22 passed** across W02 reconciliation and R30 plugin lifecycle,
  including bounded W02 reconciliation, audit integration,
  path-scope rejection, deadline enforcement, remote authentication, loopback principal
  derivation, persisted hash-chain audit integrity, bridge payload validation, bearer forwarding,
  successful bridge forwarding, and unavailable Lumira failure handling.
- W02 inventory and reconciliation-view workflow JSON files both parsed successfully.
- FastAPI app import confirmed `/mediator/w02/run` is registered.
- n8n container `lumira-n8n` is running and `/healthz` returned `{"status":"ok"}`.
- The bridge file was parsed and imported successfully by n8n as workflow
  `OqM8KUvJbPWB6Gpy`.
- A real loopback bridge call to Lumira returned HTTP 200 with:
  63 reconciled requirements, 30 matrix domains, 29 resolved source-map domains,
  R30 unresolved, 20 source files inspected, and no VERIFIED or ACCEPTED claim.
- R30 plugin execution boundary is implemented in
  `app/services/plugins/plugin_registry_service.py`,
  `app/services/plugins/plugin_execution_provider.py`,
  `app/services/workspace/windows_sandbox_provider.py`, and the plugin routes.
  Execution requires separate opt-in after approval and all declared permissions
  are granted. Source is hash-checked, AST-restricted, size-limited, and sent only
  to the Windows Sandbox runner; the guest has no networking, no mapped host
  site-packages, and fixed CPU, memory, process, timeout, input and output limits.
  These limits and lifecycle behavior are repository-tested, not a live isolation
  certification.
- Live Windows Sandbox check on the current host: `WindowsSandbox.exe` exists,
  but DISM returned error 740 (elevation required), so the Windows feature state
  could not be verified. `systeminfo` only reported that a hypervisor is detected
  and did not provide the required firmware/VM-extension/SLAT evidence. The
  provider therefore reports unavailable and fails closed. No plugin code was
  executed in this host session.
- Headless `n8n execute --id=OqM8KUvJbPWB6Gpy` could not start because port 5679
  is occupied by the running n8n task broker. This is not a successful workflow execution.
- `git diff --check` passed.
- These checks do not certify the entire repository or n8n integration.

## Remaining integration gates
1. ~~Add an API-level authorization test through the app's real middleware and verify audit persistence in the intended runtime data directory.~~ Verified in `tests/test_mediator_service.py`.
2. R30: implementation and focused tests exist, but actual Windows Sandbox
   feature/virtualization readiness and isolated plugin execution remain unverified.
3. Execute the reconciliation workflow from n8n's running task broker/UI and verify the HTTP-node
   bearer path against the live bridge. The workflow has been imported successfully; execution
   remains unverified because the headless CLI broker conflicts with the running server.
4. Owner review and acceptance.

## W02 baseline
The documentation/requirements baseline remains closed as recorded in `W02_EXECUTION_CHECKPOINT.md`. The backend Mediator is now a bounded read-only prototype, not a fully operational autonomous Mediator and not repository-wide certification.
