# Project terminal: verified Windows Sandbox integration

## Runtime gate (December 2026)

The generated-project terminal is **disabled by default**. On Windows, an
owner can explicitly opt in before starting Lumira by setting
`LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED=1` in Lumira's process environment.
This configuration alone does **not** unlock execution. The runtime creates a
concrete `WindowsSandboxProvider` and checks its availability before every run.
Non-Windows hosts and all other environment values remain disabled.

The command endpoint also requires Main Brain authorization and explicit
per-command project trust confirmation. Requests for an unavailable sandbox
fail closed before Main Brain execution. A ready sandbox never bypasses
Main Brain. The service rechecks sandbox availability at dispatch to avoid
using a stale UI readiness result.

The feature registry uses the same opt-in and verified availability gate.
To activate the terminal feature, the `projects` dependency must also be
enabled. Activation never allows an unverified sandbox. The POST route also
requires the terminal feature to be **persistently enabled**; enabling the
environment flag is insufficient. It checks activation both before and after
Main Brain authorization, rejecting requests deactivated during authorization.
Concurrent deactivation immediately after the final check remains a potential
race to assess in a future transactional lifecycle audit.
The GET commands route reports `terminal_feature_not_enabled` when the VM is
available but the feature has not been activated. Restart Lumira after
changing the process environment so the desktop and API share the same
startup configuration.

## Command and output limits

Supported project checks are `pytest`, `compileall`, `npm_test`, and
`npm_build` on a generated project version. No arbitrary shell commands are
accepted. The Windows provider enforces command matching, a 120-second maximum
runner timeout, a 5,000-file / 250-MiB source snapshot ceiling, and bounded
output. Project sources are copied to a disposable guest rather than run in
the original project folder.

The guest configuration disables networking and peripheral redirection and
requires a bounded Windows Job Object. Before reporting readiness, the provider
also checks available physical RAM and requires the configured guest memory
plus a 1-GiB host reserve. Missing memory telemetry or insufficient headroom
fails closed with an explicit readiness reason. On Windows hosts where
`systeminfo` suppresses firmware/SLAT details because a hypervisor is already
running, the explicit hypervisor-detected result is accepted; otherwise the
individual virtualization markers must all report `Yes`. The provider checks guest
results and shutdown evidence; it rejects missing attestations. A prior
provider-level Windows Sandbox smoke test is recorded in `HANDOFF_CURRENT.md`.

## Frontend integration

The `terminal/commands` API returns `commands`, `execution_enabled`,
and `reason`. The React development panel reads the nested command map,
shows a real readiness message, and only enables action buttons when the
backend reports a verified sandbox, a project/version is selected, and no run
is active. The user receives a confirmation prompt before any command and
a visible error notice if Main Brain or the provider rejects the request.

## Verification and remaining release limitations

Automated negative tests check default-off, unavailable provider, denied
activation, and unauthorized route behavior. Positive tests mock the provider
readiness, feature activation, and Main Brain authorization; these do not prove
a physical VM launch. A full end-to-end Windows Sandbox run via the *production*
FastAPI route, a packaged Electron installation, restart persistence, and
isolation/security acceptance must still be independently verified before
declaring the terminal release-ready.

On December 8, 2026 the authorized Windows host had only about **0.92 GiB
free RAM** after test execution. A read-only provider readiness probe returned
`available=False`, `reason=windows_feature_check_failed`; no guest was launched,
and the feature was deliberately left disabled. An earlier November 10,
2026 provider-level guest check does not establish that the new production
route works. The cause of the current Windows feature-check failure requires
investigation without changing OS settings without owner approval. Never treat an API flag or mocked
status as proof of OS isolation.

Development history and fresh commands/results are in `LUMIRA_HANDOFF.md`.
