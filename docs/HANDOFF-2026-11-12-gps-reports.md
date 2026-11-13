# Handoff: GPS Location Data reports (2026-11-12, updated 23:40 EST)

> _Byline: Claude Code · Fable 5.2 · 2026-11-12. Facts live in `modules/Consignatio/docs/LOG.md` ("2026-11-12 — Geo Data page redesign (rev 3) live"); open items in `modules/Consignatio/docs/URGENT-TODO.md`. This file only routes._

## Current work (2026-11-13 03:30 EST): one geo database

The owner ordered the two geo databases merged and the load documented before his own 55 MB export goes in. Plan, problems, owner rulings, route inventory and runbook: `modules/vestigia-geodata_processor/vestigia/docs/plans/2026-11-13-one-geo-database.md`. The new tables screen, the flat raw view, report charts and summaries are built after the merge, on the merged database. `db/surreal/0025_geo_raw_flat.surql` (uncommitted, applied to `analysis/geo`) is a draft that reads Google's two-hour path block; do not commit or expose it.

## Where things are

- Page: `https://workbench.tilapia-skilift.ts.net/workspace?view=geo` (card "GPS Location Data", menu "GPS"). Subject: Katrina Kinzel's Google Timeline, Salem v. Kinzel 2025-53985-DC.
- Front end: `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/` (`geo-reports.tsx` is the Reports tab).
- API: `modules/Probata/probata/server/geo/__init__.py` (`ANALYSES` registry, report routes) and `server/geo/reports.py` (saved run to Markdown to HTML).
- Graph SQL, all applied to `analysis/geo2`: `modules/vestigia-geodata_processor/vestigia/db/graph/017_reports.surql` (templates, runs), `018_report_reads.surql`, `019_report_reads_2.surql`, `020_windowed_nights.surql`.
- Design: `modules/vestigia-geodata_processor/vestigia/docs/design/2026-11-11-reports-and-analysis.md`.
- Server work: ovh-files `/root/geo2/g2.sh` (`sql` on stdin). Deploy: Coolify app `rz41wqhpjfh1rj796ixvjhfs`; a deploy cuts off report runs in progress.

## State

- Report engine live: templates and saved runs in SurrealDB, rendered any time as HTML or Markdown.
- 18 of 31 templates run at least one section.
- 2026-11-12 night: overnights, late nights and homes sections now take the report's dates (`fn::overnights_in`, `fn::late_nights_in`, `fn::homes_in`); `fn::trips` already did.
- Found the same night: the night labels (overnight, late night, night event) had only been built for 2017 to 2019. `fn::build_visited`, `fn::build_local_times` and `fn::build_trips` were run for 2020 to 2025 on `analysis/geo2`; see the LOG for the counts.
- No home period covers 2024-02-18 to 2024-07-07 in `lived_at`, so visits in that span have "home unknown" and count as nights away. Owner to say what the home was.

## Owner's order, not yet built (2026-11-12 18:26)

"Day types; place dossier, proximity and period comparison ... Daily rundown, daily book, weekly and monthly summaries. With graphics and charts and such would be nice next."

Plan agreed with the reviewer:

1. Charts as inline SVG made at render time from the stored section value (no re-run, nothing fetched), shown first on the saved runs.
2. Reads in a new graph file, all windowed: daily rundown for one day, daily book on top of it, weekly and monthly summaries from `fn::daily_measures`.
3. Template inputs (a place, an address with a radius, a second date range) declared on `report_def` (needs a `DEFINE FIELD`; the table is SCHEMAFULL) and shown by the Reports form; 400 when a required input is missing.
4. A repeated-block form in `reports.py` for per-day sections.
5. Day types last; real clustering is a design question for the owner.
6. Maps in reports: not decided in the design; left "Not built".

## Open questions for the owner

- Home between 2024-02-18 and 2024-07-07.
- Court switch contents (blocks the five court templates).
- Where a saved view is kept.
- What happens to the archived Vestigia Next.js app's role now that this page is Vestigia.
