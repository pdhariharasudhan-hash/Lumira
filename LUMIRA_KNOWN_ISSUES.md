# Lumira Known Issues and Blockers

**Updated:** 2026-12-19
**Repository:** `E:\Hari\personal_ai_core`
**See also:** [`docs/technical_debt.md`](docs/technical_debt.md)

## Active Release Blockers

1. **Windows Sandbox host-memory gate (`windows_sandbox_host_memory_low`).**
   Host has 7.70 GiB total physical RAM; observed free RAM during this session ranged from 1.51 GiB to 2.48 GiB, below the 3.00 GiB minimum (2-GiB guest + 1-GiB host reserve). Do not bypass this gate.
2. **Project terminal and autonomous generated-code execution remain fail-closed.**
   Real production-route Windows Sandbox guest execution and isolation boundaries remain unverified until host free RAM reaches at least 3.00 GiB and owner approval is given.
3. **Stale packaged Windows executables and desktop shortcut.**
   - `lumira_desktop/release/win-unpacked/Lumira.exe` (221.6 MB) was built on **2026-12-03** (16 days behind current source).
   - `lumira_desktop/release/Lumira Setup 1.0.0.exe` (205.11 MB) was built on **2026-12-03**.
   - `C:\Users\Administrator\Desktop\Lumira.lnk` still points to `acceptance-install-20261110\Lumira.exe` (**2026-11-10**).
   - `lumira_desktop/dist/` was rebuilt cleanly on **2026-12-19**, but a full `electron-builder` NSIS repackage was deferred while host free RAM was 1.59 GiB to avoid OOM and preserve the existing working install.
4. **Full 14-module V1.0 weighted acceptance score is not yet computed.**
   Only the legacy phase-zero inventory reports a score (`88/99 VERIFIED, 11 BLOCKED`). Under the evidence policy, mocked or host-side diagnostics do not promote V1.0 criteria to `VERIFIED`.

## Environment & Repository Issues

5. **Two unreadable `__init__.py` files (Windows ACL `PermissionError`).**
   - `app\services\response\__init__.py`
   - `app\services\search\__init__.py`
   Detected by the 828-file AST scan; ACLs were intentionally not altered.
6. **Legacy `.bak` backup files and 148 temp pytest directories in repo root.**
   - Backup files exist under `app/routes/` (`command.py.*.bak`, `goals.py.*.bak`, `sessions.py.*.bak`, `workflows.py.*.bak`) and `app/services/brain/`.
   - Historical `Lumira_pytest_*` / `_pytest_*` directories sit in the repo root (and some worktrees/dirs such as `LuxV11_*`, `_office_pytest_tmp`, `_phase2_pytest_tmp`, `_sandbox_provider_pytest_tmp` report Windows `Permission denied` in `git status`). Left untouched to preserve owner data.
7. **Other declared non-coding route operations need Brain audit.**
   This session fixed `image.analyze`, `image.analyze_artifact`, and `plugin.execute` in `ConstraintModule` / `PlannerModule` / `PlannerService` / `PlanRegistry`. The diagnostic probe also showed `image.generate`, `web.fetch`, `electronics.plan`, `electronics.bom_template`, `voice.transcribe`, and `goals.list` returning `Planner blockers unresolved.` when invoked via `run_through_main_brain` without a recognized `CommandParserService` phrase. Audit each against existing negative-authorization tests before expanding the allowlist.
8. **`requirements.txt` vs installed optional dependencies.**
   `sounddevice 0.5.6`, `python-docx 1.2.0`, `openpyxl 3.1.5`, and `python-pptx 1.0.2` are installed in `.venv` (Office libs are pinned in `requirements-office-documents.txt`, not `requirements.txt`). Keep documented for clean rebuilds.
9. **Vite main chunk size warning.**
   `dist/assets/index-Waob9i56.js` is `658.59 kB` (`169.77 kB` gzipped), triggering Vite's 500 kB chunk warning. 19 panels are already code-split.

## Hardware, Provider & Acceptance Gaps

10. **Live local-model inference quality not yet benchmarked.** Ollama is live at `127.0.0.1:11434` with `qwen2.5-coder:3b` (1.93 GB) and `moondream:latest` (1.74 GB), but live multilingual (English/Tamil/mixed/Hindi) reasoning and vision accuracy benchmarks remain pending.
11. **Voice hardware acceptance pending.** Real microphone recording, speaker playback, wake-word (`openWakeWord` / Picovoice), continuous listening, and Tamil STT/TTS quality remain unverified on physical hardware.
12. **External hardware/robotics untested.** ESP32, Raspberry Pi, Pico, cyberdeck, and smart-home integrations remain planning/adapter surfaces without connected hardware verification.
13. **Closed-app scheduling unavailable.** Reminders and tasks persist across restarts, but no background OS daemon fires alarms while Lumira is closed.
14. **Single-process worker admission gate.** `local_execution_gate.py` coordinates `AgentManager` and `WorkflowEngine` inside one FastAPI server process; it is not a distributed multi-process lock.
15. **Remote Git push not yet synchronized with today's merges/fixes** until authorized remote push succeeds.
16. **Pre-existing dirty runtime files preserved.** `data/project_memory.json`, `memory/activity_feed.json`, `memory/artifact_index.json`, `memory/cognitive_sessions.json`, `memory/command_history.json`, and untracked `artifacts/reports/*.json` remain unstaged and untouched.
