-- Timeline graph, fresh build: read functions. NS analysis, DB geo2. Needs 001-003 and the builders run.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10
-- One function per question (design §1), each taking options; nothing stored. Eastern text, miles and h/m are computed
-- here or by COMPUTED fields, never stored (owner 23:29-23:30).
-- The Platform API (modules/Probata/probata/server/geo) calls fn::geo_* with a geo_source record first: the
-- compatibility wrappers at the end keep that contract so cutover is the database name alone. They ignore the source
-- argument (one person, one export in this database) and are removed when the API is renamed.
-- Doc pages: language-primitives/idioms (graph navigation, destructuring), statements/select (GROUP BY, ORDER, LIMIT).

USE NS analysis DB geo2;

-- ---------------------------------------------------------------- address and place labels for a spot
DEFINE FUNCTION OVERWRITE fn::spot_labels($loc: option<record<location>>, $place_id: option<string>) {
    IF $loc = NONE { RETURN { address: NONE, place_name: NONE, layer: NONE, google_place_name: NONE, google_address: NONE, google_place_url: NONE, map_link: NONE, radar_match: NONE }; };
    LET $l = $loc.labels;
    LET $p = IF $place_id != NONE THEN type::record('place', $place_id) ELSE $l.google_place END;
    RETURN { address: $l.address, place_name: $l.place_name, layer: $l.layer,
             google_place_name: $p.name ?? $l.google_place_name, google_address: $p.address ?? $l.google_address, google_place_url: $p.url ?? $l.google_place_url,
             map_link: fn::map_link($loc.point), radar_match: IF $l.address != NONE THEN 'key' ELSE NONE END };
} COMMENT 'What to show for a spot, from the label cache on the location (fn::build_location_labels): Radar address and place label, the Google place (by the visit place id when given), a Maps link';

DEFINE FUNCTION OVERWRITE fn::match_m($p: option<geometry<point>>, $loc: option<record<location>>) {
    IF $p = NONE OR $loc = NONE { RETURN { request_m: NONE, answer_m: NONE }; };
    LET $e = (SELECT out.request AS req, out.radar.hits[0].point AS hp FROM resolved_to WHERE in = $loc AND provider = 'radar' LIMIT 1)[0];
    RETURN { request_m: IF $e.req != NONE THEN math::fixed(geo::distance($p, $e.req), 1) ELSE NONE END,
             answer_m: IF $e.hp != NONE THEN math::fixed(geo::distance($p, $e.hp), 1) ELSE NONE END };
} COMMENT 'Metres from a record own coordinate to the coordinate sent for its spot and to the hit point returned';

-- ---------------------------------------------------------------- export, summary, homes
DEFINE FUNCTION OVERWRITE fn::exports() {
    RETURN (SELECT id, record::id(id) AS sha256, subject, file_names, first_start, last_end, segment_count, point_count, loaded_at FROM export ORDER BY loaded_at);
} COMMENT 'Every loaded export: subject, files, date range, counts';

DEFINE FUNCTION OVERWRITE fn::summary() {
    LET $x = (SELECT * FROM ONLY export LIMIT 1);
    RETURN { source: $x.id, subject: $x.subject, first_et: fn::et($x.first_start), last_et: fn::et($x.last_end),
             timezone: 'Eastern (America/New_York, US DST rule since 2007); every time shown is Eastern', crs: 'WGS84 (EPSG:4326); points are [lng, lat]',
             points: (SELECT count() AS n FROM track_point GROUP ALL)[0].n ?? 0, paths: (SELECT count() AS n FROM track GROUP ALL)[0].n ?? 0,
             visits_top_level: (SELECT count() AS n FROM visited WHERE level = 0 GROUP ALL)[0].n ?? 0,
             visits_nested: (SELECT count() AS n FROM visited WHERE level > 0 GROUP ALL)[0].n ?? 0,
             activities: ((SELECT count() AS n FROM driving_to GROUP ALL)[0].n ?? 0) + ((SELECT count() AS n FROM walking_to GROUP ALL)[0].n ?? 0)
                       + ((SELECT count() AS n FROM cycling_to GROUP ALL)[0].n ?? 0) + ((SELECT count() AS n FROM travelled_to GROUP ALL)[0].n ?? 0),
             visits_with_address: (SELECT count() AS n FROM visited WHERE array::len(out->resolved_to[WHERE hit_id != NONE]) > 0 GROUP ALL)[0].n ?? 0,
             visits_with_google_place: (SELECT count() AS n FROM visited WHERE place_id != NONE AND type::record('place', place_id).name != NONE GROUP ALL)[0].n ?? 0,
             points_with_address: (SELECT count() AS n FROM resolved_to WHERE meta::tb(in) = 'track_point' AND hit_id != NONE GROUP ALL)[0].n ?? 0,
             review_open: (SELECT count() AS n FROM review_flag WHERE reviewed = false GROUP ALL)[0].n ?? 0,
             visit_method: 'source-supplied (Google Timeline semantic segments); none inferred', loaded_at: $x.loaded_at };
} COMMENT 'Card summary: counts of fixes, tracks, visits (top-level and nested), trips, resolved addresses, Google places, open review flags';

DEFINE FUNCTION OVERWRITE fn::homes() {
    RETURN (SELECT id, address, time::format(from, '%Y-%m-%d') AS start_date, IF time::year(to) >= 9999 THEN NONE ELSE time::format(to, '%Y-%m-%d') END AS end_date,
                   out.point AS location, 'lived_at' AS address_source, fn::map_link(out.point) AS map_link, confidence, note
            FROM lived_at WHERE in = person:katrina_kinzel ORDER BY from);
} COMMENT 'The homes with their date ranges, points and Maps links';

-- ---------------------------------------------------------------- windows (the map layers)
DEFINE FUNCTION OVERWRITE fn::export_sha() { RETURN record::id((SELECT VALUE id FROM ONLY export LIMIT 1)); } COMMENT 'The sha256 of the one loaded export, the first element of every segment id';

DEFINE FUNCTION OVERWRITE fn::visits_between($from: datetime, $to: datetime, $limit: int) {
    LET $x = fn::export_sha();
    LET $total = (SELECT count() AS n FROM visited:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0;
    LET $rows = SELECT id, start_et, end_et, duration_hm, duration_s, semantic AS type, level = 0 AS level0,
                       (point ?? out.point).coordinates[0] AS lng, (point ?? out.point).coordinates[1] AS lat, probability AS visit_probability, place_probability,
                       address, place_name, google_place_name, google_address, google_place_url, map_link,
                       IF out.labels.address != NONE THEN 'key' ELSE NONE END AS radar_match, fn::match_m(point, out) AS m,
                       derived.overnight AS overnight, derived.at_home AS at_home, derived.home_address AS home_address, derived.home_distance_mi AS home_distance_mi
                FROM visited:[$x, $from]..[$x, $to] LIMIT $limit;
    RETURN { rows: (SELECT *, m.request_m AS radar_request_m, m.answer_m AS radar_answer_m OMIT m FROM $rows),
             total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'Visits starting in [from, to), read as a record range over visited:[export, start, segment]: labels (computed through the spot), home, night flags, match metres, with the true window count';

DEFINE FUNCTION OVERWRITE fn::trips_between($from: datetime, $to: datetime, $limit: int) {
    LET $x = fn::export_sha();
    LET $sel = |$t: string| (SELECT id, start_et, end_et, duration_hm, mode AS type, IF mode = 'TIMELINE_MEMORY' THEN 'timelineMemory' ELSE 'activity' END AS raw_type,
                                    distance_mi, (from_point ?? from.point).coordinates AS start, (to_point ?? out.point).coordinates AS end,
                                    start_address, start_place_name, start_map_link, end_address, end_place_name, end_map_link,
                                    derived.overnight AS overnight, derived.night_event AS night_event, derived.late_night AS late_night, start AS s
                             FROM type::range($t, [$x, $from], [$x, $to]));
    LET $all = array::concat(array::concat($sel('driving_to'), $sel('walking_to')), array::concat($sel('cycling_to'), $sel('travelled_to')));
    LET $sorted = array::slice((SELECT * FROM $all ORDER BY s), 0, $limit);
    RETURN { rows: (SELECT * OMIT s FROM $sorted),
             total_in_window: array::len($all), truncated: array::len($all) > array::len($sorted), limit: $limit, from: $from, to: $to };
} COMMENT 'Trips (all four modes) starting in [from, to), in time order: mode, both ends with labels, distance, night flags';

DEFINE FUNCTION OVERWRITE fn::tracks_between($from: datetime, $to: datetime, $limit: int) {
    LET $x = fn::export_sha();
    LET $total = (SELECT count() AS n FROM track:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0;
    LET $rows = SELECT id, start_et, end_et, fn::hm(derived.duration_s ?? 0) AS duration_hm,
                       IF derived.distance_m != NONE THEN math::fixed(derived.distance_m / 1609.344f, 2) ELSE NONE END AS distance_mi,
                       derived.alignment AS alignment, derived.trip AS activity, point_count,
                       (SELECT VALUE [point.coordinates[0], point.coordinates[1], time::unix(time)] FROM track_point WHERE track = $parent.id ORDER BY seq) AS points,
                       (SELECT VALUE fn::et(time) FROM track_point WHERE track = $parent.id ORDER BY seq) AS point_times_et,
                       (SELECT VALUE derived.noise = true FROM track_point WHERE track = $parent.id ORDER BY seq) AS point_noise,
                       (SELECT VALUE derived.noise_m FROM track_point WHERE track = $parent.id ORDER BY seq) AS point_noise_m,
                       (SELECT count() AS n FROM track_point WHERE track = $parent.id AND derived.noise = true GROUP ALL)[0].n ?? 0 AS noise_points,
                       string::concat(time::format(fn::local(derived.first_fix ?? start), '%Y%m%d_%H%M'), '_P') AS code
                FROM track:[$x, $from]..[$x, $to] LIMIT $limit;
    RETURN { rows: $rows, total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'GPS tracks starting in [from, to): every fix as [lng, lat, unix] in order, Eastern times, noise verdicts, length';

DEFINE FUNCTION OVERWRITE fn::points_between($from: datetime, $to: datetime, $limit: int) {
    LET $x = fn::export_sha();
    LET $total = (SELECT count() AS n FROM track_point:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0;
    LET $rows = SELECT id, time_et, point.coordinates[0] AS lng, point.coordinates[1] AS lat, track AS path,
                       IF derived.gap_prev_s != NONE THEN fn::hm(derived.gap_prev_s) ELSE NONE END AS gap_prev_hm,
                       IF derived.step_m != NONE THEN math::fixed(derived.step_m / 1609.344f, 2) ELSE NONE END AS step_mi,
                       derived.duplicate_of AS duplicate_of, string::concat(time::format(fn::local(time), '%Y%m%d_%H%M'), '_X') AS code,
                       derived.noise_m AS noise_m, derived.noise AS noise, derived.noise_reason AS noise_reason, derived.twin_of AS twin_of, derived.twin_m AS twin_m, derived.flip AS flip,
                       (SELECT out.radar.hits[0].formattedAddress AS address, out.radar.hits[0].placeLabel ?? out.radar.hits[0].addressLabel AS place_name,
                               request_m AS radar_request_m, answer_m AS radar_answer_m FROM resolved_to WHERE in = $parent.id AND hit_id != NONE LIMIT 1)[0] AS r,
                       fn::map_link(point) AS map_link
                FROM track_point:[$x, $from]..[$x, $to] LIMIT $limit;
    RETURN { rows: (SELECT *, r.address AS address, r.place_name AS place_name, IF r != NONE THEN 'key' ELSE NONE END AS radar_match,
                           r.radar_request_m AS radar_request_m, r.radar_answer_m AS radar_answer_m OMIT r FROM $rows),
             total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'GPS fixes in [from, to): Eastern time, coordinates, track, gap and step from the previous fix, noise verdicts, the address the fix resolved to';

-- ---------------------------------------------------------------- the location picker
DEFINE FUNCTION OVERWRITE fn::location_choices() {
    LET $g = SELECT out AS loc, count() AS visits, array::first(array::filter(array::distinct(place_id), |$p: any| $p != NONE)) AS place_id
             FROM visited WHERE in = person:katrina_kinzel AND level = 0 GROUP BY loc;
    RETURN (SELECT loc.key AS loc_key, l.address AS address, l.google_place_name AS google_place_name, l.place_name AS place_name, l.google_address AS google_address,
                   visits, loc.point.coordinates[1] AS lat, loc.point.coordinates[0] AS lng, l.map_link AS map_link
            FROM (SELECT loc, visits, fn::spot_labels(loc, place_id) AS l FROM $g) ORDER BY visits DESC);
} COMMENT 'Every visited spot for the scope-bar picker: key, address, Google name, visit count, point';

-- ---------------------------------------------------------------- compatibility wrappers for the Platform API (fn::geo_* with a source record it ignores)
DEFINE FUNCTION OVERWRITE fn::geo_sources() { RETURN fn::exports(); } COMMENT 'API wrapper: fn::exports';
DEFINE FUNCTION OVERWRITE fn::geo_summary($src: record) { RETURN fn::summary(); } COMMENT 'API wrapper: fn::summary';
DEFINE FUNCTION OVERWRITE fn::geo_homes() { RETURN fn::homes(); } COMMENT 'API wrapper: fn::homes';
DEFINE FUNCTION OVERWRITE fn::geo_window_visits($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::visits_between($from, $to, $limit); } COMMENT 'API wrapper: fn::visits_between';
DEFINE FUNCTION OVERWRITE fn::geo_window_activities($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::trips_between($from, $to, $limit); } COMMENT 'API wrapper: fn::trips_between';
DEFINE FUNCTION OVERWRITE fn::geo_window_paths($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::tracks_between($from, $to, $limit); } COMMENT 'API wrapper: fn::tracks_between';
DEFINE FUNCTION OVERWRITE fn::geo_window_points($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::points_between($from, $to, $limit); } COMMENT 'API wrapper: fn::points_between';
DEFINE FUNCTION OVERWRITE fn::geo_location_choices($src: record) { RETURN fn::location_choices(); } COMMENT 'API wrapper: fn::location_choices';
