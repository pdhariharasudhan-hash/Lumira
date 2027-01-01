# Milestone 88: scoped local acceptance

Two additional entries have limited, documented local acceptance; the original 99-entry inventory is unchanged.

- Sandboxing and isolation: verified browser-level isolation of generated revision previews, using a reconstructed trusted static page with archive integrity checks, restrictive CSP, sandboxed iframe, disabled camera/microphone/geolocation permissions, and Electron sandbox/context isolation with no Node integration. Actual native Electron acceptance confirms the frame loaded, has an opaque origin relative to the parent, and does not expose Node globals in the test renderer. Tampered content is rejected. This is NOT verification of the general OS/project-execution sandbox; Docker daemon remains unavailable.
- Sensor and actuator integration, including supported IoT automation: verified a one-shot local battery-sensor-to-visible-software-indicator rule. Windows GetSystemPowerStatus supplies real battery telemetry, the user confirms a bounded threshold, and the owned notes companion updates and returns the visible indicator state. A missing sensor fails closed, unrelated note text and word count are unchanged, and closing the owned companion invalidates the operation. This accepts the local sensor-to-UI output scope only, not external IoT or physical actuator control.

Acceptance: 8 backend tests passed, including native Electron and native Windows companion acceptance and actual desktop HTTP proxy; 6 UI tests passed; production build and lint passed (zero lint warnings/errors). Vite's bundle-size advisory remains. The scope does not include external hardware, live speaker recognition, general robotics, arbitrary program execution, or a packaged installer. Source commit excludes private runtime state.

Scoped verification: 88/99 = 88.89%. This meets the requested threshold of 88.87%, not 88.87 exactly, because the denominator is 99.
