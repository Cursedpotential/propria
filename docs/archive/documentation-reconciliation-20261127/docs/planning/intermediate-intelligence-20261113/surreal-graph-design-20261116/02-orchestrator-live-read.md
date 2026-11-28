# Orchestrator live read, 2026-11-16 ~22:40 EST (read-only)

> Byline: Claude Code · Opus 5.5 (surreal-orchestrator) · 2026-11-16

How: script `ro_read.sh` in this folder, run INSIDE the devbox (`devbox-pd3xc78ahqkfswq12bpfqgy1-20261112T152913`, user kasm-user) with `curl` to `http://100.91.190.107:8479/sql`. The credential (`propria_admin`, host file `/root/.secrets/surreal-case-propria-admin.pass`, 32 chars) was piped on stdin from the host into the devbox process; it was never printed or written. Statements sent: `INFO FOR NS`, `INFO FOR DB`, `SELECT count() … GROUP ALL` only.

## Results (observed)

- `/version` = `surrealdb-4.0.1`.
- Namespace `analysis` databases: `geo`, `geo2`, `main`.
- `analysis/main`: no tables (empty).
- `analysis/geo2`: 36 tables, the graph family only: accuracy_check, address, export, flagged, followed_by, grouped_as, listed_as, lived_at, location, parse_error, person, place, position, recorded, report_def, report_run, report_section, resolved_to, review_flag, route_estimate, rule, semantic_group, track, track_point, track_step, trip, trip_memory, trips_to, verified_location_assignment, verified_location_change, verified_location_origin, verified_location_state, verified_place, verified_place_revision, visited, visits_by_month.
- `analysis/geo`: 84 tables = every geo2 table PLUS the older `geo_*` family (geo_point, geo_visit, geo_path, geo_activity with `_d`/`_t`, geo_radar*, geo_view_*, geo_source, …).
- Counts, identical in geo and geo2 where both exist: person 1, export 1, recorded 1, visited 7,236, track_point 39,974, lived_at 6. geo only: geo_point 39,974.
- `analysis/geo` INFO FOR DB extras: `compatibility: 4`; `DEFINE TYPE provenance AS { file: string, sha256: none | string }` (so 4.0.1 supports `DEFINE TYPE`, and the name `provenance` is taken in geo); other types `layer`, `movement`, `semantic`; user `vestigia_geo` ON DATABASE with ROLES OWNER.

## What this settles and what it does not

- The graph tables exist in BOTH geo and geo2 with equal counts. Server code (`server/geo/__init__.py:80-82`) defaults graph reads to `geo2`; the 2026-11-13 plan says geo2 survives. Which one is authoritative is NOT settled by the read: a Matt / geo-owner decision.
- `analysis/main` exists and is empty: a possible home that needs no rename.
