**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Frontend scaffold instructions

This folder contains draft client types, not another application. Integrate with the existing Workbench only during the assigned phase.

- Read CONTRACT.md and the current Workbench instructions before editing actual UI files.
- Show run, projection, and placement state separately; never fabricate a success state.
- Preserve exact source navigation and display missing attachments without hiding text.
- Send plan/membership revisions for placement; no file move is a side effect of browsing.
- Do not add a new database/graph service, token layer, standalone app, or parser-selection form.
- Run the current Workbench npm run build and npm run smoke after actual changes; verify the real journey separately.

This scoped file does not replace existing instructions or imply a deployed route.
