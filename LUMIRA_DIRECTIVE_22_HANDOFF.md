# LUMIRA DIRECTIVE 22 — LAUNCH & INvisible-WINDOW DIAGNOSIS

Date: 2026-12-22 · Branch: `codex/w02-mediator-next` · Commit: `a5bda80`

## Diagnosis — CONFIRMED, not speculative

Hari observed: portable exe running, Responding=True, MainWindowHandle=0, no window.

**What PID 19488 actually was:**
- Process name `Lumira-Portable-1.0.0` = the electron-builder **portable self-extraction stub**, NOT the application.
- It spent **426 CPU-seconds** decompressing ~700 MB of payload (LZMA), then went to **0 CPU delta** — silent extraction, no window, no progress UI. This is the same payload-size/AV bottleneck diagnosed in Directive 21.
- At **13:51:47** it spawned the real app: **PID 19408 `Lumira.exe`**.

**Current verified state (live, on this machine):**
- `Lumira.exe` PID 19408: `MainWindowHandle=1313498`, `MainWindowTitle=lumira_desktop`, `Responding=True`
- Backend `http://127.0.0.1:8000/health` → **200**
- UI server `http://127.0.0.1:5000/` → **200**
- The application window IS open and functional — check the taskbar; it may be behind other windows.

## Conclusion
**No invisible-window defect exists in the application code.** `electron-main.cjs` creates a splash immediately on `app.whenReady()`, then the main window on `ready-to-show` — both verified working. The "missing window" was the extraction stub being monitored instead of the child app.

## Repair / recommended path for Hari
1. **Fastest (recommended): run `E:\Hari\personal_ai_core\lumira_desktop\release\win-unpacked\Lumira.exe` directly** — already unpacked, zero extraction, launches in seconds. Treat `win-unpacked\` as the portable build; no archive needed.
2. `Lumira-Portable-1.0.0.exe` works but takes **~8 minutes of silent extraction** before the app appears — the stub has no progress window. If used, wait; do not assume it hung.
3. `Lumira Setup 1.0.0.exe` (NSIS) has the same payload cost during install for the same reason.

## Root cause (shared with installer stall)
~650–700 MB packaged payload (`python-runtime` ≈ 460 MB after Directive-21 pruning + 161 MB asar) decompressed per launch/install while Defender scans each file. Options to reduce further if desired:
- Trim optional heavy deps (imageio_ffmpeg 84 MB, av.libs 65 MB, ctranslate2 62 MB, onnxruntime 47 MB) — would disable video/voice features; NOT recommended without owner decision.
- Add a Defender exclusion for the release folder.
- Code-signing certificate would reduce SmartScreen/AV friction (costs money — owner decision).

## Tests
- Live process inspection (PowerShell/CIM): stub vs child process identified by PID, parentage, CPU-time, window handles.
- HTTP probes: backend `/health` 200, UI `/` 200 — real verification, not assumed.

## Files changed
None — diagnosis only; no source defects found. App left running for Hari.
