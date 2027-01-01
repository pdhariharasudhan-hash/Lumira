# Checkpoint persistence hardening

- Retry only transient Windows file-sharing/lock violations during atomic replacement, with a bounded backoff. Permanent write errors remain failures and preserve the prior document.
- Cancel a newly launched diagnostic job if its durable checkpoint commit fails; do not cancel unrelated jobs.
- 15 focused persistence tests and the isolated checkpoint recovery regression passed. The combined desktop proxy and milestone-75 suite also passed on a separate recheck. An intermittent checkpoint HTTP 503 occurred in one combined test run; its precise underlying cause has not been established, so it is not considered fully resolved.
- Sandbox readiness on the development laptop is blocked: Docker is detected, but its daemon is unavailable. No isolation or physical-hardware capability is newly marked verified.

The verified inventory remains 85/99 (85.86%).
