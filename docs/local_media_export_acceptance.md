# Local media and project export acceptance — 2026-12-16

Five scoped capability entries: speech generation, audio generation, original music generation, 3D model generation, and desktop file operations.

- Speech: real installed Windows English SAPI voice, Main Brain verification, provider policy, WAV output, saved artifact and explicit audio controls. Both voice playback and Creator narration routes verified. Tamil/mixed speech quality, physical speaker output and other voice providers are not verified.
- Audio: bounded 1–3 second synthesized sound effects with fade envelopes, WAV artifacts, preview and download. No learned sound model, real-world audio sampling or automatic playback.
- Original music: three original synthetic note patterns with bounded tempo/repetition, actual rendered WAV and explicit playback/download. Not a general composition model, existing-song reproducer or music licensing guarantee.
- 3D: cube, square pyramid and triangular prism with bounded scaling, valid OBJ vertex/face data, wireframe preview, saved/downloadable artifact. No arbitrary geometry generation, CAD, manufacturing or external modeling tools.
- File operations: explicit local ZIP copy of eligible top-level generated project text files, exact source bytes retained, bounded file count/size, supported text extensions and known credential-name/assignment exclusions, no source edits or execution. No arbitrary filesystem management or complete secret detector. Project selection and file path checks are not an OS sandbox.

Main Brain uses exact registered plan descriptions for these bounded routes, without removing verification or provider-policy checks. These plans do not themselves authorize arbitrary command execution. Actual routes validate their inputs before generation and artifact persistence.

## Evidence on Windows
- Real SAPI probe: 51,579 frames, 22,050 Hz mono.
- Initial focused regression: 19 passed. A missing registered plan initially blocked local media; exact route-specific planning support was added. A desktop matcher incompatibility was corrected.
- Final backend regression: 34 passed in 28.53 seconds, including actual SAPI voice and narration, WAV frames, OBJ topology, project ZIP exact bytes, exclusion of synthetic secret fixtures, voice/session and Brain regressions, and the real shared Node desktop proxy against loopback FastAPI with actual SAPI. The initial combined proxy probe timed out under concurrent test load; rerun with bounded longer test timeouts passed.
- Final desktop regression: 34 passed; production build and lint exit 0, lint zero warnings/errors. Vite main bundle size warning remains. UI component tests mock HTTP; the real proxy is tested separately.
- Full packaged Electron acceptance, broader capability scope and whole-contract acceptance remain outstanding. No external provider credits, untrusted generated execution, changes to production permissions, git commit or push.
