# Local capability acceptance — 2026-12-16

These are five scoped, implemented capability entries in the 99-item registered inventory. This is not the full approved-product acceptance audit.

## Calendar management
The Operations calendar creates, lists, edits and cancels local events. Offset-aware timestamps are normalized to UTC; time-range validation, overlap reporting, capacity refusal and persisted cancellation are tested. Main Brain's previously placeholder calendar capability now reads the explicit bounded range from the authoritative store and rejects missing or invalid bounds. No natural-language mutation, external calendar sync, invitations, or recurring events are claimed.

## File and document management
The Memory workspace imports supported text/PDF into a bounded extracted-text catalog, searches, displays and renames the entries. The original source files are not modified. Atomic initialization, schema and retention validation, older-record search, and corruption refusal are tested. Unified Search and Main Brain knowledge retrieval now include bounded document metadata and redacted excerpts. This covers the local document catalog, not general-purpose OS file manipulation, binary original-file management, OCR or unrestricted document formats.

## Security monitoring and audit logging
System Observability reads a single hash-chain-verified local audit snapshot and bounded event metadata. Actual Brain coordinator denials are visible in the audit monitor. Integrity failures are surfaced without rewriting the log. This is local hash-chain consistency monitoring, not immutable externally signed logs, comprehensive OS threat monitoring, or proof of security.

## Knowledge improvement
Explicit review enables retrieval of local observations only while their linked verified memory evidence remains current. Withdrawal and changed source fingerprints exclude observations from eligible results. The Learning workspace and Unified Search expose eligible observations, and actual Brain knowledge retrieval uses them. Observations are not independently proven facts and do not change model weights, executable skills, permissions or policy.

## Performance optimization
The local inference gate rejects occupied-slot requests before redundant memory sampling, still samples headroom before admitting a new request and rechecks the slot. The deterministic acceptance test measures one telemetry sample for one admitted request and twenty occupied-slot deferrals. Rolling outcomes and completed-duration median are shown in Observability. The actual Windows telemetry/gate probe exercises the live host, not a heavyweight model benchmark. No global speedup, cross-process inference limit or automatic OS changes are claimed.

## Evidence
- Prior implementation regression on Windows: 70 backend tests passed, 1 skipped; 41 desktop component tests passed; production build and lint passed. Component tests mock HTTP.
- Shared desktop HTTP proxy: 4 Node tests and 3 Vite proxy tests passed. Narrow local endpoint routes and methods are allowlisted; this does not expand arbitrary execution permissions.
- 2026-12-16: 39 passed (12.83s) in Main Brain, search and knowledge regression. The public Brain state intentionally omits private execution result content; tests inspect the actual BrainService execution result separately and verify the public calendar request status.
- 2026-12-16: 17 passed (17.05s) in local capability acceptance. This includes a real loopback FastAPI server and the actual shared Electron/Vite Node HTTP proxy, multipart document upload, catalog rename/search, calendar storage and retrieval, audit summary, reviewed observations and host resource telemetry. No mocked backend was used for that HTTP probe. The suites overlap.
- Relevant local storage and HTTP paths were verified on Windows. Packaged Electron installation, complete user-journey UI automation, external provider/hardware verification and exhaustive approved-contract acceptance remain separate outstanding gates. No production data deletion, external provider credits, OS modifications, commits or pushes were required.
