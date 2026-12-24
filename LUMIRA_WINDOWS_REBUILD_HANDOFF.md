# LUMIRA WINDOWS REBUILD HANDOFF — Directive 20

Source commit: `915aa798b6b82aa2541e6d138117b52f4f5fc854` (`codex/w02-mediator-next`, pushed)

## Build results — PASS
- `npm run build` (tsc -b + vite): **PASS** — 107 modules, MediaPipe lazy chunk preserved
- `npm run dist` (electron-builder NSIS): **PASS** — Electron 42.5.1, win32/x64

## Output verification
| Item | Path | Detail |
|---|---|---|
| Installer | `lumira_desktop/release/Lumira Setup 1.0.0.exe` | 276,169,968 B, built 2026-12-21 17:56 |
| SHA256 | — | `d058767019707eaa094a9ebfc42a35cbb8dfcd412702840693be4959d74de5be` |
| Unpacked exe | `lumira_desktop/release/win-unpacked/Lumira.exe` | 232,360,960 B, built 17:54, valid PE |
| SHA256 | — | `8be3c4780cf0412f4b6d5ea7a7a3ddabae62f97595bfebcf286e1b4b6f48ad1d` |
| AI Settings backend | `resources/backend/app/services/personal/ai_model_settings.py` + `routes/ai_settings.py` | **present in package** |
| AI Settings UI | inside `resources/app.asar` | `AISettingsPanel` + `/ai-settings/status` strings confirmed |
| Previous release | `release/Lumira 1.0.0.exe` (Nov 2, 110 MB) | **preserved** |

Note: the prior day's `Lumira Setup 1.0.0.exe` was replaced by this rebuild (same filename) — it predated AI Settings; the Nov-2 installer remains untouched.

## AI Settings live verification (executed against real Ollama)
- Ollama reachable at 127.0.0.1:11434 ✓
- Installed models detected: `qwen2.5:1.5b`, `qwen2.5-coder:3b`, `moondream:latest` — all three recommended defaults present ✓
- RAM: 8,266 MB total / 2,210 MB available (psutil) — safety limits unchanged ✓
- **Chat connection test: real inference verified** — `inference_ok: true` on `qwen2.5:1.5b` ✓
- Vision test: `moondream:latest` listed ✓
- Persistence: select→store→reload verified in automated tests (18 backend tests passed earlier)

## Tests performed
- Backend: 18 passed (ai_model_settings incl. live Ollama cycle), 38 regression passed
- Desktop: 213/213 vitest, tsc clean
- Build: vite + electron-builder both clean (unsigned, as before)

## Remaining installation steps (owner)
1. Run `release/Lumira Setup 1.0.0.exe` — it will install alongside/replace per NSIS per-user setting; previous `Lumira 1.0.0.exe` installer preserved for rollback
2. Launch app → Workspace Settings → **AI model settings** panel → select chat/coding/vision models → Test connection
3. Optional: attach webcam/mic for camera + gesture features

## Known limitations
- Installer unsigned (no code-signing cert) — SmartScreen may warn
- GUI launch/acceptance not executable in agent environment; backend service-level verification done instead
- Coding-role model applies to coding-scoped provider instantiation; code-agent tasks currently share the chat provider path
- `run.py` packaged backend defaults `RELOAD=true` (dev convenience)

## Rebuild re-verification (second pass, same day)
- HEAD `84322bd` differs from built commit `915aa79` only by this handoff `.md` — **no source changes**
- `npm run build` re-run: **PASS** (vite + tsc clean)
- electron-builder package re-run was therefore unnecessary: the existing `Lumira Setup 1.0.0.exe`/`win-unpacked` were produced from byte-identical application source
- Previous release `release/Lumira 1.0.0.exe` (Nov 2) remains preserved

## Git
Handoff committed and pushed to `codex/w02-mediator-next` (Directive 20 §9 authorized push after fast-forward check).
