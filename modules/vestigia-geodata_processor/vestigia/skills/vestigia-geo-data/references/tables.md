# Tables and views in `analysis/geo`

> _Generated from the live database (INFO FOR DB) on 2026-11-10 by Claude Code · Fable 5.2. Regenerate after schema changes; the database is the authority._

| Name | Kind | Role | Comment in the database |
|---|---|---|---|
| `geo_activity` | table | raw (as loaded from the export; never edited) | Timeline activity segment (movement) |
| `geo_activity_d` | table | derived (rebuilt by functions) | Derived values for geo_activity (same id key) |
| `geo_activity_t` | table | time-keyed lookup (range reads by time) | Activities keyed [sha, start_utc, segment_index] for time-range reads |
| `geo_enrichment_source` | table | enrichment (kept apart from raw) | Each enrichment file loaded: path, sha256, rows |
| `geo_event` | table | derived (rebuilt by functions) | Every event of a source in time order, flat (visits, activities, paths, gaps); rebuilt by fn::geo_build_events |
| `geo_event_t` | table | time-keyed lookup (range reads by time) | Chain order keyed [sha, sort time, rank visit 0 / activity 1 / path 2, segment_index] |
| `geo_exception` | table | raw (as loaded from the export; never edited) | Timeline segment that did not parse |
| `geo_gap` | table | derived (rebuilt by functions) | Stretches with no recorded data between two consecutive events (geo_next), with both ends and the next event as links |
| `geo_home_base` | table | enrichment (kept apart from raw) | Home bases with date ranges (owner: the actual home bases) |
| `geo_location_stats` | table | derived (rebuilt by functions) | Visited-location analytics: one row per Google place (or Radar address when no place), per source |
| `geo_next` | table | derived (rebuilt by functions) | Timeline order over level-0 visits, activities and paths; gap_s = next start - previous end (signed) |
| `geo_parameter` | table | settings | Named analysis parameters, judge-readable |
| `geo_path` | table | raw (as loaded from the export; never edited) | Timeline path segment (window of points) |
| `geo_path_d` | table | derived (rebuilt by functions) | Derived values for geo_path (same id key) |
| `geo_path_t` | table | time-keyed lookup (range reads by time) | Paths keyed [sha, first_point_utc, segment_index] for time-range reads |
| `geo_place` | table | enrichment (kept apart from raw) | Google Place Details cache entry, keyed by place_id |
| `geo_point` | table | raw (as loaded from the export; never edited) | One timestamped position of a timeline path |
| `geo_point_d` | table | derived (rebuilt by functions) | Derived values for geo_point (same id key) |
| `geo_point_t` | table | time-keyed lookup (range reads by time) | Points keyed [sha, time_utc, segment_index, seq] for time-range reads |
| `geo_radar` | table | enrichment (kept apart from raw) | Radar reverse-geocode answer for one request coordinate, keyed [lat, lng] as requested |
| `geo_radar_cell` | table | enrichment (kept apart from raw) | Radar requests keyed [lat*1000, lng*1000 (rounded ints), lat, lng]: one call was made per ~110 m cell |
| `geo_radar_copy` | table | enrichment (kept apart from raw) | Every old Radar copy, normalised, with the check against the chosen answer for its request coordinate |
| `geo_radar_stage` | table | enrichment (kept apart from raw) |  |
| `geo_review` | table | derived (rebuilt by functions) | One row per finding to review; id [sha, rule, key] so a rebuild rewrites the same row and keeps reviewed/note |
| `geo_source` | table | raw (as loaded from the export; never edited) | A Google Timeline export file (semanticSegments format), keyed by sha256 |
| `geo_view_events_ordered` | view | view | geo_event in a logical column order: what, when, where it started, where it ended, labels, links; read-only |
| `geo_view_late_night_activity` | view | view | Late-night activities: 20 min+ inside 00:00-04:00 Eastern |
| `geo_view_late_night_visit` | view | view | Level-0 late-night visits: 20 min+ inside 00:00-04:00 Eastern |
| `geo_view_late_start_visit` | view | view | Level-0 visits starting 23:00-04:59 Eastern (the old late-night rule) |
| `geo_view_location_cell` | view | view | Unique ~11 m locations from GPS points: points recorded there, first and last seen (Eastern) |
| `geo_view_night_event_visit` | view | view | Level-0 night events: touch 22:00-07:00 Eastern or cross midnight (the old overnight rule) |
| `geo_view_overnight_activity` | view | view | Overnight activities: present at 03:00 Eastern or 4 h+ inside 23:00-06:00 |
| `geo_view_overnight_visit` | view | view | Level-0 overnight visits: present at 03:00 Eastern or 4 h+ inside 23:00-06:00 |
| `geo_view_path_alignment` | view | view | Paths per alignment class |
| `geo_view_place` | view | view | One row per place and semantic type: visit count, first and last seen (raw values only) |
| `geo_view_place_visits` | view | view | Visits per Google place (level-0): count, total time, overnights, first and last seen |
| `geo_view_radar_disagree` | view | view | Request coordinates where an old Radar copy disagrees with the chosen answer |
| `geo_view_review_by_rule` | view | view | Findings per rule and source; fn::geo_hm(total_s) gives hours and minutes |
| `geo_view_visit_day` | view | view | Level-0 visits and time at places per Eastern day |
| `geo_view_visits_ordered` | view | view | geo_visit_d in a logical column order: when, where, labels, links; read-only |
| `geo_visit` | table | raw (as loaded from the export; never edited) | Timeline visit segment |
| `geo_visit_d` | table | derived (rebuilt by functions) | Derived values for geo_visit (same id key) |
| `geo_visit_t` | table | time-keyed lookup (range reads by time) | Visits keyed [sha, start_utc, segment_index] for time-range reads |
| `geo_within` | table | derived (rebuilt by functions) | Nested visit -> the level-0 visit whose window contains it |
