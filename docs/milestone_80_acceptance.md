# Lumira milestone 80 - scoped local acceptance

Five additional capabilities were implemented and tested on the Windows development host. The original inventory denominator remains 99. Each capability below is verified only in its described scope.

| Capability | Verified local scope |
|---|---|
| Windows application control | Explicitly start, reconnect to, and close Lumira's own visible Tk notes companion. Acceptance checks native Windows handle, visibility and actual owned process ID with Win32 APIs. |
| Application interaction | Set notes and invoke the actual companion word-count button; verify the displayed result. Only the owned window is accessible. |
| Desktop observation and understanding | Explicit semantic inspection of the owned native window, widget roles, visibility, enabled state, text and displayed count. No screen capture or inspection of other applications. |
| Desktop automation | Explicitly reviewed typed sequences of note editing, button invocation and assertions, with prevalidation, capacity limits and stop-on-failure semantics. No arbitrary commands or input injection into other windows. |
| Git, build, testing, and deployment management | Build escaped static study HTML from bounded plain text, create actual source and release Git commits in a temporary isolated repository, verify HTML and history bundle, save a ZIP and serve a local CSP-sandboxed preview. Acceptance restores the Git bundle into a separate repository and verifies the release commit and page. No arbitrary project code, external deployment or remote push. |

Acceptance on Windows:
- 20 backend tests passed including the real native window lifecycle, actual Git commit/history restoration, actual HTTP desktop proxy and regression suites.
- 11 desktop component tests passed including the new companion/release panel.
- Production TypeScript/Vite build passed and lint passed with zero warnings/errors.
- The HTTP transport test stabilizes resource guidance only in the test fixture to avoid transient low-RAM false failures, while preserving actual telemetry and separately testing production resource deferral. The initial run encountered resource pressure and the native launch required a Windows venv launcher PID fix.
- Vite bundle-size advisory remains. Packaged Electron installation, third-party application control, arbitrary desktop observation, external deployment and autonomous software development are not accepted by this milestone.
- Source commit excludes private runtime memory, generated artifacts and test scratch folders.
