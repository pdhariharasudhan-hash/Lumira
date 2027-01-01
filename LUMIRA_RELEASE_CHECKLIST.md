# Lumira Release Checklist

**Updated:** 2026-12-19
**Target:** Local Private Personal AI Operating System (Windows 11, 8 GB RAM)
**Branch:** `codex/w02-mediator-next`

## Verification Status

- [x] **Existing project preserved (no rebuild from scratch)** — `E:\Hari\personal_ai_core` extended in place; pre-existing runtime JSON files preserved untouched.
- [x] **Rollback branch checkpoint created** — `backup/pre-master-integration-20261219` at `d85c8d9`.
- [x] **Unmerged sibling worktrees reconciled cleanly** — merged `codex/lumira-voice-ui-parallel` (`c33e4b0`) and `codex/lumira-builder-session-20261219` (`eafdec0`) with zero conflicts.
- [x] **Python AST scan** — 828 files scanned across `app/` and `tests/`; 0 syntax errors (2 pre-existing Windows ACL-blocked `__init__.py` files documented).
- [x] **Backend starts & serves live HTTP API** — `uvicorn app.main:app` started on `127.0.0.1:8000`; `/health`, `/ai-mode`, `/core/features`, `/resources/runtime`, `/plugins`, `/artifacts/stats`, `/projects`, `/capabilities/phase-zero`, `/development/local-worker/status` all returned HTTP `200`.
- [x] **Ollama local model runtime reachable** — `127.0.0.1:11434/api/tags` returned `qwen2.5-coder:3b` (1.93 GB) and `moondream:latest` (1.74 GB).
- [x] **Main Brain pipeline rejects unauthorized/blocked operations** — verified across `test_main_brain_authority_routes.py`, `test_specialized_route_authority.py`, `test_pipeline_guard.py`, `test_lumira_core_brain.py`.
- [x] **Fixed Brain false-409 bug for `image.analyze`, `image.analyze_artifact`, `plugin.execute`** — verified by 89/89 passing backend tests.
- [x] **Fixed corrupt `tests/test_local_development_worker.py`** — replaced pasted markdown with 3 real tests (state store, queue seeder, Git worktree checkpoint/rollback); 3/3 passed.
- [x] **Desktop lint passes with 0 warnings / 0 errors** — `oxlint` on 160 files.
- [x] **Desktop runtime & API proxy tests pass** — `test:runtime` (9/9) and `electron-api-proxy.node.cjs` (4/4).
- [x] **Desktop TypeScript + Vite production build passes** — `tsc -b && vite build` exited `0` in 606ms (19 code-split chunks).
- [x] **Desktop Vitest targeted merged suite passes** — 10 test files, 44/44 passed (`--maxWorkers=1`).
- [ ] **Remaining Brain route-operation audit** — `image.generate`, `web.fetch`, `electronics.plan`, `electronics.bom_template`, `voice.transcribe`, `goals.list` flagged as blocked by software-stack requirements when invoked via `run_through_main_brain` without a parsed command phrase.
- [ ] **Windows Sandbox OS isolation acceptance** — **BLOCKED** by host free RAM (`1.51–2.48 GiB` < `3.00 GiB` required). Keep terminal & autonomous generated-code execution fail-closed.
- [ ] **Fresh Electron NSIS installer & `win-unpacked` rebuild** — **PENDING / DEFERRED** (existing `release/win-unpacked/Lumira.exe` & `Lumira Setup 1.0.0.exe` are from 2026-12-03; `Desktop\Lumira.lnk` points to `acceptance-install-20261110\Lumira.exe`). Rebuild with `npm --prefix lumira_desktop run dist` once adequate RAM/disk headroom is free and verify launch, shortcut, restart, and data preservation.
- [ ] **Live local-model inference quality & multilingual benchmark (EN/TA/mixed/HI)** — **PENDING**.
- [ ] **Physical voice hardware (mic/speaker/wake-word/Tamil STT/TTS)** — **PENDING / HARDWARE**.
- [ ] **Physical electronics/robotics hardware integration (ESP32/Pi/Pico)** — **PENDING / HARDWARE**.
- [ ] **Full V1.0 14-module weighted score calculation** — **NOT YET COMPUTED** (requires criterion-level sandbox & live acceptance evidence).
- [ ] **Authorized GitHub push** — verify remote & push committed source-only changes (excluding all runtime JSON, temp dirs, and owner data).

## Go / No-Go Summary

- **Development & local-first API/UI build:** **READY** (all tested suites passing, zero build/lint/syntax errors).
- **Full autonomous OS-sandboxed execution & final Windows installer release:** **NOT READY** until host RAM allows Windows Sandbox verification and the 2026-12-19 source is repackaged into a fresh Electron build and shortcut-verified.
