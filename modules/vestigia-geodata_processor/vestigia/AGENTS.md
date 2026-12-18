**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Geo Data schema, loaders and docs — Agent Entry Point

## Progressive discovery

Start with the [root guide](../../../AGENTS.md) and [shared specification index](../../../docs/specifications/00_START_HERE.md). Read PRP-003 (Geo/Analysis ownership) and relevant PRP-005 acceptance only when relevant to the task. Read [parent routing](../AGENTS.md), then exact files in `docs/design/`, `docs/plans/`, `db/surreal/` or `db/graph/` only as needed. Descend into narrower AGENTS.md files and exact executable contracts when touching those paths. Do not load unrelated module trees, legacy designs or archive snapshots as instructions. Current approved owner decisions and scoped contracts govern; historical names or plans below are not independent authority.


> _Byline: Claude Code · Sonnet · 2026-11-12. Replaces the 2026-10-02 text; old wording is in git history._

This folder holds what the Workbench Geo Data card still depends on. The app itself is not here: see `../README.md` for the UI, API, deploy and data-store locations. The old Next.js UI, Evidence reports and visit-locations are archived (tag `archive/vestigia-app-20261112`).

## What is here

- `db/surreal/` and `db/graph/`: SurrealQL schema and stored functions for SurrealDB `analysis/geo` and `analysis/geo2` (surreal-analysis, 4.0.1). Validate with the surreal CLI 4.0.1; do not use `@surrealdb/surql-fmt` (it mis-formats 4.0 functions). Another session may have uncommitted edits here; stage explicit paths.
- `ops/`: loaders that feed SurrealDB (`explode_timeline_duckdb.py`, `load_timeline_surreal.py`, `load_geo_enrichment.py`, `build_graph.py`, `radar_*.py`, `*.sh`). Services and long jobs run on ovh-files, not the desktop.
- `docs/design/`, `docs/plans/`: current design and plans. `docs/` remains the owning module's documentation root. Its old Docstore registration is observed history; publication awaits redesign. Main/Geo merge remains deferred.
- `skills/vestigia-geo-data/`, `reference/`: agent skill and link templates for the card.
- Retired PostgreSQL-era reference (`db/migrations/`, `db/transformations/`, `docs/SCHEMA.md`, `docs/adr/`, PG ops scripts): not current; geo data is SurrealDB only (owner, 2026-11-10).

## Safety

- Credentials only in `~/.secrets/vestigia-surreal.env` (user `vestigia_geo`); never in tracked files.
- Never delete data. Approved removals go to `to_be_deleted/`; only the owner deletes there.
- Every verification claim says whether it is static, local, integration or live.
