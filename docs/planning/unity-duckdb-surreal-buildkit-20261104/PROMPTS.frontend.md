# Frontend task prompts

Use PROMPTS.md first. Work in modules/Probata/probata/modules/workbench/web. Preserve the current Workbench shell, same-origin API and existing navigation.

## F0

```text
Read CONTRACT.md, SPLIT.md and GOTCHAS.md A7/A8/A9. Own src/lib/catalog-ingest-client.ts
(new), focused studio-client.ts changes only if needed, and status rendering in the
existing src/components/studio/intake-mode.tsx. Read the effective UI instructions.
Use scaffold/frontend/contracts.ts as a draft, reconciled with the JSON contract.
Keep processing/projection/placement status distinct. No fake successful response,
local-storage source authority, new standalone app, or parser-selection form.
Run npm run build and npm run smoke. Independent typechecks are allowed; live UI
acceptance waits for the real backend, not a mock service.
Exit criterion: Existing Workbench can typecheck the contract/client changes and
display all documented processing/error states without inventing successful results.
```

## F1

```text
Read GOTCHAS.md S5/A5/A6/A7 and the B3 receipt. Own narrow changes in the current
intake-mode.tsx, catalog-mode.tsx, source reader and selected-unit workspace files
identified after local inspection. Record the exact allowlist before editing.
Wire the real API. Show full conversation context, selected message/branch,
attachment status and exact source occurrence/version. Missing media must not
hide available text. Preserve searchable context labels, never evidence labels.
Run npm run build and npm run smoke, then perform the actual source-reading journey
with the authorized export in the browser/desktop UI and record its readback.
Exit criterion: In the real Workbench, the owner can find the export, open a message
in its full conversation and branch, inspect attachment gaps, and open its exact original.
```

## F2

```text
Read GOTCHAS.md S1/S4/A7 and the B4 receipt. Own placement preview/action/status in
the existing source/container components and catalog-ingest-client.ts. Send exact
plan/membership revisions and idempotency key. Show stale-source errors and
collisions without hiding them or retrying against different source bytes.
Run npm run build and npm run smoke. Perform the concrete authorized UI operation,
refresh, and open its receipt and final location. No automatic source deletion.
Exit criterion: The existing UI previews the same guarded plan that executes and
reads back its verified final location and unresolved status.
```
