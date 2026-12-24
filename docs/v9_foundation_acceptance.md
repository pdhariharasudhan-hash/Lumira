# V9 foundation acceptance

The first expansion batch extends the existing Lumira desktop application, without changing the original 99-capability inventory.

- Universal command center aggregates existing local tasks, projects, workflows, model/provider registration, notifications, activity, memory counts and project spaces, health, and resource metrics. Sections fail independently. No external provider calls are performed.
- Reviewed context import accepts structured summaries, preserves source and historical labels, previews exact records, flags duplicate titles/text and conflicting text, rejects stale or altered previews, and commits only explicitly selected ready records. Existing PersonalMemory records remain compatible. Imported project memories are excluded from automatic conversation recall and daily study suggestions.
- Scoped project search, explicit correction with provenance, and deletion use the same durable memory store. The user must enter or supply reviewed summaries; raw chat-export extraction, cross-project recall, and memory export UI are not part of this batch.
- First-pass audit: 41 feature families from V9, with conservative statuses, relevant files, gaps, dependencies and priority. See docs/v9_expansion_audit.md. A file's existence is not proof of full acceptance.

Acceptance on the Windows development host:
- 23 backend tests passed: new import/dashboard tests, Personal OS regressions, actual desktop HTTP proxy, and original inventory tests.
- 5 desktop component tests passed. An initial UI assertion failed because the console encoding changed a dash in a label; the accessible label was fixed and all tests passed on rerun.
- Production build and lint passed, zero lint warnings/errors. Vite chunk-size advisory remains.
- Original scoped inventory remains 88/99 (88.89%); V9 is tracked independently.
- No personal context from the supplied directive was automatically persisted or committed. No new external connectors or permissions enabled. Full V9 implementation and packaged installer acceptance remain pending.
