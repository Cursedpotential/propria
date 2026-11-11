# Stored functions in `analysis/geo`

> _Generated from the live database (INFO FOR DB) on 2026-11-10 by regenerate_references.py. The database is the authority._

Call a function with `RETURN fn::name(args);`. A source argument is `type::record('geo_source', '<sha256>')`.

| Function | What it does (its comment in the database) |
|---|---|
| `fn::geo_addr_key($a: none ` |  string) / Address -> comparison key: lowercase words, letters and digits only, sorted, so "MI US 48458" = "MI 48458 US" |
| `fn::geo_apply_home($src: record<geo_source>)` | Recompute home, distance and at_home on every visit of a source; a day with no dated home is flagged home_unknown. Then run fn::geo_apply_night_rules |
| `fn::geo_apply_night_rules($src: record<geo_source>)` | Refresh the cached label columns on every visit, activity and path from fn::geo_labels at the saved settings (run fn::geo_apply_home first when homes or the radius change |
| `fn::geo_bucket($t: any, $bucket: string)` | Eastern timestamp -> bucket label: day YYYY-MM-DD, week ISO YYYY-Www, month YYYY-MM, year YYYY |
| `fn::geo_build($src: record<geo_source>)` | Build every derived table, relation and review flag for one source; safe to re-run |
| `fn::geo_build_activities($src: record<geo_source>)` | Build geo_activity_d for one source (route_points by a time-range read on geo_point_t) |
| `fn::geo_build_chain($src: record<geo_source>)` | Rebuild the geo_next chain for one source over level-0 visits, activities and paths |
| `fn::geo_build_events($src: record<geo_source>, $from: datetime, $to: datetime)` | Rebuild geo_event for one source in [from, to) (run year by year); the record id is the readable code (two events of one kind starting the same minute get _<segment>), so |
| `fn::geo_build_gaps($src: record<geo_source>)` | Rebuild the data gaps (>= gap_min_min) for one source and the next/previous event links on its visits |
| `fn::geo_build_index($src: record<geo_source>)` | Build the time-keyed lookup tables for one source (points, activities, visits) |
| `fn::geo_build_legs($src: record<geo_source>)` | Rebuild geo_leg (visit -> next visit) for one source. The only step that orders the whole record; run after visits or loc_keys change, then fn::geo_build_trips |
| `fn::geo_build_location_stats($src: record<geo_source>)` | Rebuild the visited-location analytics table for one source (one row per visited location) |
| `fn::geo_build_paths($src: record<geo_source>)` | Build geo_path_d (first/last point times, distance, the activity it rides inside) and geo_path_t for one source |
| `fn::geo_build_points($src: record<geo_source>)` | Build geo_point_d for one source: local time, gap and step from the previous point of the array, duplicate marks |
| `fn::geo_build_trips($src: record<geo_source>)` | Rebuild the geo_trip cache for one source from fn::geo_trips over the whole record (run after fn::geo_build_legs or when place statistics change) |
| `fn::geo_build_visits($src: record<geo_source>)` | Build geo_visit_d for one source |
| `fn::geo_build_within($src: record<geo_source>)` | Rebuild the nested-visit -> host level-0 visit links for one source |
| `fn::geo_cell4($p: geometry<point>)` | A point -> its ~11 m cell key "lat,lng" at 4 decimals |
| `fn::geo_code($t: datetime, $kind: string)` | Readable event code: Eastern YYYYMMDD_HHMM_<kind> (V, V1…, A, P, G) |
| `fn::geo_day($src: record<geo_source>, $date: string)` | One Eastern day as the timeline chain (visit -> activity -> path -> ...): local times, hours and minutes, miles |
| `fn::geo_dd_aba_flip($src: record<geo_source>)` | DRAFT T2: A -> B -> back to A within one array (legs >= dd_flip_leg_m, return <= dd_flip_return_m, within dd_flip_window_s) |
| `fn::geo_dd_cross_array($src: record<geo_source>)` | DRAFT T4: different arrays with points at the same minute more than multi_device_min_m apart |
| `fn::geo_dd_flip_flop($src: record<geo_source>, $min_each: int)` | DRAFT T5: level-0 visits with at least $min_each near and $min_each far points; worst first |
| `fn::geo_dd_off_visit($src: record<geo_source>)` | DRAFT T1: points strictly inside a level-0 visit but farther than dd_far_m from its place; at_edge labelled, not dropped |
| `fn::geo_dd_same_minute_jump($src: record<geo_source>)` | DRAFT T3: consecutive points of one array in the same minute, at least dd_jump_m apart |
| `fn::geo_dd_summary($src: record<geo_source>)` | DRAFT: counts for every dual-device test on one source |
| `fn::geo_detect_noise($src: record<geo_source>, $from: datetime, $to: datetime)` | Flag noise and twins on the points of one source in [from, to) (one transaction; run month by month) |
| `fn::geo_et($t: any)` | A UTC datetime or an Eastern timestamp -> Eastern wall-clock text YYYY-MM-DD HH:MM:SS (owner 2026-11-10: every derived or enriched view is in Eastern time) |
| `fn::geo_event_ends($e: record)` | Kind, start point and end point of a visit, activity or path |
| `fn::geo_event_label($e: record)` | Address, place and Maps link shown for an event (an activity: its end; a path: none) |
| `fn::geo_event_point_flags($src: record<geo_source>, $from: datetime, $to: datetime)` | Count twin, flip and noise points inside each event of one source in [from, to) (after fn::geo_detect_noise; run month by month) |
| `fn::geo_events($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int)` | Every event of one source in [from, to), flat, in time order |
| `fn::geo_fid_rank($f: string)` | Copy fidelity -> preference rank (1 best) |
| `fn::geo_follows($src: record<geo_source>, $loc_key: string, $opts: none ` |  object) / For one place: next = where she goes from it, previous = where she comes to it from; each an edge row of fn::geo_trips, most frequent first. Same options. Read-only |
| `fn::geo_gaps($src: record<geo_source>, $which: string, $limit: int)` | Data gaps for one source: all, moved, same, after_night_moved or after_night_same; Eastern times, both ends, next event link |
| `fn::geo_hm($s: int)` | Seconds -> "3h 20m" / "45m" / "-2m" |
| `fn::geo_home_geocode()` | Set each home base point from the Radar or Google record of its exact street address |
| `fn::geo_home_on($day: string)` | The home base in effect on an Eastern day (YYYY-MM-DD): the dated one, else the default home, with defaulted = true |
| `fn::geo_homes()` | The home bases with their date ranges, address points and Maps links |
| `fn::geo_hour_grid($src: record<geo_source>)` | Visit starts by Eastern weekday and hour, for the weekday x hour grid |
| `fn::geo_label($src: record<geo_source>)` | Visit and point labels for one source (one transaction each); activities are labelled per time window |
| `fn::geo_label_activities($src: record<geo_source>, $from: datetime, $to: datetime)` | Address and place name for the start and end of every activity of a source |
| `fn::geo_label_points($src: record<geo_source>)` | Address and place name on every GPS point of a source |
| `fn::geo_label_visits($src: record<geo_source>)` | Address, place name and the separate Google place label on every visit of a source |
| `fn::geo_labels($s: any, $e: any, $at_home: none ` |  bool, $r: object) / Pure: the five night labels for one Eastern stay ($s to $e), given whether it was at home and a rules object from fn::geo_rules. overnight = the night rule away from home |
| `fn::geo_late_night($src: record<geo_source>)` | Late-night visits and activities (20 min+ inside 00:00-04:00 Eastern) in time order, with addresses and place names |
| `fn::geo_link($src: record<geo_source>)` | Run every enrichment link for one source; safe to re-run |
| `fn::geo_link_points($src: record<geo_source>)` | Link every point of a source to its Radar answer and ~11 m cell |
| `fn::geo_link_visits($src: record<geo_source>)` | Link every visit of a source to its Google place, Radar answer and the home base in effect that day |
| `fn::geo_local($t: datetime)` | UTC datetime -> US Eastern local timestamp (DST: 2nd Sunday of March 2:00 to 1st Sunday of November 2:00, rule since 2007) |
| `fn::geo_location_choices($src: record<geo_source>)` | Every visited location for the scope bar picker: real address first, Google name beside it, visit count |
| `fn::geo_location_stats($src: record<geo_source>, $order: string, $limit: int)` | Visited-location analytics rows, ordered by visits (default), overnights, late_nights, time or recent |
| `fn::geo_lsec($t: any)` | Eastern wall-clock timestamp -> seconds on the same wall clock (used only for overlap arithmetic) |
| `fn::geo_map_link($p: none ` |  geometry<point>) / Point -> clickable Google Maps link (Maps URLs API, search by coordinate) |
| `fn::geo_max_span($src: record<geo_source>, $table: string)` | Longest span of a source in geo_activity or geo_visit, as a duration |
| `fn::geo_monthly($src: record<geo_source>)` | Monthly series for the charts: visits by type, overnights at home vs away, late nights, GPS points |
| `fn::geo_mph($a: geometry<point>, $b: geometry<point>, $dt_s: number)` | Miles per hour between two fixes; a step under a minute counts as one minute (minute-resolution export) |
| `fn::geo_night_event($s: any, $e: any)` | Night event for one stay at the saved settings (wrapper over fn::geo_labels) |
| `fn::geo_night_flags($s: any, $e: any)` | Night labels for a stay with no home (activities, paths, and visits before fn::geo_apply_night_rules), at the saved settings |
| `fn::geo_noise_points($src: record<geo_source>, $from: datetime, $to: datetime, $radius_m: number)` | The noise switch as a function: points of a source in [from, to) with noise decided by the radius you pass (metres; capped at dd_far_m so far-off dual-device fixes are ne |
| `fn::geo_noise_summary($src: record<geo_source>)` | Points per noise reason (NONE = kept) and twin counts |
| `fn::geo_num_text($x: number)` | Number -> plain text (4.0 writes floats as 43.01f; the suffix is dropped) |
| `fn::geo_overlap_s($a: number, $b: number, $from_h: number, $to_h: number)` | Seconds of [a, b] (wall-clock seconds) inside a daily window from_h-to_h (wraps past midnight when to_h <= from_h) |
| `fn::geo_overnights($src: record<geo_source>, $away_only: bool)` | Overnight visits in order: address, place name, Google place, home base in effect and distance; $away_only = not at home |
| `fn::geo_overnights_where($src: record<geo_source>, $opts: object)` | Overnights by the rule you pass ({present_hour, from, to, min_hours, where}); a wrapper over fn::geo_visits_where. Read-only |
| `fn::geo_param($name: string)` | Value of one geo_parameter row by name |
| `fn::geo_pct($n: number, $of: number)` | Percentage to one decimal, 0 when the base is 0 |
| `fn::geo_place_name($r: none ` |  record<geo_radar>) / Place name from a Radar record: its place label, else its short street address |
| `fn::geo_place_radius_m()` | Metres within which two fixes count as the same place (geo_parameter:noise_stay_radius_m) |
| `fn::geo_point_codes($src: record<geo_source>, $from: datetime, $to: datetime)` | Write the readable point codes (path code + .seq) for one source in [from, to) (run year by year) |
| `fn::geo_pt($lat: any, $lng: any)` | lat, lng (number or text) -> point |
| `fn::geo_query($src: record<geo_source>, $scope: object)` | Scoped visits: filters (time, hours, weekdays, places, radius, home, types, stay length, overnight, late) and the series, calendar, grid, durations, arrivals and top plac |
| `fn::geo_radar_for($p: geometry<point>)` | Radar answer for a point: exact coordinate with a point, else nearest answer with a point in its ~110 m cell, else the exact address-only answer; plus the exact record |
| `fn::geo_radar_merge_check()` | Merge step 3: check every answered copy against the chosen answer for its coordinate (address and distance) |
| `fn::geo_radar_merge_finish()` | Merge step 4: copy counts and agreement per coordinate; rebuild the Radar cell lookup |
| `fn::geo_radar_merge_new()` | Merge step 2: add every request coordinate the old cache has and geo_radar lacks, from its best copy |
| `fn::geo_radar_merge_reset()` | Merge step 1: remove coordinates a previous merge added, mark the held ones, clear checks, set ranks |
| `fn::geo_radar_norm($s: object)` | One staged legacy Radar row -> normalised copy (shape detected from its keys) |
| `fn::geo_radar_stage_to_copy()` | Normalise every staged row into geo_radar_copy (re-runnable: clears geo_radar_copy first) |
| `fn::geo_review_activities($src: record<geo_source>)` | Flag every activity of a source that has no GPS point within its window (+-1 min) |
| `fn::geo_review_gaps($src: record<geo_source>)` | Flag every stretch longer than dwell_threshold_min with no visit, activity or path recorded (phone off, data removed) |
| `fn::geo_review_open($src: record<geo_source>, $rule: none ` |  string) / Open review findings for a source, optionally one rule, in time order |
| `fn::geo_review_paths($src: record<geo_source>)` | Classify every path of a source against its activities; flag every non-aligned path in geo_review |
| `fn::geo_rules($over: none ` |  object) / The night-label rules as one object: the saved settings (geo_parameter) with any overrides laid on top. Keys: present_hour (-1 = skip the test), overnight_from/_to/_min_h |
| `fn::geo_same_place($a: none ` |  geometry<point>, $b: none  /  geometry<point>) / True when two points are within the place radius: used by the noise rules and the at-home flag |
| `fn::geo_sequences($src: record<geo_source>, $opts: none ` |  object) / Runs of N consecutive places (length 2-5, default 3) and how many times each run happened, with the median time from leaving the first to reaching the last, and its first |
| `fn::geo_sources()` | Every loaded geo export: subject, files, date range, counts |
| `fn::geo_summary($src: record<geo_source>)` | Card summary for one export: points, paths, visits (top-level and nested), activities, enrichment and review counts |
| `fn::geo_trip_legs($src: record<geo_source>, $opts: none ` |  object) / Legs (visit -> next visit) for one source, in time order: from_key, to_key, both visits, depart/arrive (UTC), seconds between, straight-line miles. Options: from, to, max |
| `fn::geo_trips($src: record<geo_source>, $opts: none ` |  object) / The trip graph for one source in any dates: place -> place edges with trips, share_pct (of all departures from the start place; a low share is an unusual trip), average a |
| `fn::geo_twins($src: record<geo_source>, $limit: int)` | Twin fixes (both phones on her): time, distance to the earlier fix, address and Maps link |
| `fn::geo_unique_cells($src: record<geo_source>, $min_points: int)` | Unique ~11 m GPS locations with at least $min_points points, with an address and place name |
| `fn::geo_unique_places($src: record<geo_source>)` | Every unique Google place visited (level-0 visits): Google label, Radar address and place name, visits, days, times |
| `fn::geo_visits_where($src: record<geo_source>, $opts: object)` | Top-level visits with the five night labels computed live from the rules you pass (saved settings where you pass none); filter by dates, home/away/unknown and one label.  |
| `fn::geo_window_activities($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int)` | Activities starting in [$from, $to): start and end with addresses, place names and Maps links, true window count |
| `fn::geo_window_paths($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int)` | Paths (one array each) whose first point is in [$from, $to): ordered [lng, lat, unix seconds] points for animation, the same times as Eastern text, and the alignment clas |
| `fn::geo_window_points($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int)` | GPS points in [$from, $to): coordinate, Eastern time, gap and step, address, place name and Maps link, true window count |
| `fn::geo_window_visits($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int)` | Visits starting in [$from, $to): labelled rows (address, place name, Google place, Maps links) with the true window count |
