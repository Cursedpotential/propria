# Page reads: old database against the graph (first comparison)

> _Byline: Claude Code · Fable 5.2 · 2026-11-13 07:00 EST. Belongs to `2026-11-13-one-geo-database.md`, step "Move the page's reads to `geo2`". Read-only run on ovh-files (`/root/geo2/cmp_routes.py`), her export, May 2024 where a read takes dates. The graph was being restructured while this ran, so every figure is re-checked before a route is switched._

| Read | Old `geo` | Graph `geo2` | What has to happen |
|---|---|---|---|
| `geo_window_visits` | 236 rows | 236 rows | Compare values, then switch |
| `geo_window_paths` | 174 | 174 | Compare values, then switch |
| `geo_window_points` | 1,592 | 1,592 | Compare values, then switch |
| `geo_query` | 213 | 213 | Compare values, then switch |
| `geo_hour_grid` | 158 | 158 | Compare values, then switch |
| `geo_homes` | 6 | 6 | Graph adds `confidence`, `note`; switch |
| `geo_monthly` | OK | OK | Different keys: old has `points`, graph has `months`, `visits`. Make the graph return the old shape |
| `geo_summary` | OK | OK | Differences: activities 6,379 / 6,375 (the four trip memories); open review findings 5,323 / 3; points with an address 39,842 / 21,572. The last two are real gaps, below |
| `geo_window_activities` | 189 | 188 | The one extra is the trip memory of 2024-05-01. Graph lacks `route_points`; has `late_night`, `night_event` |
| `geo_events` | 647 | 598 | Graph has no gap rows (49) and lacks `next_event`, `gap_to_next`, `ref`, `seg`, twin/flip/noise point counts, UTC times, `probability`. The position table and the record list replace this read; decide what of it is still needed |
| `geo_overnights` | 303 | 1,379 | Old is nights away only for the default call; graph returns home and away. Align the argument |
| `geo_late_night` | 1,555 | 1,553 | Two rows differ; graph lacks `at_home`, `google_address`, `google_place_url`, `home_mi` |
| `geo_trips` | 170 | 167 | Three routes differ; find why |
| `geo_trip_legs` | 198 | 194 | Four legs differ; find why |
| `geo_location_choices` | 573 | 662 | Different notion of a place (old: grouped place; graph: 4-decimal spot). Decide which the filter list shows |
| `geo_unique_cells` | ERROR | OK | The old read is broken on 4.0.1 (`time::format` given a non-datetime); the graph one works |
| `geo_gaps` | OK | ERROR | Graph function takes different arguments; align the wrapper |
| `geo_location_stats` | OK | missing | Write for the graph ("All visited locations") |
| `geo_noise_summary` | OK | missing | Write from `fn::noise_points` |
| `geo_twins` | OK | missing | Write from `fn::dd_twins` |
| `geo_review_open` | OK | missing | Needs the review findings, below |
| `geo_dd_summary` | OK | missing | Write from the second-device reads |

## Real data gaps in the graph (not just missing functions)

1. **Review findings.** Old: 5,323 open findings. Graph: 3 (the owner's own flags). The review rules were never run on the graph.
2. **Addresses on points.** Old: 39,842 of 39,974 points have an address. Graph: 21,572. The point-to-address links were only partly built.
3. **Gap records.** The old events list has a row for each silence; the graph computes silences in reads (`fn::gaps`) but lists none among the records.
4. **Twin, flip and noise marks per record** are stored in the old database and computed on demand in the graph.

Each is a builder to run or write on the graph, with a count check against the old database, before the route that shows it is switched.
