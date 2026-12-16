# Local reminders, notifications and preference reuse — 2026-12-15

## Scope
Scheduling and reminders: local offset-aware one-time reminders with explicit due checks, cancellation, and optional polling every 30 seconds while the Operations workspace is open. No closed-app OS alarm, recurrence, external calendar, email, or remote delivery is claimed.
Notifications and alerts: durable in-app notification inbox and reminder delivery, unread/read transitions, and explicit read-all control. Notification IDs for reminder delivery are deterministic so retry after an interrupted reminder write can reuse the existing inbox record. Capacity refusal leaves a reminder pending. Corrupt storage is not silently reset. Atomic JSON updates serialize writers within the process; cross-process exactly-once guarantees are not claimed. The legacy due GET endpoint remains for compatibility; the new UI uses POST /reminders/check-due.
User preference learning: explicitly taught, validated, persisted task-priority preference reused when a new personal task omits priority. The user can inspect, change, override per task, or remove the default; previous tasks are unchanged. This does not infer preferences from activity or alter model, policy, permissions, or execution authority. Scope is local user-confirmed preference reuse, not generalized automatic preference inference.

## Integration and tests
- Actual application routes and local JSON persistence: tests/test_reminder_notification_lifecycle.py and tests/test_preference_task_integration.py exercise scheduled delivery, cancellation, retry, idempotence with retained notification, concurrent due checks in-process, corrupt store refusal, read transitions, preference persistence and task defaults/overrides/reset.
- Desktop Operations workspace: ReminderInboxPanel and PersonalTodoPanel expose the controls via the actual typed API client. Component tests simulate HTTP responses; Windows API integration runs independently with actual storage.
- Reminder/core/notification/inventory regression: 15 passed (26.24s). Combined backend regression: 33 passed (35.82s).
- Prior reminder + MainLayout desktop regression passed, production build and lint exit 0.
- Packaged Electron verification and exhaustive full-project acceptance remain outstanding. No external provider calls or production-data modifications were required.
- Final desktop regression: 34 passed (94.42s); production build exit 0, lint exit 0 with zero warnings/errors. Preference UI save/reuse/override/reset and in-app reminder polling opt-in verified in component tests.
