# Bounded autonomous revision application development

The new revision builder takes structured study requirements (title, up to 30 subject/question/answer records, and grouped-layout requirement). It generates a trusted compact HTML application, checks the actual generated content against independent requirements, and selects a revised grouped layout if needed. Only a passing artifact is published, including the offline app, requirements, SHA-256 digest and development report. Native HTML details elements reveal answers without JavaScript or network access.

Accepted scope: deterministic requirements-to-application generation, validation and bounded revision for this fixed study-app family. No arbitrary code, repository edits, external deployment, unrestricted model-generated patches or general OS sandbox execution. These remain outside acceptance.

Evidence on Windows: 7 backend tests passed (2 revision builder, 4 grid, 1 actual desktop HTTP proxy including ZIP retrieval); 2 UI tests passed; production build and lint passed. Vite bundle-size warning remains. A compact candidate fails the subject-grouping requirement and the revised candidate passes; failed validation does not publish an artifact. Existing hardware simulation evidence is not promoted to physical verification. Docker sandbox remains unavailable.

This adds one scoped entry to the 99-capability inventory, bringing scoped verification to 86/99 (86.87%). The 90% verified target is not yet met.
