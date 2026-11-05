# Frontend/backend split

Two workstreams in the existing monorepo. The common boundary is CONTRACT.md, with a machine-readable status schema in contracts/run-status.schema.json. No new standalone application is proposed.

## Backend

Own the Unity reader, source-version resolver, normalization publication, Surreal projection, Temporal scheduling, and placement adapter. Host routes in the existing Platform API. Use the current Python detector/parser code and Go workflow infrastructure. Backend completion requires actual storage and source readback, not only schema checks.

## Frontend

Own small additions to the current Workbench: readable progress, classified/unclassified members, attachment gaps, exact message/source navigation, and placement preview. Reuse intake-mode.tsx, catalog-mode.tsx, studio-client.ts, and the unit workspace. No new database selection screen or owner-facing parser-selection form. Preserve the Unity web UI as a catalog administration interface if installed; it does not replace the Workbench export flow.

The frontend can typecheck independently against the operation contract. Runtime acceptance uses real API data. The synthetic JSON is an explicit contract example, not a fake backend or production fallback. Follow the repository's no-mock live acceptance rule.

## Synchronization points

1. P0: agree deployed API prefix, source identity fields, and current service versions.
2. B1/F0: stable run status and paginated discovery findings; no duplicate source authority.
3. B3/F1: open a projected message and navigate to exact source through the actual API.
4. B4/F2: placement preview and execution refer to the same guarded membership/plan revision.

Backend and frontend phase lists remain separate in PHASES.backend.md and PHASES.frontend.md. Backend data-path proof precedes claiming a usable UI.
