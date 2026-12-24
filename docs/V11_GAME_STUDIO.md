# Lumira V11 · Game Studio

Open Games in the V9 workspace selector. The initial Tideway build is playable without a model. Click Start drive, steer with the arrow keys or A and D, accelerate with W, brake with S, pause with P and restart with R. Touch controls support simultaneous steering and throttle. Reach the marked distance before losing three hearts. Rings are optional.

## Design and resume

Start with “Make a blue car race through a rainy city at night, 900 m”. Try “remove traffic” or “snowy forest, seed 27”. The rules compiler edits the current design. It supports coast, city or forest, clear weather, rain or snow, day, sunset or night, four paint colours, three difficulty settings, 300–5000 metres and seeds 1–99999. Six alternatives reuse the current configuration. Unknown details in a mixed request can be ignored. Inspect Build settings before exporting.

For model assistance first select an installed local model in Lumira, then opt in and confirm the brief. The existing selected local provider and inference gate are reused. No cloud fallback occurs. The output must satisfy the bounded Track schema. Model text cannot supply scripts, filesystem paths or URLs.

Save revision writes the name, settings, time, identifier and parent to the existing atomic storage service under memory/v11_game_garage.json. Brief text and AI replies are not persisted. Load projects restores a revision. The store has a 200 revision limit. Protect this file as private local data. It is outside the V9 selected-backup list. Export playable HTML produces a single offline file for browser use. No account, install, network assets, external publishing or new package is required.

## Architecture and checks

The Python creation routes use /v9-creation/games and /v9-creation/games/design. Desktop proxy rules allow the listed methods only. GameStudio.tsx validates the settings again and compiles the trusted road.html template into a sandboxed script-only preview with a restrictive content security policy. The original art, sound effects, physics, sky and traffic are procedural. This is one 2D perspective racing engine. It does not run model-generated code.

From the root run python -m pytest -q tests/test_v11_game.py tests/test_v11_game_routes.py. From lumira_desktop run npm test -- src/game/GameStudio.test.tsx, npm run build, npm run lint and the installed Electron executable with tests/road-smoke.cjs. The smoke test opens a hidden sandboxed game window, tests drawing, controls and outcomes, then exits. It does not use a microphone, camera or external account.

## V11 scope review

- IMPLEMENTED for the tested scope: browser racing template, rule-based track creation and changes, interactive controls, weather, collisions, victory and loss, revision API and HTML generation.
- PARTIALLY IMPLEMENTED: 3–8 conversation, personal memory and provider routing retain existing services. 17–37 use existing project, research, study, coding, planning, automation and CAD tools. 38–48 ship one game workflow. 49–69 retain existing workspaces, checks, backup, privacy, learning and tool policies. None of these groupings imply full end-to-end coverage.
- EXPERIMENTAL: 9–16 microphone capture, camera motion and avatar interaction, 61 and 66 inventory and external sensor workflows. Motion tracking is not finger tracking.
- PLANNED: general 3D worlds, arbitrary game mechanics, coordinated specialist game agents, native mobile builds, expanded app adapters and full automatic repair.
- BLOCKED for live acceptance: installed model performance, account-based services, telephony and physical hardware require appropriate devices, configured credentials or explicit permission. No video features are inferred.
- Sections 0–2 and 70–73 guide architecture, privacy, release checks and evidence. Keep personal directives, local runtime stores, credentials and test output out of Git.
