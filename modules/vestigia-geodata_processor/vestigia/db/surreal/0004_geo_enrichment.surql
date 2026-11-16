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
DEFINE FIELD IF NOT EXISTS start_date  ON geo_home_base TYPE string COMMENT 'YYYY-MM-DD';
DEFINE FIELD IF NOT EXISTS end_date    ON geo_home_base TYPE option<string> COMMENT 'YYYY-MM-DD; NONE = still current';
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
DEFINE FIELD IF NOT EXISTS at_home           ON geo_visit_d TYPE option<bool> COMMENT 'Same place as that home (fn::geo_same_place, the jitter radius)';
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
-- Which cached call a record uses is decided once, in the radar match table (0020): the call under the record's own
-- 4-decimal request key, or none. The earlier fn::geo_radar_for took the nearest answer in a ~110 m cell and kept an
-- address from one row beside a point from another; it is removed (owner 2026-11-10 19:14 "it was too loose", 19:56
-- "why would they use the address from a different result").
REMOVE FUNCTION IF EXISTS fn::geo_radar_for;

DEFINE FIELD IF NOT EXISTS radar_exact ON geo_visit_d TYPE option<record<geo_radar>> COMMENT 'Radar record for the exact coordinate (may be address-only)';
DEFINE FIELD IF NOT EXISTS radar_exact ON geo_point_d TYPE option<record<geo_radar>> COMMENT 'Radar record for the exact coordinate (may be address-only)';
DEFINE FIELD OVERWRITE radar_match ON geo_visit_d TYPE option<string> COMMENT 'r4 = matched to the cached call under its own 4-decimal request key; NONE = no call yet';
DEFINE FIELD OVERWRITE radar_match ON geo_point_d TYPE option<string> COMMENT 'r4 = matched to the cached call under its own 4-decimal request key; NONE = no call yet';

DEFINE FUNCTION OVERWRITE fn::geo_link_visits($src: record<geo_source>) {
    UPDATE geo_visit_d SET cell4 = fn::geo_cell4(of.location),
        place = IF of.place_id != NONE AND type::record('geo_place', of.place_id).source_file != NONE
                THEN type::record('geo_place', of.place_id) ELSE NONE END,
        radar = fn::geo_match_of(of, 'visit').out,
        radar_match = IF fn::geo_match_of(of, 'visit').out != NONE THEN 'r4' ELSE NONE END,
        radar_request_m = fn::geo_match_of(of, 'visit').request_m,
        radar_answer_m = fn::geo_match_of(of, 'visit').answer_m,
        radar_exact = NONE
        WHERE source = $src RETURN NONE;
    RETURN {
        visits: (SELECT count() AS n FROM geo_visit_d WHERE source = $src GROUP ALL)[0].n,
        with_place: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND place != NONE GROUP ALL)[0].n ?? 0,
        with_radar: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND radar != NONE GROUP ALL)[0].n ?? 0,
        without_radar: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND radar = NONE GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Link every visit of a source to its Google place and to the cached call the radar match table holds for it (none when no call exists under its 4-decimal key). Home fields are set by fn::geo_apply_home';

DEFINE FUNCTION OVERWRITE fn::geo_link_points($src: record<geo_source>) {
    UPDATE geo_point_d SET cell4 = fn::geo_cell4(of.location),
        radar = fn::geo_match_of(of, 'point').out,
        radar_match = IF fn::geo_match_of(of, 'point').out != NONE THEN 'r4' ELSE NONE END,
        radar_request_m = fn::geo_match_of(of, 'point').request_m,
        radar_answer_m = fn::geo_match_of(of, 'point').answer_m,
        radar_exact = NONE
        WHERE source = $src RETURN NONE;
    RETURN {
        points: (SELECT count() AS n FROM geo_point_d WHERE source = $src GROUP ALL)[0].n,
        with_radar: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar != NONE GROUP ALL)[0].n ?? 0,
        without_radar: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar = NONE GROUP ALL)[0].n ?? 0,
        within_40m: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND radar_within_40m = true GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Link every point of a source to the cached call the radar match table holds for it, and its ~11 m cell';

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
-- ---------------------------------------------------------------- read functions
-- fn::geo_unique_places, fn::geo_unique_cells, fn::geo_overnights and fn::geo_late_night live in 0007_geo_labels.surql
-- (with addresses, place names, Google labels, Maps links and Eastern times). They were removed from this file on
-- 2026-11-10 because re-applying it overwrote the newer versions.

-- The six night-label filter views are gone (owner 2026-11-10: a view is a stored copy rewritten on every change; a
-- filter belongs in an index and a function). Ask fn::geo_visits_where($src, { label: 'overnight' }) or filter the
-- cached column: SELECT * FROM geo_visit_d WHERE source = $src AND overnight = true.
REMOVE TABLE IF EXISTS geo_view_overnight_visit;
REMOVE TABLE IF EXISTS geo_view_overnight_activity;
REMOVE TABLE IF EXISTS geo_view_late_night_visit;
REMOVE TABLE IF EXISTS geo_view_late_night_activity;
REMOVE TABLE IF EXISTS geo_view_night_event_visit;
REMOVE TABLE IF EXISTS geo_view_late_start_visit;
DEFINE INDEX IF NOT EXISTS geo_visit_d_overnight      ON geo_visit_d FIELDS source, overnight;
DEFINE INDEX IF NOT EXISTS geo_visit_d_overnight_home ON geo_visit_d FIELDS source, overnight_home;
DEFINE INDEX IF NOT EXISTS geo_visit_d_late_night     ON geo_visit_d FIELDS source, late_night;
DEFINE INDEX IF NOT EXISTS geo_visit_d_night_event    ON geo_visit_d FIELDS source, night_event;
DEFINE INDEX IF NOT EXISTS geo_visit_d_late_start     ON geo_visit_d FIELDS source, late_start;
