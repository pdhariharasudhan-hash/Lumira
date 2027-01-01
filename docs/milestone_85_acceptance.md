# Lumira milestone 85 - scoped local acceptance

Five additional inventory entries have bounded local acceptance. The denominator is still 99; the percentage reflects this scoped inventory, not completion of every implementation implied by the original capability names.

| Inventory capability | Accepted scope |
|---|---|
| Wake-word detection | Actual cached Faster Whisper recognition of the Lumira greeting in an explicitly uploaded PCM WAV. Positive, non-greeting and silence cases passed. No always-listening microphone or activation of commands. |
| Multilingual speech recognition | Real CPU int8 tiny model, English and Spanish synthetic audio acceptance. Other selectable languages are not yet individually accepted. Transcription is approximate; no automatic execution. |
| Continuous voice interaction | A bounded temporary sequence of selected audio turns with actual transcription and context-dependent repeat-previous-note response, explicit stop/discard. No live streaming, microphone or autonomous action. |
| Universal supported-device communication | Authenticated same-laptop HTTP exchange with actual measured memory telemetry, persisted through the existing device gateway. Local software peer only, not universal external hardware connectivity. |
| Object recognition | Actual pixel-based recognition and bounding boxes for separated filled geometric shapes on white PNG, plus unknown-shape and empty-image handling. Educational images only, not general-purpose or robotic vision. |

A one-time memory threshold rule updates a software status indicator. Physical sensor/actuator integration, ESP32, Raspberry Pi, robot motion, and general OS sandboxing remain unverified. No physical hardware was controlled.

Acceptance on Windows:
- 24 backend tests passed (including the real speech model, contextual second voice turn, image recognition, authenticated local bridge, actual desktop HTTP proxy and earlier desktop/voice regressions).
- One legacy physical-device command test remains failing: the existing Main Brain rejects a generic set_led request with HTTP 409 rather than the expected unavailable-provider HTTP 501. The old command route and authority gate have not been weakened or changed for this milestone.
- 11 desktop component tests passed. Production build and lint passed; Vite chunk-size advisory remains.
- Voice tests stabilize resource guidance for their bounded real-model fixture, while production still uses the existing memory and pause gates. A locally cached tiny model is required; no automatic download.
- Source changes exclude runtime memory, personal recordings, model caches and temporary test data. Full packaged installer acceptance and external hardware testing remain pending.
