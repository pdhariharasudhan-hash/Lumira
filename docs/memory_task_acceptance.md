# Memory evolution and personal task management — 2026-12-15

## Memory evolution
The Memory workspace correction form submits explicit bounded field corrections to POST /memory/evolve. Protected identity and verification fields cannot be overwritten. Original content is retained in audit history, corrected experiences lose verification, and dependent consolidated lessons are archived. Linked learning registry entries report changed or unavailable source evidence. Archived records are excluded from active retrieval. The full application integration test exercises the real route, persisted memory reload, lesson archival, and learning evidence revocation in a disposable Windows test directory. The initial test used a lesson shorter than the consolidation minimum; the corrected fixture passed.

## Personal task management
Operations includes a personal task list, with explicit create, priority, progress, status filter and blocker resolution. Tasks are user-managed and are not automatically executed. POST /todos, GET /todos, PATCH /todos/{id}/progress and POST /todos/{id}/resolve-blocker use the same durable service. Strict progress values, bounded text, record capacity and duplicate ID validation preserve data. Corrupt data fails closed without replacement. Blocked tasks cannot be completed until the blocker is explicitly resolved. Concurrent initialization and writes are tested within a process; cross-process transaction guarantees are not claimed.

## Acceptance
Windows backend regression: 27 passed in 17.87s, including actual application routes and persisted records. Desktop component and MainLayout regression: 37 passed in 92.23s, production build and lint exit 0. The desktop component tests mock HTTP; backend routes and storage run separately on the same Windows machine. Git diff check exit 0. Packaged Electron and exhaustive project acceptance remain outstanding. Scope is limited to local memory evolution and personal task management.
