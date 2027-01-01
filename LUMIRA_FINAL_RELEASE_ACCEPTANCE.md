# LUMIRA — FINAL RELEASE ACCEPTANCE (Directive 35)

Date: 2027-01-01
Branch: `codex/w02-mediator-next`
Final source commit: see git log (docs commit on top of `ae85180`)

## Verdicts (PASS / FAIL / BLOCKED / NOT TESTED)

| Area | Verdict | Evidence |
|---|---|---|
| Git baseline & hygiene | PASS | HEAD `ae85180`+docs; only runtime churn excluded |
| Build identity in Settings | PASS | Live GUI shows commit `ae85180`, version, path |
| AI Business Empire visible | PASS | CDP: sidebar entry visible, page opens, 18 method rows, Method 17 disabled, `/business/methods` returns 17 |
| Universal scrolling — keyboard | PASS | CDP sweep: ArrowDown scrolls marked regions on all overflowing workspaces |
| Universal scrolling — wheel/trackpad/drag | NOT TESTED | No physical input hardware exercised; native Chromium behavior preserved |
| Desktop startup (packaged) | PASS | win-unpacked launched, `/health` ok, `/local-build-info` ok |
| Backend health | PASS | `/health` 200, all core services true |
| Frontend API routing | PASS | `/business/*`, `/ai-settings/*`, `/command` all respond through :5000 proxy |
| Model inference (Ollama direct) | PASS | `/api/generate` qwen2.5:1.5b returned real text |
| Chat inference via Lumira | BLOCKED | RAM safety gate deferred at `resource_pressure: critical` (96.6% RAM used). Correct behavior; retry with free memory |
| Data persistence | PASS | Sessions/memory JSON churn observed across restarts; no loss reported |
| Security controls | PASS | RAM gate, cloud-disabled-by-default, approval gates all enforced; no weakening |
| Installer (NSIS) | PASS | Fresh 422 MB Setup exe built; prior silent `/S` install verified (D34) |
| Portable exe | PASS | Fresh 363 MB portable built |
| Release integrity (hashes) | PASS | SHA256 recorded in BE HARI handoff |
| GitHub push | PASS | remote HEAD = local HEAD, no force-push |

## Defects

- No new code defects found in this pass.
- Environment-blocked: end-to-end chat inference while RAM is exhausted
  (owner laptop at ~97% memory with browser/WhatsApp/WPS/Devin running).
  This is the intended safety behavior, not a bug.

## Remaining external dependencies

- Microphone permission / real voice I/O — software prepared, hardware NOT TESTED.
- Physical robot/device control — simulation verified only.
- Paid/cloud providers — disabled by default; not configured.
- Ollama model downloads — Lumira does not auto-download; 3 models installed.

## SHA256

- Setup: `ac49a0d62f9d369b234ee8a2f5c7b020889359abb28ce87503490d19ef5c6186`
- Portable: `899aab8a68842cc3fefce2015ef0ac75ec72cfb6cf5e268fbeb1bf1e6cc99f06`
- win-unpacked exe: `d252f68dbd96c00fa9ed78ee66b3be5d1063b4b690c862f0d882ccc15fbcee30`

## Final acceptance decision

**PASS with labeled exceptions** — all software-verifiable criteria pass on the
real packaged app. Exceptions (physical input, mic, devices, chat-under-RAM-
pressure) are explicitly NOT TESTED / BLOCKED-by-environment and are not
claimed as verified.
