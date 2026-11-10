-- Vestigia geo: read functions for the Workbench Geo Data card and its map, table and charts.
-- Noise is a switch, not a deletion (owner 2026-11-10 10:53: "a toggle so we can either be on or off"): every point row
-- carries noise / noise_reason / twin_of / flip and every path carries point_noise (one flag per point, same order); the
-- reader hides or shows them. fn::geo_detect_noise (0014) writes the flags.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002-0007.
--
-- Owner, 2026-11-10 08:41: "build it" (plan docs/plans/2026-11-10-geo-visualization-plan.md, defaults).
-- The Platform API calls only these functions; no SurrealQL lives in route code. Every window function reads
-- the time-keyed *_t tables by record range, returns at most $limit rows and always reports the true count for
-- the window (total_in_window) and whether it was cut (truncated), so a window is never shown as the whole record.
-- Definitions shown to the reader (design contract 03-interactions, Geo Data):
--   point  = one GPS fix the export recorded (time to the minute, WGS84 coordinate);
--   path   = one array of points as Google grouped it (no line is implied between sparse points);
--   visit  = a stay Google supplied in the export (source-supplied; nothing here is inferred);
--   activity = a movement segment Google supplied, with its start and end.
-- Times are UTC with an Eastern copy (US DST rule since 2007, fn::geo_local).

USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_sources() {
    RETURN SELECT id, record::id(id) AS sha256, subject, file_names, first_start, last_end, segment_count, point_count,
                  loaded_at FROM geo_source ORDER BY loaded_at;
} COMMENT 'Every loaded geo export: subject, files, date range, counts';

DEFINE FUNCTION OVERWRITE fn::geo_summary($src: record<geo_source>) {
    LET $sha = record::id($src);
    RETURN {
        source: $src, subject: $src.subject, first_et: fn::geo_et($src.first_start), last_et: fn::geo_et($src.last_end),
        timezone: 'Eastern (America/New_York, US DST rule since 2007); every time shown is Eastern', crs: 'WGS84 (EPSG:4326)',
        points: (SELECT count() AS n FROM geo_point_t:[$sha]..[$sha, ..] GROUP ALL)[0].n ?? 0,
        paths: (SELECT count() AS n FROM geo_path_t:[$sha]..[$sha, ..] GROUP ALL)[0].n ?? 0,
        visits_top_level: (SELECT count() AS n FROM geo_visit_t:[$sha]..[$sha, ..] WHERE level0 = true GROUP ALL)[0].n ?? 0,
        visits_nested: (SELECT count() AS n FROM geo_visit_t:[$sha]..[$sha, ..] WHERE level0 = false GROUP ALL)[0].n ?? 0,
        activities: (SELECT count() AS n FROM geo_activity_t:[$sha]..[$sha, ..] GROUP ALL)[0].n ?? 0,
        visits_with_address: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND address != NONE GROUP ALL)[0].n ?? 0,
        visits_with_google_place: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND google_place_name != NONE GROUP ALL)[0].n ?? 0,
        points_with_address: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND address != NONE GROUP ALL)[0].n ?? 0,
        review_open: (SELECT count() AS n FROM geo_review WHERE source = $src AND reviewed = false GROUP ALL)[0].n ?? 0,
        visit_method: 'source-supplied (Google Timeline semantic segments); none inferred',
        loaded_at: $src.loaded_at
    };
} COMMENT 'Card summary for one export: points, paths, visits (top-level and nested), activities, enrichment and review counts';

DEFINE FUNCTION OVERWRITE fn::geo_window_visits($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int) {
    LET $sha = record::id($src);
    LET $total = (SELECT count() AS n FROM geo_visit_t:[$sha, $from]..[$sha, $to] GROUP ALL)[0].n ?? 0;
    LET $ids = SELECT VALUE of FROM geo_visit_t:[$sha, $from]..[$sha, $to] LIMIT $limit;
    LET $rows = array::map($ids, |$v| {
        LET $d = type::record('geo_visit_d', record::id($v));
        RETURN { id: $v, start_et: fn::geo_et($d.start_local), end_et: fn::geo_et($d.end_local),
                 duration_hm: $d.duration_hm, duration_s: $d.duration_s, type: $v.semantic_type, level0: $d.level0,
                 lng: $v.location.coordinates[0], lat: $v.location.coordinates[1],
                 visit_probability: $v.visit_probability, place_probability: $v.place_probability,
                 address: $d.address, place_name: $d.place_name, google_place_name: $d.google_place_name,
                 google_address: $d.google_address, google_place_url: $d.google_place_url, map_link: $d.map_link,
                 overnight: $d.overnight, at_home: $d.at_home, home_address: $d.home.address,
                 home_distance_mi: $d.home_distance_mi, radar_match: $d.radar_match,
                 radar_request_m: $d.radar_request_m, radar_answer_m: $d.radar_answer_m };
    });
    RETURN { rows: $rows, total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'Visits starting in [$from, $to): labelled rows (address, place name, Google place, Maps links) with the true window count';

DEFINE FUNCTION OVERWRITE fn::geo_window_activities($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int) {
    LET $sha = record::id($src);
    LET $total = (SELECT count() AS n FROM geo_activity_t:[$sha, $from]..[$sha, $to] GROUP ALL)[0].n ?? 0;
    LET $ids = SELECT VALUE of FROM geo_activity_t:[$sha, $from]..[$sha, $to] LIMIT $limit;
    LET $rows = array::map($ids, |$a| {
        LET $d = type::record('geo_activity_d', record::id($a));
        RETURN { id: $a, start_et: fn::geo_et($d.start_local), end_et: fn::geo_et($d.end_local),
                 duration_hm: $d.duration_hm, type: $a.activity_type, raw_type: $a.raw_type, distance_mi: $d.distance_mi,
                 start: $a.start_location.coordinates, end: $a.end_location.coordinates,
                 start_address: $d.start_address, start_place_name: $d.start_place_name, start_map_link: $d.start_map_link,
                 end_address: $d.end_address, end_place_name: $d.end_place_name, end_map_link: $d.end_map_link,
                 route_points: $d.route_points, overnight: $d.overnight };
    });
    RETURN { rows: $rows, total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'Activities starting in [$from, $to): start and end with addresses, place names and Maps links, true window count';

DEFINE FUNCTION OVERWRITE fn::geo_window_paths($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int) {
    LET $sha = record::id($src);
    LET $total = (SELECT count() AS n FROM geo_path_t:[$sha, $from]..[$sha, $to] GROUP ALL)[0].n ?? 0;
    LET $ids = SELECT VALUE of FROM geo_path_t:[$sha, $from]..[$sha, $to] LIMIT $limit;
    LET $rows = array::map($ids, |$p| {
        LET $d = type::record('geo_path_d', record::id($p));
        LET $seg = record::id($p)[1];
        -- Points are keyed [sha, segment_index, seq]: one record-range read per path, already in seq order.
        LET $pts = SELECT location.coordinates AS c, time_utc AS t, type::record('geo_point_d', record::id(id)).noise ?? false AS n, type::record('geo_point_d', record::id(id)).noise_m AS m
                   FROM geo_point:[$sha, $seg]..=[$sha, $seg, 999999];
        RETURN { id: $p, start_et: fn::geo_et($d.start_local), end_et: fn::geo_et($d.end_local), duration_hm: $d.duration_hm,
                 distance_mi: $d.distance_mi, alignment: $d.alignment, activity: $d.activity, point_count: $p.point_count,
                 points: array::map($pts, |$q| [$q.c[0], $q.c[1], time::unix($q.t)]),
                 point_times_et: array::map($pts, |$q| fn::geo_et($q.t)),
                 point_noise: array::map($pts, |$q| $q.n), point_noise_m: array::map($pts, |$q| $q.m), noise_points: array::len(array::filter($pts, |$q| $q.n)),
                 code: fn::geo_code($d.first_point_utc ?? $p.start_utc, 'P') };
    });
    RETURN { rows: $rows, total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'Paths (one array each) whose first point is in [$from, $to): ordered [lng, lat, unix seconds] points for animation, the same times as Eastern text, and the alignment class';

DEFINE FUNCTION OVERWRITE fn::geo_window_points($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int) {
    LET $sha = record::id($src);
    LET $total = (SELECT count() AS n FROM geo_point_t:[$sha, $from]..[$sha, $to] GROUP ALL)[0].n ?? 0;
    LET $ids = SELECT VALUE of FROM geo_point_t:[$sha, $from]..[$sha, $to] LIMIT $limit;
    LET $rows = array::map($ids, |$p| {
        LET $d = type::record('geo_point_d', record::id($p));
        RETURN { id: $p, time_et: fn::geo_et($d.time_local), lng: $p.location.coordinates[0],
                 lat: $p.location.coordinates[1], path: $p.path, gap_prev_hm: $d.gap_prev_hm, step_mi: $d.step_mi,
                 duplicate_of: $d.duplicate_of, code: $d.code, noise_m: $d.noise_m, noise: $d.noise ?? false, noise_reason: $d.noise_reason,
                 twin_of: $d.twin_of, twin_m: $d.twin_m, flip: $d.flip ?? false, address: $d.address, place_name: $d.place_name, map_link: $d.map_link,
                 radar_match: $d.radar_match, radar_request_m: $d.radar_request_m, radar_answer_m: $d.radar_answer_m };
    });
    RETURN { rows: $rows, total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'GPS points in [$from, $to): coordinate, Eastern time, gap and step, address, place name and Maps link, true window count';

DEFINE FUNCTION OVERWRITE fn::geo_homes() {
    RETURN SELECT id, address, start_date, end_date, address_location ?? location AS location, address_source,
                  fn::geo_map_link(address_location ?? location) AS map_link FROM geo_home_base ORDER BY start_date;
} COMMENT 'The home bases with their date ranges, address points and Maps links';

DEFINE FUNCTION OVERWRITE fn::geo_monthly($src: record<geo_source>) {
    LET $v = SELECT time::format(start_local, '%Y-%m') AS month, of.semantic_type AS type, overnight, overnight_home,
                    late_night AS late
             FROM geo_visit_d WHERE source = $src AND level0 = true;
    RETURN {
        visits_by_type: (SELECT month, type, count() AS n FROM $v GROUP BY month, type ORDER BY month),
        overnights: (SELECT month, count(overnight_home = true) AS at_home, count(overnight = true) AS away FROM $v
                     WHERE overnight = true OR overnight_home = true GROUP BY month ORDER BY month),
        late_night: (SELECT month, count() AS n FROM $v WHERE late = true GROUP BY month ORDER BY month),
        points: (SELECT time::format(time_local, '%Y-%m') AS month, count() AS n FROM geo_point_d WHERE source = $src
                 GROUP BY month ORDER BY month)
    };
} COMMENT 'Monthly series for the charts: visits by type, overnights at home vs away, late nights, GPS points';

DEFINE FUNCTION OVERWRITE fn::geo_hour_grid($src: record<geo_source>) {
    RETURN SELECT weekday, hour_local AS hour, count() AS n FROM geo_visit_d
           WHERE source = $src AND level0 = true GROUP BY weekday, hour ORDER BY weekday, hour;
} COMMENT 'Visit starts by Eastern weekday and hour, for the weekday x hour grid';
