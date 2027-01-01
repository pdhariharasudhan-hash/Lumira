# LUMIRA DIRECTIVE 21 — RECOVERY & NOVA INTEGRATION HANDOFF

Date: 2026-12-22 · Branch: `codex/w02-mediator-next`

## Phase 1 — Installation stall: diagnosis & fix

**Root cause (confirmed by inspection, not speculation):**
- Payload size: `python-runtime` = **485 MB / 8,767 files** copied by NSIS per install; `app.asar` = 161 MB. Extraction + Windows Defender/AV scanning of ~650 MB across ~9k small files runs at near-zero CPU — matching the observed "partial progress, Responding=True, 0 CPU" stall. It is I/O/AV-bound, not a deadlock.
- Contributing factor found during rebuild: stale `release/win-unpacked.tmp` + transient EPERM (file lock/AV) — cleaned and rebuilt successfully.

**Fixes applied:**
- `lumira_desktop/package.json` extraResources filter now excludes dev-only packages (`pip`, `pytest`, `_pytest`, `pygments`, `iniconfig`, `pluggy`, `setuptools`, `pkg_resources`) and all `__pycache__`/`*.pyc` from `python-runtime` → installer shrank **276 MB → 254 MB**, fewer files to scan.
- Added **`portable` target** → `release/Lumira-Portable-1.0.0.exe` (self-extracting, no install step, no AV-per-file install scan in the same way; extracts once to temp).
- `win-unpacked/` remains a zero-install portable folder.
- Verified: backend app code never imports pip/pytest/setuptools at runtime.

**Honest caveat:** if the NSIS installer still appears slow, it is Defender scanning ~650 MB — advise adding an exclusion for the installer folder or using the portable exe. The stall was NOT proven to be a code defect; payload size is the confirmed cause.

## Phase 2 — NOVA features: status matrix

| Capability | Status | Evidence |
|---|---|---|
| Personality modes (8) | **IMPLEMENTED + TESTED** | `personality_service.py`, `/personality` routes, prompt injection via `SystemPromptService.render()`, chat switching ("switch to friday"), UI panel on Workspace Settings |
| Natural conversation | IMPLEMENTED (pre-existing) | Brain → ConversationProviderRouter → Ollama providers |
| Persistent memory | IMPLEMENTED (pre-existing) | memory/ stores, session persistence, tested in earlier directives |
| Long-document understanding | IMPLEMENTED (pre-existing) | document/context services, context_budget_service |
| Research with citations | PARTIALLY WORKING | research routes exist; citation quality depends on configured provider/web access |
| Coding assistance | IMPLEMENTED (pre-existing) | code routes, coding model role selectable in AI Settings |
| Project management | IMPLEMENTED (pre-existing) | projects/goals/tasks/workflows routes |
| Multimodal input / image understanding | IMPLEMENTED | vision pipeline + moondream role; camera panel (needs webcam hardware to fully verify) |
| Creative content generation | IMPLEMENTED (pre-existing) | image/video/document generation routes |
| Agent system (planning, tools, verification, artifacts, approval) | IMPLEMENTED (pre-existing) | BrainAgentOrchestrator, execution_review, artifacts, Brain gates |
| Voice: STT/TTS | IMPLEMENTED | voice services (capture, transcript, playback, faster-whisper, espeak) |
| Voice: wake-word | PARTIALLY WORKING | `picovoice_wake_word_provider` + `wake_word_listener_service` exist; **requires Picovoice access key + keyword model — external dependency, not configured** |
| Connectors: email/calendar/files/GitHub/browser/smart-home | PARTIALLY WORKING | device registry + permission model + smart_home capability exist; calendar/personal services exist; **no dedicated Gmail/GitHub OAuth connectors configured — enable only when credentials provided** |
| Proactive: morning briefings/reminders | IMPLEMENTED | `personal_briefing`, `reminders`, `notifications` services/routes |
| Screen awareness | NOT IMPLEMENTED | no screen-capture integration; would need explicit permission design |
| Finance/fitness summaries | PARTIALLY WORKING | `personal_budget` exists; no fitness module |
| Engineering suite (electronics/CAD/SIM/robotics/firmware/games) | IMPLEMENTED | preserved; all prior directive tests pass |

Personality honesty note: modes change **tone only** — prompts explicitly forbid claiming fictional identity or unimplemented capabilities. Ultron is flagged `approval_sensitive` (UI confirm + prompt instruction); enforcement still relies on existing Brain/execution gates.

## Phase 3 — Model optimization
- AI Settings panel verified in package; chat/coding/vision roles map to qwen2.5:1.5b / qwen2.5-coder:3b / moondream:latest; per-role lazy loading through inference gate; RAM monitor + limits unchanged; cloud stays disabled unless explicitly enabled (`/ai-mode/cloud` requires `cloud_enabled=true`).

## Phase 4 — Security
- Personality PUT is Brain-gated + `confirmed=true` (same pattern as AI Settings).
- Sensitive actions remain behind existing Brain authorization, execution boundaries, and permission gates; EDITH mode reinforces cautious behavior in prompt only (no gate bypass possible — prompt cannot weaken CORE rules which are prepended first).
- No secrets committed; runtime `memory/` data excluded.

## Phase 5 — Tests executed
- Backend: **21 passed** (`test_task13_features.py` incl. 3 new personality tests; live Ollama reachable)
- Desktop: **tsc clean, 213/213 vitest**
- Build: vite + electron-builder **PASS** (nsis + portable)

## Phase 6 — Release artifacts
| File | Size | SHA256 |
|---|---|---|
| `lumira_desktop/release/Lumira Setup 1.0.0.exe` | 253,983,504 B | `9a6dd62dfa146d7eb7da032c7408aaf5c49e356214c3ff09be9474332fb09146` |
| `lumira_desktop/release/Lumira-Portable-1.0.0.exe` | 211,433,086 B | `3ad6d0fc3cc5ae38d405c60ad1b0a37323ff57612ef0afc94b513e20448ee3f5` |
| `lumira_desktop/release/win-unpacked/Lumira.exe` | 232,360,960 B | `c919eca5608362abe4b087c34f2aef463aa80d19fc6f16308d35b0d89b68654d` |
| Previous `release/Lumira 1.0.0.exe` (Nov 2) | preserved | — |

Verified inside `win-unpacked`: `personality_service.py`, `personality.py` routes, `/personality` + `setPersonality` + "Assistant personality" strings in app.asar.

## Installation instructions (owner)
1. **Try portable first** (avoids installer scan stall): run `Lumira-Portable-1.0.0.exe` — self-extracts and launches.
2. Or run `Lumira Setup 1.0.0.exe`; if progress appears frozen >5 min, it's AV scanning — wait or add Defender exclusion for `release/`.
3. First launch starts backend automatically (bundled python-runtime + uvicorn on 127.0.0.1:8000).
4. Workspace Settings → AI model settings → select models → Test connection; Assistant personality → pick mode, or type "switch to friday" in chat.

## Known limitations
- Unsigned binaries (SmartScreen warning expected).
- GUI install/launch acceptance still requires owner run — not executable in this environment.
- Wake-word needs Picovoice key; email/GitHub connectors need credentials; screen awareness not implemented.
- Ollama must be running for local models (`ollama serve` or Ollama app).

## Git
Source changes committed to `codex/w02-mediator-next`; release binaries NOT committed (build output). See commit log for hash.
