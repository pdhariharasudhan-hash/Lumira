# V9 local model management acceptance

Reviewed selection of a listed local model uses fixed Ollama or LM Studio loopback endpoints, existing provider policy and shared inference gate. No automatic downloads, arbitrary URLs or new permissions. Clear selection to restore legacy configuration. Normal conversation routing and fixed HTTP contract tested with fixtures, not a live installed model. Cloud denial mapping corrected to 403.

Explicitly opt-in synthetic probe metadata only: provider type, outcome, elapsed time and reported token counts; no prompts, responses, model names or invented usage/spending. Scoped medians and usage counts, separate confirmed stale-safe clear. Existing CPU/RAM and outcome review retained. GPU/spending unavailable.

The three new recognized stores (model selection, probe history, routines) are included in selected backups and schema health checks. No credentials or arbitrary files included.

Tests: expanded conversation regressions 34 passed; final integrated backend suite 25 passed including actual desktop proxy and backup; UI 4 passed; production build and lint passed. Frontend source unchanged after these last backend-only edits. Vite large chunk advisory persists. Runtime data excluded.

Scoped score 86.59% (32 implemented, 7 partial, 1 planned, 1 blocked). Not full directive or live model acceptance.
