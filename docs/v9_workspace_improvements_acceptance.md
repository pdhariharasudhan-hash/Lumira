# V9 workspace improvement and pointer navigation acceptance

- Built-in workspace settings only: width, lightweight visuals, opt-in swipe pad and bounded swipe threshold. Review is nonpersistent; apply requires confirmation, matching revision token and a valid change. Rollback appends a new revision preserving history. No source code, arbitrary paths, permission policies or external execution are modified.
- Workspace navigation responds only to enabled, matching primary pointer events inside the dedicated pad. Vertical motion, short swipes, cancelled gestures and mismatched pointer IDs do not switch views. Buttons remain available for keyboard users. Camera/hand recognition and physical-device tests are not accepted.
- New store participates in known-schema health checks and selected backup/rehearsal. UI loads saved preferences only on explicit request and retains mounted drafts.
- Backend: 28 passed including actual desktop proxy and backup. Final UI: 5 passed, including pointer event regression. Production build passed; lint 0 warnings/errors after separating helper exports. Vite large-bundle advisory remains.
- Scoped estimate 90.24% (34 implemented, 6 partial, 1 blocked). Safe self-improvement remains partial because configuration changes are not own-source patches.
