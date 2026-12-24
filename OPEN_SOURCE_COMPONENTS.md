# Lumira Open-Source Components

**Updated:** 2026-12-19
**Detailed decisions:** [`OPEN_SOURCE_INTEGRATION_DECISIONS.md`](OPEN_SOURCE_INTEGRATION_DECISIONS.md)
**Full license notices:** [`docs/third_party_notices.md`](docs/third_party_notices.md)

## Active Integrated Components (Verified Installed / Used)

| Project | Repository / Source | License | Version Observed | Purpose | Integration Method | Security / Resource Notes |
|---|---|---|---|---|---|---|
| FastAPI | https://github.com/fastapi/fastapi | MIT | `0.115.12` | Backend HTTP API framework (568 routes) | PyPI dependency | Loopback-only default; Origin & Bearer auth middleware |
| Uvicorn | https://github.com/encode/uvicorn | BSD-3-Clause | `0.34.0` | ASGI server | PyPI dependency | Bound to `127.0.0.1:8000` |
| Pydantic | https://github.com/pydantic/pydantic | MIT | `2.11.3` | Request/response schema validation | PyPI dependency | Strict schemas, `extra="forbid"` on sensitive routes |
| Requests | https://github.com/psf/requests | Apache-2.0 | `2.32.3` | HTTP client | PyPI dependency | Bounded timeouts |
| HTTPX | https://github.com/encode/httpx | BSD-3-Clause | `0.28.1` | Async/sync HTTP client & TestClient | PyPI dependency | Used with bounded timeouts and URL validation |
| pypdf | https://github.com/py-pdf/pypdf | BSD-3-Clause | `5.4.0` | Bounded PDF text extraction | PyPI dependency (`DocumentIngestionService`) | Read limits enforced |
| Pillow | https://github.com/python-pillow/Pillow | HPND (MIT-like) | `12.1.1` | Image validation & inspection | PyPI dependency | Size/format validation |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper | MIT | `1.2.1` | Local offline speech-to-text | Optional PyPI dependency (`FasterWhisperTranscriptionProvider`) | Lazy CPU `int8` loading; resource-pressure gated |
| python-docx | https://github.com/python-openxml/python-docx | MIT | `1.2.0` | Word DOCX generation | Optional (`requirements-office-documents.txt`) | Lazy import; OOXML validation |
| openpyxl | https://foss.heptapod.net/openpyxl/openpyxl | MIT | `3.1.5` | Excel XLSX generation | Optional (`requirements-office-documents.txt`) | Generator only; avoids parsing arbitrary untrusted workbooks |
| python-pptx | https://github.com/scanny/python-pptx | MIT | `1.0.2` | PowerPoint PPTX generation | Optional (`requirements-office-documents.txt`) | Lazy import |
| imageio-ffmpeg | https://github.com/imageio/imageio-ffmpeg | BSD-2-Clause | `0.6.0` | Media helper dependency | PyPI dependency | No standalone system `ffmpeg` binary assumed |
| webrtcvad-wheels | https://github.com/wiseman/py-webrtcvad | MIT | `2.0.14` | Voice activity detection | PyPI dependency | Optional audio pipeline |
| sounddevice | https://github.com/spatialaudio/python-sounddevice | MIT | `0.5.6` | Local audio device access | Installed in `.venv` | Hardware mic/speaker test still pending |
| Ollama | https://github.com/ollama/ollama | MIT | `0.40.24` (cached `qwen2.5-coder:3b`, `moondream:latest`) | Local LLM & vision inference API | External local HTTP service (`127.0.0.1:11434`) | Owned-only start/stop in `ollama-runtime.cjs`; individual model weight licenses apply |
| Nanobot (context-budget algorithm) | https://github.com/HKUDS/nanobot (`cdaae66c`) | MIT | Adapted algorithm | Conservative UTF-8 byte token estimation & bounded history | Adapted implementation in `ContextBudgetService` | MIT copyright notice preserved in `docs/third_party_notices.md` |
| React / Vite / TypeScript / Tailwind / Zustand / Electron | `lumira_desktop/package-lock.json` | MIT / Apache-2.0 | React `19.2.7`, Vite `8.1.0`, Electron `42.5.1`, TS `~6.0.2`, Oxlint `1.69.0`, Vitest `5.0.2` | Desktop workbench & Windows shell | npm dependencies | Bundled in `lumira_desktop/dist/`; loopback-only proxy |

## Evaluated Candidates & Rejected Monoliths

See [`OPEN_SOURCE_INTEGRATION_DECISIONS.md`](OPEN_SOURCE_INTEGRATION_DECISIONS.md) for full license and architectural rationale:
- **Future optional candidates:** Playwright (Apache-2.0), pywinauto (BSD-3-Clause), openWakeWord (Apache-2.0), MediaPipe (Apache-2.0), Three.js (MIT), Godot (MIT external tool), llama.cpp (MIT, optional adapter documented in `docs/llama_cpp_local_provider.md`).
- **Deliberately rejected:** LibreChat, AnythingLLM, Leon (duplicate standalone assistant monoliths), LangGraph (duplicates existing workflow/recovery orchestration), Mem0 (duplicates durable memory stores), Flowise (archived/EOL), Blender (GPL; external only).

## Compliance Notes

- No API keys, credentials, or secrets are embedded in source.
- Third-party model weights carry separate licenses from their runtime; verify before redistributing.
- Re-audit transitive dependency licenses before publishing any redistributed installer.
