# Lumira Personal OS v2 ? first three feature expansion

## Implemented local scope

1. Long-term memory: durable, user-confirmed conversation notes, goals, projects, preferences, habits, events and study records; keyword-ranked cross-session retrieval when the record is explicitly recall-enabled; user-tagged knowledge graph; explicit confirmation before removing a saved record. No passive capture or inferred personal facts.
2. Daily briefing: saved calendar events, today's deadlines, overdue work, recorded workflow progress, goal progress, study-topic suggestions and reminders, calculated from existing local stores. The desktop checks in after 7 AM local time while it is open; a persistent notification identifier prevents duplicate daily notifications across restarts. A user can pause automatic check-ins.
3. Accountability: add/change/clear deadlines on existing tasks, detect overdue tasks and goals (excluding completed/cancelled/paused records), suggest manageable recovery steps, and deliver a bounded daily follow-up when overdue records exist. No automatic rescheduling, punitive messaging or task mutation.

The new panel is available in Operations. Recalled memory is local unless the user has configured a cloud chat provider, in which case recalled context can be included in a provider request. Explicit notes are not a complete automatic archive of every conversation. The scheduler does not run after Lumira closes or the computer shuts down. Project percentages describe recorded workflow tasks only.

## Verification

- Initial focused backend batch: 12 passed (personal OS, tasks, reminders and calendar).
- Expanded personal OS and real desktop-to-FastAPI loopback integration: 4 passed.
- Desktop panel and scheduler: 3 passed.
- TypeScript/Vite production build and lint: exit 0. Existing bundle-size advisory remains.
- No new provider permissions, destructive automation or external integrations were enabled.

## Completion accounting

These are v2 improvements in already-verified memory, workflow, calendar, task, reminder and notification areas of the existing 99-capability inventory. They do not establish five additional distinct original capabilities. Do not promote the original count from 65/99 (65.66%) merely for implementing these extensions. Remaining original capabilities require their own acceptance evidence.
