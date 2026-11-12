# Geo Data (formerly Vestigia / TraceIQ)

> _Byline: Claude Code · Sonnet · 2026-11-12_

## Status

- **Vestigia's old app is dead and archived** (owner, 2026-11-12 15:32: "Vestigia is dead as it was. New geo app took over. Archive the old.").
  - Git tag `archive/vestigia-app-20261112` (pushed to origin) points at the last commit that still had the old app in place.
  - The files are in `to_be_deleted/vestigia-app-20261112/` here, at their original relative paths: the Next.js UI (`vestigia/ui/`), `Documentation/` (AI-firm strategy, stack deployment, system guides), the Evidence Studio reports (`vestigia/reports/`), `vestigia/visit-locations/`, `REPOSITORY_RECONCILIATION.md` and the UI's `.claude/launch.json`. Only Matt deletes from there.
- **The new geo app is the Workbench "Geo Data" card.** Read the sections below before touching geo work; do not revive the old UI.

## Where the new geo app lives

| Part | Location |
|---|---|
| UI (Workbench card) | `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/` (`geo-module.tsx` is the entry; map, grid, scope bar, charts, reports, review) |
| API | `modules/Probata/probata/server/geo/` (`/api/geo`, mounted in `modules/Probata/probata/server/api/main.py`); every route calls one stored SurrealDB function |
| Deploy | `modules/Probata/probata/deploy/exec.yaml` (`PROPRIA_GEO_SURREAL_*` variables; secret mount `vestigia-geo`) |
| Data store | SurrealDB 4.0.1, Coolify app `surreal-analysis` on ovh-files, namespace `analysis`, database `geo` (raw and enriched geo data), plus database `geo2` (the Timeline graph) |
| Schema and stored functions | `vestigia/db/surreal/*.surql` (the read, query, noise, event and review functions the API calls) and `vestigia/db/graph/*.surql` (graph types, edges, routing, hidden stops, owner flags) |
| Loaders | `vestigia/ops/`: `explode_timeline_duckdb.py` (+ `.sql`), `load_timeline_surreal.py`, `load_geo_enrichment.py`, `build_graph.py`, `radar_reverse.py`, `radar_route.py`, `radar_dedupe.py`, `merge_legacy_radar.sh`, `label_geo.sh`, `detect_noise.sh`, `dump_geo_schema.sh` |
| Design and plans | `vestigia/docs/design/` (2026-11-10 timeline graph, 2026-11-11 redesign mockup and notes, reports and analysis) and `vestigia/docs/plans/` (2026-11-10 geo visualization and desktop map plans) |
| Agent skill | `vestigia/skills/vestigia-geo-data/` (how to query the geo database; references regenerated from the live schema) |
| Handoff | `docs/HANDOFF-2026-11-11-geo-data-redesign.md` (repo root `docs/`) |
| Log | `modules/Consignatio/docs/LOG.md` (search "Geo Data" and "geo2" for the 2026-11-10 to 2026-11-12 entries) |
| Secrets | by name only: `~/.secrets/vestigia-surreal.env` (user `vestigia_geo`); on ovh-files `/data/probata/secrets/vestigia-geo/password`. Never print or commit values. |

## What still lives in this folder, and why

- `vestigia/db/`, `vestigia/ops/`, `vestigia/skills/`, `vestigia/reference/` (link templates for the Geo Data card): the new app depends on them. They stay until the 2026-11-12 evening flatten with Matt moves them to a proper home.
- `vestigia/docs/` stays in place because it is a registered Docstore source root (`docs/vestigia` junction, `docs/docstore-source-registry.json`).
- Retired PostgreSQL-era reference, left in place and classified UNSURE pending Matt (owner, 2026-11-10: "We don't use PG anymore"): `vestigia/db/migrations/`, `vestigia/db/transformations/`, `vestigia/docs/SCHEMA.md`, `vestigia/docs/adr/`, `vestigia/docs/transformations/`, the validation reports, and the PostgreSQL ops scripts (`ingest_export.py`, `load_src_caches.py`, `provider*.py`, `flag.py`, `validate*.py`, `test_load_raw.py`, `db_env.py`).
- Dated agent-memory folders under `to_be_deleted/` are earlier quarantines, untouched.
