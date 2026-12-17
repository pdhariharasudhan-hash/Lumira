# Reviewed privacy and local diagnostics

Provider consent review is revision-token checked. The explicit restrict action sets Offline mode and revokes cloud consent atomically, then the existing centralized provider gate denies future external calls. Separate explicit autonomous permission revocation uses the existing service. Neither action stops already running work or removes external copies. Existing memory controls remain unchanged.

Synthetic inference probe sends only the fixed test prompt to the fixed loopback endpoint on the selected server, after explicit confirmation, model listing, centralized provider authorization, resource guidance, and shared local inference gate. Provider-reported usage is optional and filtered; no spending is calculated. HTTP fixture and denied/paused paths tested. No actual installed model response is claimed.

Local role review coordinates fixed diagnostic checks by three named roles, stops on failure and reports actual results. This is not independent model agent coordination.

Final backend suite: 38 passed, including actual desktop proxy. UI: 5 passed. Production build and lint passed, 0 lint warnings/errors. Duplicate variable in added proxy regression corrected before final pass. Bundle remains above Vite chunk advisory.

Scoped family score: 81.71%; original inventory unchanged. No runtime data staged.
