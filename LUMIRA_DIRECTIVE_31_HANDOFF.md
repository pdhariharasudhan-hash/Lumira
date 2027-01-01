# LUMIRA — DIRECTIVE 31 HANDOFF
## Unified Ollama Service Management

Date: 2026-12-30 · Branch: `codex/w02-mediator-next`

## What was built

One unified Ollama manager — no separate auto/manual managers.

- **`lumira_desktop/ollama-manager.cjs`** (new): authoritative state for
  control mode, service state, ownership, API connectivity, selected /
  loaded models, RAM, inference state and last error. Wraps the existing
  `ollama-runtime.cjs` lifecycle (process ownership unchanged: Lumira only
  ever stops a child it spawned; external Ollama is never killed).
- **Modes** — `auto` (ensure on launch + 15 s bounded recovery monitor),
  `manual` (explicit Start/Stop/Restart, no auto-start), `off` (blocks
  local inference start, stops only Lumira-owned server, never touches
  external). Persisted to `userData/ollama-manager.json`.
- **HTTP API** on the existing `:5000` server (handled in Electron main
  before the backend proxy):
  `GET /local-ollama/status`, `POST /local-ollama/mode`,
  `POST /local-ollama/start`, `POST /local-ollama/stop`,
  `POST /local-ollama/restart`, `POST /local-ollama/retry`.
- **Top-nav indicator** `OllamaStatusIndicator` in the workspace topbar:
  green `Ollama Ready` / yellow `Ollama Starting` / red `Ollama Offline` /
  gray `Ollama Disabled` — color + text label. Click opens a control
  panel with Service, Control mode, Ownership, API, Selected model,
  Loaded model, RAM, Last error plus mode buttons and
  Start/Stop/Restart/Retry (Stop/Restart require confirmation).
- Live updates: renderer polls status every 5 s (paused when the window
  is hidden) and refreshes on focus; the manager monitor recovers
  automatically in auto mode.

## Verified live in packaged win-unpacked

- Auto launch: `{"mode":"auto","service":"running","ownership":"lumira",
  "api":"connected","pid":12084,"managed":true}` — Lumira spawned and owns
  `ollama serve`.
- Manual mode → confirmed stop → `service:"stopped"`, ownership `none`;
  stop without `confirmed:true` → `confirmation_required`.
- Off mode → start refused (`code:"disabled"`); external services
  untouched (node-tested).
- Restart persistence: set `manual`, restarted app → mode stayed
  `manual`, Ollama stayed stopped (no auto-start), then manual Start
  brought it up (`pid:1436`).
- Real inference: `qwen2.5:1.5b` generate returned `LUMIRA_OK`;
  `loaded_models` updated live to `["qwen2.5:1.5b"]`.
- RAM reporting live: 354 MB free with model loaded / ~1.2 GB idle.

## Tests

- `ollama-manager.node.cjs`: 10 tests — all pass (auto start, manual
  gating, off-mode protection, external-service protection, confirmation
  gate, restart, persistence, status fields, error visibility).
- `ollama-runtime.node.cjs`: 7 tests still pass (added `ownedStatus`
  export only).
- `OllamaStatusIndicator.test.tsx`: 5 tests pass (labels, panel fields,
  mode POST, stop confirmation).
- `MainLayout.test.tsx`: 27/27 pass.
- `tsc -b` clean, `oxlint` clean.

## Packaging fix found during verification

`ollama-manager.cjs` was initially missing from `package.json` `files`,
so the packaged main process crashed on `require`. Added; verified
`\ollama-manager.cjs` inside `app.asar` and the packaged app booted.

## Honest limits

- `inference_active` is `null` — Ollama exposes loaded models (`/api/ps`)
  but not per-request inference state; the UI shows loaded models instead.
- External Ollama (started outside Lumira) is reported as
  `ownership:"external"` and can never be stopped by Lumira.
- RAM on this machine is tight (~1.2 GB free idle); inference works but
  large models may hit the existing memory-safety deferral.
