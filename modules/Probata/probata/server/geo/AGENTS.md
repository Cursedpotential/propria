**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Geo API (`/api/geo`)

> _Byline: Codex · 2026-11-13 (first draft); rewritten to what main and live hold by Claude Code · Opus 5.5 · 2026-11-16._
> _Checked 2026-11-16 against main and a read-only `INFO FOR DB` on surreal-analysis `analysis/geo`. Claims that described
> unbuilt work were removed; the planned design is in Engram `conv_KOQxygGvtNJYRR4XNwRF_`._

## Data

- SurrealDB `analysis/geo` (surreal-analysis) holds the source records (`geo_source`, `geo_visit`, `geo_activity`,
  `geo_path`, `geo_point`) and their derived `*_d` rows; `analysis/geo2` holds the graph (`visited`, `trip`, `track`,
  `track_point`) and the owner's Verified location registry. The API reads both (`PROPRIA_GEO_SURREAL_DATABASE`,
  default `geo`; `PROPRIA_GEO_GRAPH_DATABASE`, default `geo2`).
- `geo_visit_d.loc_key` is the recorded visit grouping key. Verified place assignments stay separate from source and
  provider records and never overwrite them.
- Schema and stored functions: `modules/vestigia-geodata_processor/vestigia/db/surreal/` (geo) and `db/graph/` (geo2),
  paths from the Propria root. Original bytes stay in B2; PostgreSQL is process journaling only. See `docs/OWNER-RULES.md`.

## Components

| Path | Does |
|---|---|
| `__init__.py` | Route registration, typed request validation, the SurrealDB client and the query, analysis and report catalogs. |
| `read_context.py` | Loads the Recorded/Verified basis on the server and injects it into reads; client-supplied assignment maps are discarded. |
| `verified.py` | Verified registry in geo2: preview (read-only), commit and undo through one stored function, with revision checks and history. |
| `stalls.py` | Recorded same-path GPS gaps, and owner-requested notes attached to exact fix pairs in the graph review flags. |
| `reports.py` | Renders a saved report run (`report_run`, `report_section`) to Markdown/HTML without re-running anything. |
| Workbench `src/lib/geo-client.ts` | TanStack Query client for these routes. UI state ownership: `unit-workspace/geo/AGENTS.md`. |

## Analyses and reports today

- `GET /api/geo/analyses` lists the registered analyses; `POST /api/geo/analyses/run` runs them on demand and returns the
  results. Results are not saved: the browser keeps them in its QueryClient for the session only.
- Reports are saved: `POST /api/geo/reports/{name}/run` writes a run, `GET /api/geo/reports/runs` lists runs and
  `GET /api/geo/reports/runs/{run}/render` renders the stored result.
- Live `analysis/geo` already has `geo_analysis_run` / `geo_analysis_result` tables and `fn::geo_analysis_*` functions,
  but no API route or Temporal workflow uses them yet (no `analysis_runs.py`, no `server/temporal/geo_analysis.py` on main).

## Rules

- Every route, Activity and workflow gets a purpose/input/output/side-effect docstring.
- Build, migration applied, deployed, live behaviour and owner acceptance are separate states; report which one you checked.
- Update this table when a module is added or renamed.

### GPS review notes
annotations.py registers GET and POST /api/geo/sources/{sha}/annotations. Validate original point, path, activity and visit IDs against geo, then append a grouped review_flag about the export in geo2 under rule:gps_annotation. Labels, named associations, device designations and evidence review requests are operator metadata. The saved ID makes retries idempotent. No source edits or evidence promotion.

Source clocks are added after the location adapter resolves its IDs. Visits and activities retain original timestamp strings. Point rows carry the stored UTC instant and original position for device review. The annotation route appends device corrections to review_flag, keyed by export and entry UUID. Resolving most recent assignments and building the two device views does not rewrite source paths.
