# Entities

> _Byline: Claude Code · Fable 5.2 · 2026-11-10. From the schema files `db/surreal/0001…0017` and the live database._

## Source
- **What:** one Google Timeline export file. Table `geo_source`; id is the file's SHA-256.
- **Carries:** subject (set by the owner, never inferred), file names, first and last time, counts.
- **Use:** every other row has `source`. Build it with `type::record('geo_source', '<sha>')`.

## Visit
- **What:** a stay at a place, exactly as Google supplied it (semantic segment). Not inferred.
- **Raw:** `geo_visit`: `start_utc`, `end_utc`, `location` (point), `place_id`, `semantic_type`
  (HOME, INFERRED_HOME, WORK, INFERRED_WORK, SEARCHED_ADDRESS, ALIASED_LOCATION, UNKNOWN), `hierarchy_level`, probabilities.
- **Derived:** `geo_visit_d` (same id): Eastern `start_local` / `end_local`, `date_local` (text), `weekday`, `hour_local`,
  `duration_s` / `duration_hm`, `level0`, address and place labels, Google place labels and link, `map_link`, `home`,
  `home_distance_m` / `_mi`, `at_home`, `home_unknown`, the five night labels, `next_event`, `gap_to_next_s`, `gap_after`.
- **Top level vs nested:** `level0 = true` (6,584) are the visits to count. 652 more are nested inside one (a shop inside a mall).
- **Address:** `address` and `place_name` come from Radar reverse geocoding; `google_place_name`, `google_address` and
  `google_place_url` are Google's own label for the place, kept separate. `map_link` opens the coordinate in Google Maps.

## Activity
- **What:** movement between two places. Google gives the start point, end point, type and distance, **not a route**.
- **Raw:** `geo_activity`. **Derived:** `geo_activity_d` with start and end address, place name and Maps link, miles, night labels, `route_points`.
- **Count:** 6,379.

## Path
- **What:** one array of GPS fixes. **Raw:** `geo_path` (`start_utc` is Google's block start, not the first fix).
- **Derived:** `geo_path_d`: `first_point_utc`, `last_point_utc`, miles point to point, `alignment` with activities
  (aligned, partial, multi_activity, no_activity, single_point).
- **Count:** 6,545. No travel is implied between sparse points.

## Point
- **What:** one GPS fix at minute resolution. **Raw:** `geo_point`, id `[sha, segment_index, seq]`.
- **Derived:** `geo_point_d`: Eastern time, `gap_prev_s`, `step_m`, `duplicate_of`, address labels, `code`, and the flags
  `noise`, `noise_reason`, `noise_m`, `stay_center`, `twin_of`, `twin_m`, `flip`, `flip_m`.
- **Count:** 39,974. Read a path's points with the record range `geo_point:[$sha, $seg]..=[$sha, $seg, 999999]`.

## Event (flat)
- **What:** every visit, activity, path and gap in one table, `geo_event`, id = readable code. Rebuilt by
  `fn::geo_build_events($src, from, to)` year by year. 21,983 rows.
- **Use:** timelines, reports, "what happened around this time".

## Gap
- **What:** an hour or more (setting `gap_min_min`) with no recorded data between two consecutive events. Table `geo_gap`, 1,823 rows.
- **Carries:** both ends (place, address, Maps link), length, distance between the ends, `moved` (next event more than
  0.25 mi away), `after_night` (the event before was a night event, overnight or late night, or the gap starts 22:00–07:00).

## Place statistics
- **What:** one row per visited location: `geo_location_stats`, 573 rows, key `loc_key`.
- **Carries:** first and last visit, visits, days, total, average, median, longest and shortest stay, counts and
  percentages for each night label, arrival and departure ranges, weekday and hour mix, home share.

## Home base
- **What:** her home address for a date range, supplied by the owner. Table `geo_home_base`, 6 rows.
- **Point used:** `address_location` (from Radar, Google or the visits) because the loaded `location` is kilometres off.
- **Owner corrections:** home 1 is **7416** Roger Thomas Dr (loaded as 7424). No default home: days without one are `home_unknown`.

## How records link
- `geo_next`: graph edge from each top-level event to the next one in time, with `gap_s`. `(of->geo_next)[0].out` is the next event.
- `geo_within`: containment (nested visits, points inside visits).
- `*_t` tables (`geo_visit_t`, `geo_point_t`, `geo_path_t`, …): the same records keyed by time for fast range reads:
  `SELECT VALUE of FROM geo_point_t:[$sha, $from]..[$sha, $to]`.
- Enrichment (`geo_place`, `geo_radar`, `geo_home_base`) is linked from the derived tables and never written into raw tables.
