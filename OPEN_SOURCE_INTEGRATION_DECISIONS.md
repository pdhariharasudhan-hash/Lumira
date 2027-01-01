# Lumira open-source integration decisions

**Review date:** 2026-12-18
**Repository:** `E:\Hari\personal_ai_core`
**Policy:** Reuse installed/licensed components through Lumira's existing providers and services. Do not import large standalone applications or duplicate working Lumira subsystems. A listed project is not considered integrated until its runtime path and behavioral acceptance are verified.

## Selected for direct reuse

| Project | License reviewed | Lumira integration decision | Current evidence / limitations |
|---|---|---|---|
| [Ollama](https://github.com/ollama/ollama) | MIT | Reuse the existing OpenAI-compatible model provider at `http://localhost:11434/v1`; keep model selection and inference behind Lumira's provider/resource gates. | Laptop has Ollama 0.40.24, `qwen2.5-coder:3b` (1.9 GB) and `moondream:latest` (1.7 GB). `ollama ps` showed no loaded model. No inference was started because host free RAM was only 0.86 GiB. |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | MIT | Reuse the existing transcription provider and offline voice-session integration. Keep lazy model loading, CPU int8 and local-inference gating. | faster-whisper 1.2.1 is installed. Existing files: `app/services/providers/faster_whisper_transcription_provider.py`, `app/services/voice/offline_voice_session_service.py`, and provider startup registration. This is not a new install or a fresh microphone-quality acceptance test. |
| [python-docx](https://github.com/python-openxml/python-docx) | MIT (project metadata) | Reuse the existing optional document-generation path; do not replace it with a separate office server. | Installed pinned python-docx 1.2.0 from `requirements-office-documents.txt`. Real DOCX generation, reopen and content checks passed as part of the 18-test document suite. |
| [python-pptx](https://github.com/scanny/python-pptx) | MIT | Reuse the existing optional PowerPoint generation path. | Installed pinned python-pptx 1.0.2. Real PPTX generation, reopen, slide-title and bullet-content checks passed as part of the 18-test document suite. `openpyxl 3.1.5` was also installed and the XLSX formula/reopen test passed. |
| [Playwright](https://github.com/microsoft/playwright) | Apache-2.0 | Reserve as an optional end-to-end browser test/runtime adapter where Lumira's existing browser boundary needs real process-backed browser coverage. | Package/browser-binary availability and the current desktop integration were not verified in this review; no install was made. |
| [pywinauto](https://github.com/pywinauto/pywinauto) | BSD 3-Clause | Candidate for a future permission-gated Windows UI Automation adapter, invoked through Lumira's existing desktop-control service. | Not installed/verified in this review. It must not be treated as a replacement for the Windows Sandbox or as proof of general desktop-control safety. |
| [openWakeWord](https://github.com/dscripka/openWakeWord) | Apache-2.0 | Candidate for the optional local wake-word provider behind explicit microphone/listening controls. | Not installed or model-tested. Keep wake-word off until a real audio-device and privacy acceptance test passes. |
| [MediaPipe](https://github.com/google-ai-edge/mediapipe) | Apache-2.0 | Candidate for lazy hand/pose/gesture inference where a camera/gesture path is enabled. | Not installed or device-tested. Heavy inference must remain optional on the 8-GB host. |
| [Three.js](https://github.com/mrdoob/three.js) | MIT | Reuse as a future lightweight visual layer for 3D scenes or JARVIS-style visualizations inside the existing React desktop app. | Not installed as a dependency in this change; do not add it until a real 3D feature is approved and has an application integration test. |
| [Godot](https://github.com/godotengine/godot) | MIT | Use as an external, optional project tool for full game exports rather than embedding its engine in Lumira. | Executable not found on this laptop. Game Studio's current browser-based workflows remain separate. |

## Deliberately not integrated

| Project | License / operational finding | Decision |
|---|---|---|
| [LibreChat](https://github.com/LibreChat-AI/LibreChat) | MIT; a full chat application with its own broad application architecture. | Do not embed or fork the monolith: it would duplicate Lumira's React/Electron UI, sessions, model routing and provider controls. Revisit only a narrow, isolated adapter if a concrete unmet protocol is identified. |
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) | MIT; a separate local-first assistant/RAG application with its own runtime and data model. | Do not install another assistant alongside Lumira. Preserve Lumira's existing memory, artifacts and retrieval interfaces. |
| [Leon](https://github.com/leon-ai/leon) | MIT; a standalone assistant runtime. | Do not duplicate Lumira's voice, skill and agent lifecycle. Evaluate individual adapters only against a documented unmet requirement. |
| [LangGraph](https://github.com/langchain-ai/langgraph) | MIT. Adds an orchestration abstraction and transitive dependencies. | Not selected: Lumira already has WorkItemService, durable workflow recovery, explicit stages and permission gates. Replacing that with a second graph engine before acceptance would add complexity without closing a verified gap. |
| [Mem0](https://github.com/mem0ai/mem0) | Apache-2.0; its dependency graph includes storage/vector/provider components such as Qdrant, SQLAlchemy and provider integrations. | Not selected: Lumira already has durable memory stores, retrieval, artifact and privacy services. A second memory store would create duplicate sources of truth and increase RAM/dependency cost. |
| [Flowise](https://github.com/FlowiseAI/Flowise) | Apache-2.0 core with separately licensed enterprise components; repository was archived and reached end-of-life in 2026. | Reject for a new dependency because it is end-of-life and adds another workflow UI/runtime. |
| [Blender](https://github.com/blender/blender) | GPL; source distribution obligations differ from the permissive libraries preferred for direct embedding. | Do not copy Blender source into Lumira. It may be used as an external user-installed tool if a future CAD/3D workflow supports it. Executable not found on this laptop. |
| [FFmpeg](https://github.com/FFmpeg/FFmpeg) | Primarily LGPL with optional GPL-enabled builds and codec-specific considerations. | No binary was found. Do not bundle an arbitrary FFmpeg build without auditing its build configuration and codec licenses. |
| [OpenCV](https://github.com/opencv/opencv) | Apache-2.0 for OpenCV 4.5+; older releases have BSD terms. | No package/binary integration verified in this review. Avoid adding it until a real camera/screen requirement justifies the footprint. |
| [Transformers](https://github.com/huggingface/transformers) | Apache-2.0; model licenses are separate from library license. | Do not load a second large ML runtime on this machine. Existing Ollama runtime is the preferred local model adapter; every model card/license must be reviewed separately. |
| [OpenSCAD](https://github.com/openscad/openscad), [FreeCAD](https://github.com/FreeCAD/FreeCAD) | Distinct external CAD applications with separate runtime and packaging requirements. | Their executables were not found; keep CAD export adapters optional rather than copying either application into Lumira. |

## Local hardware and deployment constraints observed

- Physical memory: approximately 7.7 GiB total; approximately 0.86 GiB free at inspection.
- C: approximately 28.7 GB free; E: approximately 141.6 GB free.
- Ollama is installed; the two listed models are already cached on disk, but no model was loaded.
- `faster-whisper` is installed and referenced by existing Lumira provider code.
- `ffmpeg`, Blender, OpenSCAD, FreeCAD and Godot executables were not found.
- Do not start Ollama model inference, install another large framework, or launch the 2-GiB Windows Sandbox until sufficient host memory is available.
- Windows Sandbox remains the only approved boundary for project-controlled tests/builds. Static inspection, queue maintenance and syntax-only checks may run outside it; generated code must not be applied or project commands executed outside the verified Sandbox.

## Evidence discipline

A license being permissive does not verify a capability, provider, model, binary, codec or model weight. A dependency being installed does not prove the live microphone/camera/browser/model workflow. Record exact source version, model license, actual environment, command, test result and remaining gate before marking any criterion VERIFIED.
