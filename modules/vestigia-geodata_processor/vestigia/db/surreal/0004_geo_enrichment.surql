-- Vestigia geo: place enrichment (Google, Radar), home bases, and the location and late-night/overnight analysis.
-- Byline: Claude Code · Opus 5.5 · 2026-11-09
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0001-0003.
--
-- Owner, 2026-11-09: keep enrichments separate from raw data tables; wanted from the sample databases:
-- unique locations and location analysis, late-night or overnight activity and visits; the home-base
-- list (6 home bases with dates, in timeline_radar_enriched (8).sqlite) is the actual home bases.
-- Enrichment tables hold the provider data verbatim plus readable fields; the links live in the *_d
-- tables. Loaded by ops/load_geo_enrichment.py, linked by fn::geo_link(source).

USE NS analysis DB geo;

-- ---------------------------------------------------------------- enrichment tables
DEFINE TABLE IF NOT EXISTS geo_place SCHEMAFULL COMMENT 'Google Place Details cache entry, keyed by place_id';
DEFINE FIELD IF NOT EXISTS name        ON geo_place TYPE option<string>;
DEFINE FIELD IF NOT EXISTS address     ON geo_place TYPE option<string>;
DEFINE FIELD IF NOT EXISTS types       ON geo_place TYPE option<array<string>>;
DEFINE FIELD IF NOT EXISTS primary_type ON geo_place TYPE option<string> VALUE types[0] ?? NONE;
DEFINE FIELD IF NOT EXISTS location    ON geo_place TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS url         ON geo_place TYPE option<string>;
DEFINE FIELD IF NOT EXISTS empty       ON geo_place TYPE bool COMMENT 'Cache entry present but carries no fields';
DEFINE FIELD IF NOT EXISTS raw         ON geo_place TYPE option<object> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS source_file ON geo_place TYPE string;
DEFINE FIELD IF NOT EXISTS source_sha256 ON geo_place TYPE string;

DEFINE TABLE IF NOT EXISTS geo_radar SCHEMAFULL
    COMMENT 'Radar reverse-geocode answer for one request coordinate, keyed [lat, lng] as requested';
DEFINE FIELD IF NOT EXISTS request         ON geo_radar TYPE geometry<point>;
DEFINE FIELD IF NOT EXISTS result          ON geo_radar TYPE option<geometry<point>> COMMENT 'Coordinate of the address or place Radar returned';
DEFINE FIELD IF NOT EXISTS result_distance_m ON geo_radar TYPE option<float> COMMENT 'Request -> result, metres';
DEFINE FIELD IF NOT EXISTS formatted_address ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS address_label   ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS place_label     ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS layer           ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS street          ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS city            ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS county          ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS state_code      ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS postal_code     ON geo_radar TYPE option<string>;
DEFINE FIELD IF NOT EXISTS raw             ON geo_radar TYPE option<object | array> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS source_file     ON geo_radar TYPE string;
DEFINE FIELD IF NOT EXISTS source_sha256   ON geo_radar TYPE string;
DEFINE TABLE IF NOT EXISTS geo_radar_cell SCHEMAFULL
    COMMENT 'Radar requests keyed [lat*1000, lng*1000 (rounded ints), lat, lng]: one call was made per ~110 m cell';
DEFINE FIELD IF NOT EXISTS of ON geo_radar_cell TYPE record<geo_radar>;

DEFINE TABLE IF NOT EXISTS geo_home_base SCHEMAFULL COMMENT 'Home bases with date ranges (owner: the actual home bases)';
DEFINE FIELD IF NOT EXISTS start_date  ON geo_home_base TYPE date;
DEFINE FIELD IF NOT EXISTS end_date    ON geo_home_base TYPE option<date> COMMENT 'NONE = still current';
DEFINE FIELD IF NOT EXISTS address     ON geo_home_base TYPE string;
DEFINE FIELD IF NOT EXISTS city        ON geo_home_base TYPE option<string>;
DEFINE FIELD IF NOT EXISTS state       ON geo_home_base TYPE option<string>;
DEFINE FIELD IF NOT EXISTS location    ON geo_home_base TYPE geometry<point>;
DEFINE FIELD IF NOT EXISTS confidence  ON geo_home_base TYPE option<float>;
DEFINE FIELD IF NOT EXISTS notes       ON geo_home_base TYPE option<string>;
DEFINE FIELD IF NOT EXISTS source_file ON geo_home_base TYPE string;
-- The sample database's home_base coordinates are rounded or wrong (HOME visits sat a median 3.5-28 km
-- from them). The address is right, and Radar and Google both hold that exact address, so the home's
-- point comes from there; `location` keeps the source file's value untouched.
DEFINE FIELD IF NOT EXISTS address_location   ON geo_home_base TYPE option<geometry<point>>
    COMMENT 'Point for the address: Radar result whose formatted address starts with the street, else Google place';
DEFINE FIELD IF NOT EXISTS address_source     ON geo_home_base TYPE option<string> COMMENT 'radar | google';
DEFINE FIELD IF NOT EXISTS google_location    ON geo_home_base TYPE option<geometry<point>>
    COMMENT 'Google place with that exact street address, for cross-checking';
DEFINE FIELD IF NOT EXISTS radar_google_m     ON geo_home_base TYPE option<float> COMMENT 'Radar point -> Google point';
DEFINE FIELD IF NOT EXISTS source_offset_m    ON geo_home_base TYPE option<float> COMMENT 'Source file point -> address point';

DEFINE TABLE IF NOT EXISTS geo_enrichment_source SCHEMAFULL COMMENT 'Each enrichment file loaded: path, sha256, rows';
DEFINE FIELD IF NOT EXISTS kind      ON geo_enrichment_source TYPE string;
DEFINE FIELD IF NOT EXISTS path      ON geo_enrichment_source TYPE string;
DEFINE FIELD IF NOT EXISTS sha256    ON geo_enrichment_source TYPE string;
DEFINE FIELD IF NOT EXISTS rows      ON geo_enrichment_source TYPE int;
DEFINE FIELD IF NOT EXISTS loaded_at ON geo_enrichment_source TYPE datetime VALUE time::now();

DEFINE FUNCTION OVERWRITE fn::geo_cell4($p: geometry<point>) {
    RETURN string::concat(math::fixed($p.coordinates[1], 4), ',', math::fixed($p.coordinates[0], 4));
} COMMENT 'A point -> its ~11 m cell key "lat,lng" at 4 decimals';

-- ---------------------------------------------------------------- link fields on the derived tables
DEFINE FIELD IF NOT EXISTS cell4             ON geo_visit_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS place             ON geo_visit_d TYPE option<record<geo_place>>;
DEFINE FIELD IF NOT EXISTS radar             ON geo_visit_d TYPE option<record<geo_radar>>;
DEFINE FIELD IF NOT EXISTS radar_match       ON geo_visit_d TYPE option<string> COMMENT 'exact | cell';
DEFINE FIELD IF NOT EXISTS radar_request_m   ON geo_visit_d TYPE option<float>
    COMMENT 'Metres from this visit to the coordinate that was sent to Radar (0 = exact match; more = a nearby request in the same ~110 m cell)';
DEFINE FIELD IF NOT EXISTS radar_answer_m    ON geo_visit_d TYPE option<float>
    COMMENT 'Metres from this visit to the address point Radar returned for that request';
DEFINE FIELD OVERWRITE radar_within_40m ON geo_visit_d TYPE option<bool>
    VALUE IF radar_answer_m != NONE THEN radar_answer_m <= 40 ELSE NONE END COMMENT 'Radar answer point within 40 m of the visit';
-- radar_distance_m (one ambiguous distance) was split into radar_request_m and radar_answer_m on 2026-11-10.
-- The two SELECT * views read every field, so they are dropped here and redefined below.
REMOVE TABLE IF EXISTS geo_view_overnight_visit;
REMOVE TABLE IF EXISTS geo_view_late_night_visit;
REMOVE FIELD IF EXISTS radar_distance_m ON geo_visit_d;
DEFINE FIELD IF NOT EXISTS home              ON geo_visit_d TYPE option<record<geo_home_base>> COMMENT 'Home base in effect that day';
DEFINE FIELD IF NOT EXISTS home_distance_m   ON geo_visit_d TYPE option<float>;
DEFINE FIELD IF NOT EXISTS home_distance_mi  ON geo_visit_d TYPE option<float>
    VALUE IF home_distance_m != NONE THEN math::fixed(home_distance_m / 1609.344, 1) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS at_home           ON geo_visit_d TYPE option<bool> COMMENT 'Within geo_parameter:cluster_radius_m of that home';
DEFINE INDEX IF NOT EXISTS geo_visit_d_place ON geo_visit_d FIELDS place;
DEFINE INDEX IF NOT EXISTS geo_visit_d_cell4 ON geo_visit_d FIELDS cell4;

DEFINE FIELD IF NOT EXISTS cell4             ON geo_point_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS radar             ON geo_point_d TYPE option<record<geo_radar>>;
DEFINE FIELD IF NOT EXISTS radar_match       ON geo_point_d TYPE option<string> COMMENT 'exact | cell';
DEFINE FIELD IF NOT EXISTS radar_request_m   ON geo_point_d TYPE option<float>
    COMMENT 'Metres from this point to the coordinate that was sent to Radar (0 = exact match; more = a nearby request in the same ~110 m cell)';
DEFINE FIELD IF NOT EXISTS radar_answer_m    ON geo_point_d TYPE option<float>
    COMMENT 'Metres from this point to the address point Radar returned for that request';
DEFINE FIELD OVERWRITE radar_within_40m ON geo_point_d TYPE option<bool>
    VALUE IF radar_answer_m != NONE THEN radar_answer_m <= 40 ELSE NONE END COMMENT 'Radar answer point within 40 m of the point';
REMOVE FIELD IF EXISTS radar_distance_m ON geo_point_d;
DEFINE INDEX IF NOT EXISTS geo_point_d_cell4 ON geo_point_d FIELDS cell4;

-- ---------------------------------------------------------------- link functions
-- Radar for a point: the exact request if one was made at that coordinate and Radar returned a point,
-- else the request in the same ~110 m cell closest to it whose answer has a point. Distance is to the
-- coordinate Radar returned. `exact` is the record for the exact coordinate whatever it holds: since the
-- 2026-11-10 merge many exact coordinates carry an address only (no point), and that address is kept
-- beside the nearest answer with a point instead of replacing it.
DEFINE FUNCTION OVERWRITE fn::geo_radar_for($p: geometry<point>) {
    LET $lat = $p.coordinates[1];
    LET $lng = $p.coordinates[0];
    LET $exact = type::record('geo_radar', [$lat, $lng]);
    LET $has_exact = $exact.request != NONE;
    IF $has_exact AND $exact.result != NONE {
        RETURN { radar: $exact, match: 'exact', exact: $exact, request_m: 0.0,
                 distance_m: math::fixed(geo::distance($p, $exact.result), 1) };
    };
    LET $ci = math::round($lat * 1000);
    LET $cj = math::round($lng * 1000);
    LET $near = (SELECT of, geo::distance($p, of.request) AS d FROM geo_radar_cell:[$ci, $cj]..=[$ci, $cj, ..]
                 WHERE of.result != NONE ORDER BY d LIMIT 1)[0];
    RETURN IF $near != NONE THEN { radar: $near.of, match: 'cell', exact: IF $has_exact THEN $exact ELSE NONE END,
                                   request_m: math::fixed($near.d, 1), distance_m: math::fixed(geo::distance($p, $near.of.result), 1) }
           ELSE IF $has_exact THEN { radar: $exact, match: 'exact_address_only', exact: $exact, request_m: 0.0, distance_m: NONE }
           ELSE { radar: NONE, match: NONE, exact: NONE, request_m: NONE, distance_m: NONE } END;
} COMMENT 'Radar answer for a point: exact coordinate with a point, else nearest answer with a point in its ~110 m cell, else the exact address-only answer; plus the exact record';

DEFINE FIELD IF NOT EXISTS radar_exact ON geo_visit_d TYPE option<record<geo_radar>> COMMENT 'Radar record for the exact coordinate (may be address-only)';
DEFINE FIELD IF NOT EXISTS radar_exact ON geo_point_d TYPE option<record<geo_radar>> COMMENT 'Radar record for the exact coordinate (may be address-only)';
DEFINE FIELD OVERWRITE radar_match ON geo_visit_d TYPE option<string> COMMENT 'exact | cell | exact_address_only';
DEFINE FIELD OVERWRITE radar_match ON geo_point_d TYPE option<string> COMMENT 'exact | cell | exact_address_only';

DEFINE FUNCTION OVERWRITE fn::geo_link_visits($src: record<geo_source>) {
    LET $radius = (SELECT VALUE value FROM ONLY geo_parameter:cluster_radius_m);
    LET $homes = SELECT id, start_date, end_date, address_location ?? location AS location FROM geo_home_base;
    FOR $v IN (SELECT id, location, place_id FROM geo_visit WHERE source = $src) {
        LET $d = type::record('geo_visit_d', record::id($v.id));
        LET $r = fn::geo_radar_for($v.location);
        LET $day = $d.date_local;
        LET $home = array::find($homes, |$h| $h.start_date <= $day AND ($h.end_date = NONE OR $h.end_date >= $day));
        LET $hd = IF $home != NONE THEN math::fixed(geo::distance($v.location, $home.location), 1) ELSE NONE END;
        UPDATE $d SET cell4 = fn::geo_cell4($v.location),
            place = IF $v.place_id != NONE AND type::record('geo_place', $v.place_id).source_file != NONE
                    THEN type::record('geo_place', $v.place_id) ELSE NONE END,
            radar = $r.radar, radar_match = $r.match, radar_request_m = $r.request_m, radar_answer_m = $r.distance_m,
            radar_exact = $r.exact,
            home = $home.id ?? NONE, home_distance_m = $hd,
            at_home = IF $hd != NONE THEN $hd <= $radius ELSE NONE END;
    };
    RETURN {
        visits: (SELECT count() AS n FROM geo_visit_d WHERE source = $src GROUP ALL)[0].n,
        with_place: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND place != NONE GROUP ALL)[0].n ?? 0,
        with_radar: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND radar != NONE GROUP ALL)[0].n ?? 0,
        with_home: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND home != NONE GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Link every visit of a source to its Google place, Radar answer and the home base in effect that day';

DEFINE FUNCTION OVERWRITE fn::geo_link_points($src: record<geo_source>) {
    FOR $p IN (SELECT id, location FROM geo_point WHERE source = $src) {
        LET $r = fn::geo_radar_for($p.location);
        UPDATE type::record('geo_point_d', record::id($p.id)) SET cell4 = fn::geo_cell4($p.location),
            radar = $r.radar, radar_match = $r.match, radar_request_m = $r.request_m, radar_answer_m = $r.distance_m,
            radar_exact = $r.exact;
    };
    RETURN {
        points: (SELECT count() AS n FROM geo_point_d WHERE source = $src GROUP ALL)[0].n,
        exact: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar_match = 'exact' GROUP ALL)[0].n ?? 0,
        cell: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar_match = 'cell' GROUP ALL)[0].n ?? 0,
        exact_address: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar_exact != NONE GROUP ALL)[0].n ?? 0,
        within_40m: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar_within_40m = true GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Link every point of a source to its Radar answer and ~11 m cell';

DEFINE FUNCTION OVERWRITE fn::geo_link($src: record<geo_source>) {
    RETURN { visits: fn::geo_link_visits($src), points: fn::geo_link_points($src) };
} COMMENT 'Run every enrichment link for one source; safe to re-run';

-- ---------------------------------------------------------------- views (kept current on every write)
DEFINE TABLE IF NOT EXISTS geo_view_location_cell AS
    SELECT source, cell4, count() AS points, math::min(time_local) AS first_seen, math::max(time_local) AS last_seen
    FROM geo_point_d GROUP BY source, cell4
    COMMENT 'Unique ~11 m locations from GPS points: points recorded there, first and last seen (Eastern)';
DEFINE TABLE IF NOT EXISTS geo_view_place_visits AS
    SELECT source, place, count() AS visits, math::sum(duration_s) AS total_s, count(overnight = true) AS overnights,
           math::min(start_local) AS first_seen, math::max(end_local) AS last_seen
    FROM geo_visit_d WHERE level0 = true GROUP BY source, place
    COMMENT 'Visits per Google place (level-0): count, total time, overnights, first and last seen';
DEFINE TABLE IF NOT EXISTS geo_view_overnight_visit AS
    SELECT * FROM geo_visit_d WHERE level0 = true AND overnight = true
    COMMENT 'Level-0 visits that touch the overnight window or cross local midnight';
DEFINE TABLE IF NOT EXISTS geo_view_overnight_activity AS
    SELECT * FROM geo_activity_d WHERE overnight = true
    COMMENT 'Activities that touch the overnight window or cross local midnight';
DEFINE TABLE IF NOT EXISTS geo_view_late_night_visit AS
    SELECT * FROM geo_visit_d WHERE level0 = true AND (hour_local >= 23 OR hour_local < 5)
    COMMENT 'Level-0 visits starting 23:00-04:59 Eastern';
DEFINE TABLE IF NOT EXISTS geo_view_late_night_activity AS
    SELECT * FROM geo_activity_d WHERE hour_local >= 23 OR hour_local < 5
    COMMENT 'Activities starting 23:00-04:59 Eastern';

-- ---------------------------------------------------------------- read functions
DEFINE FUNCTION OVERWRITE fn::geo_unique_places($src: record<geo_source>) {
    -- 4.0 GROUP BY returns non-grouped fields as arrays, so place fields are read in the outer SELECT.
    RETURN SELECT place, place.name AS name, place.address AS address, place.primary_type AS type, visits, days,
                  fn::geo_hm(total_s) AS total_time, fn::geo_hm(math::round(total_s / visits)) AS avg_time,
                  overnights, at_home_visits, first_seen, last_seen, earliest_arrival, latest_arrival
           FROM (SELECT place, count() AS visits, array::len(array::distinct(array::group(date_local))) AS days,
                        math::sum(duration_s) AS total_s,
                        count(overnight = true) AS overnights, count(at_home = true) AS at_home_visits,
                        math::min(start_local) AS first_seen, math::max(end_local) AS last_seen,
                        math::min(time::format(start_local, '%H:%M')) AS earliest_arrival,
                        math::max(time::format(start_local, '%H:%M')) AS latest_arrival
                 FROM geo_visit_d WHERE source = $src AND level0 = true GROUP BY place)
           ORDER BY visits DESC;
} COMMENT 'Every unique Google place visited (level-0 visits): visits, days, total and average time, overnights, arrival times';

DEFINE FUNCTION OVERWRITE fn::geo_unique_cells($src: record<geo_source>, $min_points: int) {
    RETURN SELECT cell4, points, first_seen, last_seen FROM geo_view_location_cell
           WHERE source = $src AND points >= $min_points ORDER BY points DESC;
} COMMENT 'Unique ~11 m GPS locations with at least $min_points points (the sample database used more than 5)';

DEFINE FUNCTION OVERWRITE fn::geo_overnights($src: record<geo_source>, $away_only: bool) {
    RETURN SELECT start_local, end_local, duration_hm, of.semantic_type AS type, place.name AS place_name,
                  radar.formatted_address AS radar_address, home.address AS home_address, home_distance_mi, at_home, of
           FROM geo_visit_d WHERE source = $src AND level0 = true AND overnight = true
             AND ($away_only = false OR at_home != true)
           ORDER BY start_local;
} COMMENT 'Overnight visits in order, with place, Radar address and distance from the home base in effect; $away_only = not at home';

DEFINE FUNCTION OVERWRITE fn::geo_late_night($src: record<geo_source>) {
    RETURN array::sort::asc(array::concat(
        (SELECT VALUE { start_local: start_local, end_local: end_local, kind: 'visit', duration: duration_hm,
                        type: of.semantic_type, place: place.name, radar: radar.formatted_address,
                        home_mi: home_distance_mi, at_home: at_home, record: of }
         FROM geo_visit_d WHERE source = $src AND level0 = true AND (hour_local >= 23 OR hour_local < 5)),
        (SELECT VALUE { start_local: start_local, end_local: end_local, kind: 'activity', duration: duration_hm,
                        type: of.activity_type, miles: distance_mi, record: of }
         FROM geo_activity_d WHERE source = $src AND (hour_local >= 23 OR hour_local < 5))
    ));
} COMMENT 'Late-night visits and activities (starting 23:00-04:59 Eastern) in time order';
