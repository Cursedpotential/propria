# Vestigia application — Agent Entry Point

> _Byline: Claude Code · Opus 5.5 · 2026-10-02. Rewritten for the monorepo layout; the earlier
> independent-repository text (Codex · GPT-5, 2026-08-27) is in git history._

Product name per D-140. The folder was `traceiq-rebuild` until 2026-10-02 (owner order); older
records use that path. The database is still named `traceiq` and the variables `TRACEIQ_*`.

## Repository

Part of the Propria monorepo since the 2026-09-26 subtree import. `git rev-parse --show-toplevel`
must print `E:/AI_Workspace/Projects/Propria`. Stage explicit paths only; never `git add -A`.
New worktrees go under `Propria/_worktrees/`.

## Where things are

- **Plan:** `docs/plans/2026-10-02-continuation-plan.md` (phases, open owner decisions V-1…V-8).
- **Decisions:** `docs/adr/README.md`.
- **Database: SurrealDB only.** Geo data lives in surreal-analysis, NS `analysis`, DB `geo` (details
  under Ops below). PostgreSQL holds no geo data (owner, 2026-11-10: "We don't use PG anymore. Not for
  that type of data"; PostgreSQL is process journaling only, root `AGENTS.md`). The old PostgreSQL
  `traceiq` database, `docs/SCHEMA.md`, `db/migrations/`, `db/transformations/`, `TRACEIQ_DSN*` and the
  Next.js `ui/` that reads it (`ui/src/lib/db.ts`) are the retired PostgreSQL path, kept as reference.
  _Claude Code · Opus 5.5 · 2026-11-10_
- **Credentials:** never in tracked files. Geo store: `~/.secrets/vestigia-surreal.env`, user `vestigia_geo`.
- **Ops:** `ops/` (ingest, validation, providers); validation reports `docs/VALIDATION_REPORT*.md`
  and `ops/*REPORT.md`. `ops/explode_timeline_duckdb.py` (+ `.sql`) is the database-free DuckDB
  explode of a Timeline export into visits / activities / timeline_paths / points / exceptions
  with Parquet copies, for looking at an export before any ingest (2026-11-05).
  `ops/load_timeline_surreal.py` loads that DuckDB file into the platform analysis store:
  surreal-analysis (SurrealDB 4.0.1, Coolify on ovh-files, `ws://100.91.190.107:8479`), NS
  `analysis`, DB `geo` (its own database). Raw tables `geo_source` / `geo_visit` / `geo_activity` /
  `geo_path` / `geo_point` / `geo_exception` (`db/surreal/0001_geo_timeline.surql`); derived
  `*_d` tables, time-keyed `*_t` lookups and the `geo_next` / `geo_within` chain, all built by
  stored functions inside SurrealDB (`0002_geo_derived.surql`); review flags and views
  (`0003_geo_review.surql`). `ops/load_geo_enrichment.py` loads the Google place cache, the Radar
  answers and the six home bases into separate enrichment tables and links visits and points to
  them (`0004_geo_enrichment.surql`; home points come from the Radar/Google record of each exact
  address, because the source file's home coordinates are 2.4-28 km off). Draft dual-device tests
  are stored functions `fn::geo_dd_*` (`0005_geo_dual_device.surql`; thresholds `dd_*` in
  `geo_parameter`; not review flags). One-line Surreal Studio saved queries for every analysis:
  `db/surreal/queries/studio_saved_queries.surql`. Old Radar answers from traceiq were merged with copy checks
  (`0006_geo_radar_merge.surql`, `ops/merge_legacy_radar.sh`); every visit, point and activity end carries an
  address, place name, the Google place as its own label and Google Maps links (`0007_geo_labels.surql`,
  `ops/label_geo.sh`); every derived output is in Eastern time; windowed read functions (`0008_geo_read.surql`) and
  the visited-location analytics table `geo_location_stats` (`0009_geo_location_stats.surql`) feed the Workbench
  Geo Data card through the Platform API's `/api/geo` routes (`modules/Probata/probata/server/geo`). Validate `.surql` with the surreal CLI 4.0.1;
  `@surrealdb/surql-fmt` 0.1.0-beta.3 mis-formats 4.0 functions (moves COMMENT), so don't use it. Credential
  `~/.secrets/vestigia-surreal.env`, user `vestigia_geo`.
  Owner, 2026-11-05/09: geo data lives in the `analysis` namespace, in its own database until the
  Brain is sorted; cross-database joins happen in queries; `fct` is not a platform namespace;
  enrichments stay separate from the raw tables.
- **UI:** `ui/` (Next.js, its own `AGENTS.md` and `README.md`). **Reports:** `reports/README.md`.

Read `AGENT_MEMORY.md` next. Tool memories (`.claude/`, `.remember/`, `.memsearch/`) are context,
never authority over source, ADRs, data custody or git state.

## Safety

- Never delete evidence or data. Approved repository removals go to `to_be_deleted/`; only the
  owner deletes there. Stop and ask before any evidence or data move or migration.
- No secrets, credentials or evidence content in source, instructions, memory, logs, commits or
  reports.
- Every verification claim says whether it is static, local, integration or live.
- Nothing runs on the owner's desktop: services and long jobs belong on the VPSs via Coolify.

## Notes (from AGENT_MEMORY.md, 2026-11-12)

- Next work and open decisions: `docs/plans/2026-10-02-continuation-plan.md`. Architecture: `docs/adr/README.md`, then the linked ADR.
- Schema and transformations: `docs/SCHEMA.md`, `db/migrations/`, `db/transformations/`, `docs/transformations/`.
- Validation: `docs/VALIDATION_REPORT.md`, `docs/VALIDATION_REPORT_data.md`, `ops/*REPORT.md` (2026-07-24/26; the live database was re-read 2026-10-02, see the plan). UI: `ui/README.md`, `ui/BUILD_BRIEF.md`, `ui/BUILD_BRIEF_PHASE2.md`. Reports: `reports/README.md`.
- Local `.claude/`, `.remember/`, `.memsearch/` and `.serena/` state may be stale; verify every material claim against tracked files and live git state. Never store secrets or evidence here.

_Byline: Claude Code · Sonnet · 2026-11-12_
