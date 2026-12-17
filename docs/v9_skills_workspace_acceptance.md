# V9 reusable skills, project retrieval and workspaces

- Reusable local skills: user-named registrations over four fixed trusted operations. Input schemas, explicit per-run confirmation, operation-specific output checks, error handling and persistent status receipts. No dynamic code or arbitrary tool invocation. Receipts exclude input and output content; abandoned running records are not treated as success.
- Project-aware memory: explicit selected-space search over up to ten known projects, preserving source and historical labels and excluding all unselected projects and general memory. No automatic retrieval or provider transmission.
- Project resumption: index saved handoffs with project, status, revision and remaining-step count; resume the selected project and retrieve its complete recorded state. Resumption is explicit and does not run steps.
- Context-aware workspace layout: separate Coding, Electronics, CAD, Research, Studying and Productivity views, plus Creation, Local tools and Privacy. Relevant existing panels are retained and mapped to their respective views.

Acceptance: 27 backend tests passed (including actual desktop proxy and original inventory). Nine final desktop tests passed, including workspace state preservation. Build and lint passed with zero lint warnings/errors. Vite chunk-size advisory remains. General skill execution, global execution timeline, autonomous resumption and resource-adaptive workspaces remain outside this scoped acceptance.
