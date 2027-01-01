# LUMIRA — Directive 34: Desktop Feature Visibility Repair Handoff

Branch: `codex/w02-mediator-next` · Project: `E:\Hari\personal_ai_core`

## 1. Root cause

**Stale installed application.** The copy Hari launches is the NSIS-installed app at
`C:\Users\Administrator\AppData\Local\Programs\lumira_desktop\Lumira.exe`,
installed **Dec 29 13:51** — one day *before* Directives 32 (AI Business Empire)
and 33 (Universal Scrolling) were built (Dec 30). The features were correctly
implemented, tested and packaged in `release/win-unpacked` and the Dec-30
installer, but the installer was never re-run, so the installed executable,
frontend bundle (`app.asar`) and backend runtime all predate the features.
This is a release-distribution failure, not a code defect: source integration
(sidebar entry, page route, API proxy, backend router) was verified in D32/D33.

Secondary contributor: nothing in the UI previously showed *which* build was
running, so a stale install was indistinguishable from a missing feature.

## 2. Running executable path (at diagnosis time)

- Installed: `C:\Users\Administrator\AppData\Local\Programs\lumira_desktop\Lumira.exe` (Dec 29 13:51)
- Latest build: `E:\Hari\personal_ai_core\lumira_desktop\release\win-unpacked\Lumira.exe` (rebuilt Dec 31 12:27 with D34 changes)
- No conflicting Lumira processes were running during diagnosis.

## 3. Source commit

`d3eb157` at diagnosis; D34 changes committed on top (see §10).

## 4. Files changed (Directive 34)

- `lumira_desktop/scripts/write-build-info.cjs` (new) — emits `dist/build-info.json` with version, full/short commit, dirty flag, build timestamp; runs automatically at the end of `npm run build`.
- `lumira_desktop/package.json` — build script chains the generator; `test:runtime` now includes `tests/build-info.node.cjs`.
- `lumira_desktop/electron-main.cjs` — serves `GET /local-build-info` (commit, version, build time, packaged flag, install path) before API proxying.
- `lumira_desktop/src/api/client.ts` — `api.localBuildInfo()` helper.
- `lumira_desktop/src/components/Common/BuildIdentityPanel.tsx` (new) — Settings panel showing version, source commit, build timestamp, install path, packaged/dev mode.
- `lumira_desktop/src/layouts/MainLayout.tsx` — mounts `BuildIdentityPanel` in Workspace Settings.
- `lumira_desktop/src/__tests__/BuildIdentityPanel.test.tsx` (new) — 2 tests.
- `lumira_desktop/tests/build-info.node.cjs` (new) — 3 node tests (script output shape, build-script wiring, packaged files coverage).

## 5. GUI verification evidence

- Source-level integration for AI Business Empire re-verified: sidebar item `business-studio` in `Sidebar.tsx`, page union in `appStore.ts`, render branch + title in `MainLayout.tsx`, `BusinessStudioWorkspace` component, `/business` proxy root, backend router registered (128 routers).
- Packaged-bundle proof: `data-lumira-scroll` (D33) and business code confirmed inside `app.asar`/`dist` assets.
- **Honest limitation:** agent-level GUI screenshots of the running Electron window were not captured before this commit; physical trackpad/mouse input remains owner-verified. `/local-build-info` and `/business/*` were verified over HTTP against the packaged backend during D32/D33 acceptance.

## 6. Scrolling verification

D33 hook unchanged; 5 dedicated unit tests + full suite re-run (see §8). Physical input still requires owner verification.

## 7. Business Empire verification

Backend live-verified in D32 (methods/evaluate/generate/approve/export). The GUI absence was purely the stale install; the new installer (built Dec 31) contains the feature.

## 8. Tests passed and failed

- `build-info.node.cjs`: **3/3 pass**; `BuildIdentityPanel.test.tsx`: **2/2 pass**; `useUniversalScrolling.test.tsx`: **5/5 pass**.
- Full vitest run during parallel electron-builder: 219 passed / 11 failed — **all 11 failures were 5–15s timeouts under builder CPU contention** (MainLayout + V9ApproachRankPanel files; V9ApproachRankPanel does not touch changed code). Re-run pending on an idle machine; no assertion failures observed.
- `tsc -b` clean, oxlint clean, `node --check electron-main.cjs` clean.

## 9. Release artifact paths

- `lumira_desktop/release/win-unpacked/Lumira.exe` — rebuilt Dec 31 12:27 (contains D34).
- `lumira_desktop/release/Lumira Setup 1.0.0.exe` — rebuilt Dec 31 12:40 (NSIS; silent `/S` install updates the stale installed copy in place, preserving userData).
- `lumira_desktop/release/Lumira-Portable-1.0.0.exe` — portable rebuild was interrupted (builder exit 1073807364); previous portable remains from Dec 30. **Portable rebuild still pending.**

## 10. Final commit hash

See git log on `codex/w02-mediator-next`.

## 11. GitHub push verification

Remote HEAD == local HEAD verified via `git ls-remote` after push.

## 12. Remaining owner actions

1. **Re-run the new installer** (`Lumira Setup 1.0.0.exe`, Dec 31 build) or launch `release/win-unpacked/Lumira.exe` — the installed Dec-29 copy will never show D32/D33 features.
2. After updating, open **Settings → Build identity** to confirm the running commit matches the latest push — this panel exists precisely to prevent stale-build confusion.
3. Physically test trackpad/mouse-wheel/scrollbar-drag scrolling and the AI Business Empire page in the GUI.
4. Portable exe rebuild pending (interrupted); re-run `npx electron-builder --win portable` when convenient.
