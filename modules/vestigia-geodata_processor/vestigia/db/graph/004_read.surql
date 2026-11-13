-- Timeline graph, fresh build: read functions. NS analysis, DB geo2. Needs 001-003 and the builders run.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10; Claude Code · Opus · 2026-11-13
-- Reads now take their scope from fn::scope (023): a trailing optional $o with export / person / format, never $subject.
-- One function per question (design §1), each taking options; nothing stored. Eastern text, miles and h/m are computed
-- here or by COMPUTED fields, never stored (owner 23:29-23:30).
-- The Platform API (modules/Probata/probata/server/geo) calls fn::geo_* with a geo_source record first: the
-- compatibility wrappers at the end keep that contract so cutover is the database name alone. They pass the source's
-- id (the export sha256) to the read as { export } and are removed when the API is renamed.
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

DEFINE FUNCTION OVERWRITE fn::summary($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $recs = array::map($xs, |$x: string| type::record('export', $x));
    -- source, subject and loaded_at describe the first export in scope; the dates and counts cover every export in scope
    LET $x = IF array::len($xs) > 0 THEN (SELECT * FROM ONLY $recs[0]) ELSE NONE END;
    LET $span = (SELECT time::min(first_start) AS a, time::max(last_end) AS b FROM export WHERE record::id(id) INSIDE $xs GROUP ALL)[0];
    -- counts by one id range per export (each record id starts with the export sha), open-ended in time
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    LET $sum = |$f: any| math::sum(array::map($xs, $f));
    RETURN { source: $x.id, subject: $x.subject, first_et: fn::et($span.a), last_et: fn::et($span.b),
             timezone: 'Eastern (America/New_York, US DST rule since 2007); every time shown is Eastern', crs: 'WGS84 (EPSG:4326); points are [lng, lat]',
             points: $sum(|$x: string| (SELECT count() AS n FROM track_point:[$x, $a]..[$x, $z] GROUP ALL)[0].n ?? 0),
             paths: $sum(|$x: string| (SELECT count() AS n FROM track:[$x, $a]..[$x, $z] GROUP ALL)[0].n ?? 0),
             visits_top_level: $sum(|$x: string| (SELECT count() AS n FROM visited:[$x, $a]..[$x, $z] WHERE level = 0 GROUP ALL)[0].n ?? 0),
             visits_nested: $sum(|$x: string| (SELECT count() AS n FROM visited:[$x, $a]..[$x, $z] WHERE level > 0 GROUP ALL)[0].n ?? 0),
             activities: $sum(|$x: string| ((SELECT count() AS n FROM driving_to:[$x, $a]..[$x, $z] GROUP ALL)[0].n ?? 0) + ((SELECT count() AS n FROM walking_to:[$x, $a]..[$x, $z] GROUP ALL)[0].n ?? 0)
                       + ((SELECT count() AS n FROM cycling_to:[$x, $a]..[$x, $z] GROUP ALL)[0].n ?? 0) + ((SELECT count() AS n FROM travelled_to:[$x, $a]..[$x, $z] GROUP ALL)[0].n ?? 0)),
             visits_with_address: $sum(|$x: string| (SELECT count() AS n FROM visited:[$x, $a]..[$x, $z] WHERE array::len(out->resolved_to[WHERE hit_id != NONE]) > 0 GROUP ALL)[0].n ?? 0),
             visits_with_google_place: $sum(|$x: string| (SELECT count() AS n FROM visited:[$x, $a]..[$x, $z] WHERE place_id != NONE AND type::record('place', place_id).name != NONE GROUP ALL)[0].n ?? 0),
             points_with_address: (SELECT count() AS n FROM resolved_to WHERE hit_id != NONE AND (IF meta::tb(in) = 'track_point' THEN record::id(in)[0] INSIDE $xs ELSE false END) GROUP ALL)[0].n ?? 0,
             review_open: (SELECT count() AS n FROM review_flag WHERE reviewed = false AND about.export INSIDE $recs GROUP ALL)[0].n ?? 0,
             visit_method: 'source-supplied (Google Timeline semantic segments); none inferred', loaded_at: $x.loaded_at };
} COMMENT 'Card summary for the exports in scope (options export / person / format; every export when none): counts of fixes, tracks, visits (top-level and nested), trips, resolved addresses, Google places, open review flags about those records. source, subject and loaded_at are the first export in scope; an unknown export gives zero counts';

DEFINE FUNCTION OVERWRITE fn::homes($o: option<object>) {
    LET $people = fn::scope($o).people;
    RETURN (SELECT id, address, time::format(from, '%Y-%m-%d') AS start_date, IF time::year(to) >= 9999 THEN NONE ELSE time::format(to, '%Y-%m-%d') END AS end_date,
                   out.point AS location, 'lived_at' AS address_source, fn::map_link(out.point) AS map_link, confidence, note
            FROM lived_at WHERE in INSIDE $people ORDER BY from);
} COMMENT 'The homes of the people in scope (options export / person / format; everyone when none) with their date ranges, points and Maps links';

-- ---------------------------------------------------------------- windows (the map layers)
DEFINE FUNCTION OVERWRITE fn::export_sha() { RETURN record::id((SELECT VALUE id FROM ONLY export LIMIT 1)); } COMMENT 'The sha256 of the one loaded export, the first element of every segment id';

DEFINE FUNCTION OVERWRITE fn::visits_between($from: datetime, $to: datetime, $limit: int, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $total = math::sum(array::map($xs, |$x: string| (SELECT count() AS n FROM visited:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0));
    LET $read = array::flatten(array::map($xs, |$x: string| (SELECT id, start_et, end_et, duration_hm, duration_s, semantic AS type, level = 0 AS level0,
                       (point ?? out.point).coordinates[0] AS lng, (point ?? out.point).coordinates[1] AS lat, probability AS visit_probability, place_probability,
                       address, place_name, google_place_name, google_address, google_place_url, map_link,
                       IF out.labels.address != NONE THEN 'key' ELSE NONE END AS radar_match, fn::match_m(point, out) AS m,
                       derived.overnight AS overnight, derived.at_home AS at_home, derived.home_address AS home_address, derived.home_distance_mi AS home_distance_mi
                FROM visited:[$x, $from]..[$x, $to] LIMIT $limit)));
    LET $rows = array::slice($read, 0, $limit);
    RETURN { rows: (SELECT *, m.request_m AS radar_request_m, m.answer_m AS radar_answer_m OMIT m FROM $rows),
             total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'Visits starting in [from, to) of the exports in scope ($o: export / person / format; every export when none), read as one record range over visited:[export, start, segment] per export: labels (computed through the spot), home, night flags, match metres, with the true window count';

DEFINE FUNCTION OVERWRITE fn::trips_between($from: datetime, $to: datetime, $limit: int, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    -- One literal record-id range per trip table and export (4.0.1's type::range takes one argument, so the old
    -- type::range($t, a, b) form failed on every call); the ids are then read once with the shared projection.
    LET $ids = array::flatten(array::map($xs, |$x: string| array::concat(
        array::concat((SELECT VALUE id FROM driving_to:[$x, $from]..[$x, $to]), (SELECT VALUE id FROM walking_to:[$x, $from]..[$x, $to])),
        array::concat((SELECT VALUE id FROM cycling_to:[$x, $from]..[$x, $to]), (SELECT VALUE id FROM travelled_to:[$x, $from]..[$x, $to])))));
    LET $all = SELECT id, start_et, end_et, duration_hm, mode AS type, IF mode = 'TIMELINE_MEMORY' THEN 'timelineMemory' ELSE 'activity' END AS raw_type,
                      distance_mi, (from_point ?? from.point).coordinates AS start, (to_point ?? out.point).coordinates AS end,
                      start_address, start_place_name, start_map_link, end_address, end_place_name, end_map_link,
                      derived.overnight AS overnight, derived.night_event AS night_event, derived.late_night AS late_night, start AS s
               FROM $ids;
    LET $sorted = array::slice((SELECT * FROM $all ORDER BY s), 0, $limit);
    RETURN { rows: (SELECT * OMIT s FROM $sorted),
             total_in_window: array::len($all), truncated: array::len($all) > array::len($sorted), limit: $limit, from: $from, to: $to };
} COMMENT 'Trips (all four modes) of the exports in scope ($o: export / person / format) starting in [from, to), in time order: mode, both ends with labels, distance, night flags';

DEFINE FUNCTION OVERWRITE fn::tracks_between($from: datetime, $to: datetime, $limit: int, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $total = math::sum(array::map($xs, |$x: string| (SELECT count() AS n FROM track:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0));
    -- ids per export inside the closure, the projection (five reads of the fixes per track) outside it
    LET $ids = array::slice(array::flatten(array::map($xs, |$x: string| (SELECT VALUE id FROM track:[$x, $from]..[$x, $to] LIMIT $limit))), 0, $limit);
    LET $rows = SELECT id, start_et, end_et, fn::hm(derived.duration_s ?? 0) AS duration_hm,
                       IF derived.distance_m != NONE THEN math::fixed(derived.distance_m / 1609.344f, 2) ELSE NONE END AS distance_mi,
                       derived.alignment AS alignment, derived.trip AS activity, point_count,
                       (SELECT VALUE [point.coordinates[0], point.coordinates[1], time::unix(time)] FROM track_point WHERE track = $parent.id ORDER BY seq) AS points,
                       (SELECT VALUE fn::et(time) FROM track_point WHERE track = $parent.id ORDER BY seq) AS point_times_et,
                       (SELECT VALUE derived.noise = true FROM track_point WHERE track = $parent.id ORDER BY seq) AS point_noise,
                       (SELECT VALUE derived.noise_m FROM track_point WHERE track = $parent.id ORDER BY seq) AS point_noise_m,
                       (SELECT count() AS n FROM track_point WHERE track = $parent.id AND derived.noise = true GROUP ALL)[0].n ?? 0 AS noise_points,
                       string::concat(time::format(fn::local(derived.first_fix ?? start), '%Y%m%d_%H%M'), '_P') AS code
                FROM $ids;
    RETURN { rows: $rows, total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'GPS tracks of the exports in scope ($o: export / person / format) starting in [from, to): every fix as [lng, lat, unix] in order, Eastern times, noise verdicts, length';

DEFINE FUNCTION OVERWRITE fn::points_between($from: datetime, $to: datetime, $limit: int, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $total = math::sum(array::map($xs, |$x: string| (SELECT count() AS n FROM track_point:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0));
    LET $read = array::flatten(array::map($xs, |$x: string| (SELECT id, time_et, point.coordinates[0] AS lng, point.coordinates[1] AS lat, track AS path,
                       IF derived.gap_prev_s != NONE THEN fn::hm(derived.gap_prev_s) ELSE NONE END AS gap_prev_hm,
                       IF derived.step_m != NONE THEN math::fixed(derived.step_m / 1609.344f, 2) ELSE NONE END AS step_mi,
                       derived.duplicate_of AS duplicate_of, string::concat(time::format(fn::local(time), '%Y%m%d_%H%M'), '_X') AS code,
                       derived.noise_m AS noise_m, derived.noise AS noise, derived.noise_reason AS noise_reason, derived.twin_of AS twin_of, derived.twin_m AS twin_m, derived.flip AS flip,
                       (SELECT out.radar.hits[0].formattedAddress AS address, out.radar.hits[0].placeLabel ?? out.radar.hits[0].addressLabel AS place_name,
                               request_m AS radar_request_m, answer_m AS radar_answer_m FROM resolved_to WHERE in = $parent.id AND hit_id != NONE LIMIT 1)[0] AS r,
                       fn::map_link(point) AS map_link
                FROM track_point:[$x, $from]..[$x, $to] LIMIT $limit)));
    LET $rows = array::slice($read, 0, $limit);
    RETURN { rows: (SELECT *, r.address AS address, r.place_name AS place_name, IF r != NONE THEN 'key' ELSE NONE END AS radar_match,
                           r.radar_request_m AS radar_request_m, r.radar_answer_m AS radar_answer_m OMIT r FROM $rows),
             total_in_window: $total, truncated: $total > array::len($rows), limit: $limit, from: $from, to: $to };
} COMMENT 'GPS fixes of the exports in scope ($o: export / person / format) in [from, to): Eastern time, coordinates, track, gap and step from the previous fix, noise verdicts, the address the fix resolved to';

-- ---------------------------------------------------------------- the location picker
DEFINE FUNCTION OVERWRITE fn::location_choices($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $g = SELECT out AS loc, count() AS visits, array::first(array::filter(array::distinct(place_id), |$p: any| $p != NONE)) AS place_id
             FROM visited WHERE record::id(id)[0] INSIDE $xs AND level = 0 GROUP BY loc;
    RETURN (SELECT loc.key AS loc_key, l.address AS address, l.google_place_name AS google_place_name, l.place_name AS place_name, l.google_address AS google_address,
                   visits, loc.point.coordinates[1] AS lat, loc.point.coordinates[0] AS lng, l.map_link AS map_link
            FROM (SELECT loc, visits, fn::spot_labels(loc, place_id) AS l FROM $g) ORDER BY visits DESC);
} COMMENT 'Every spot visited in the exports in scope ($o: export / person / format) for the scope-bar picker: key, address, Google name, visit count, point';

-- ---------------------------------------------------------------- compatibility wrappers for the Platform API (fn::geo_* with a source record: its id is the export sha256)
DEFINE FUNCTION OVERWRITE fn::geo_sources() { RETURN fn::exports(); } COMMENT 'API wrapper: fn::exports';
DEFINE FUNCTION OVERWRITE fn::geo_summary($src: record) { RETURN fn::summary({ export: record::id($src) }); } COMMENT 'API wrapper: fn::summary for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_homes() { RETURN fn::homes(); } COMMENT 'API wrapper: fn::homes (everyone in the database; the route names no source)';
DEFINE FUNCTION OVERWRITE fn::geo_window_visits($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::visits_between($from, $to, $limit, { export: record::id($src) }); } COMMENT 'API wrapper: fn::visits_between for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_window_activities($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::trips_between($from, $to, $limit, { export: record::id($src) }); } COMMENT 'API wrapper: fn::trips_between for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_window_paths($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::tracks_between($from, $to, $limit, { export: record::id($src) }); } COMMENT 'API wrapper: fn::tracks_between for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_window_points($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::points_between($from, $to, $limit, { export: record::id($src) }); } COMMENT 'API wrapper: fn::points_between for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_location_choices($src: record) { RETURN fn::location_choices({ export: record::id($src) }); } COMMENT 'API wrapper: fn::location_choices for the export named by the source id';
