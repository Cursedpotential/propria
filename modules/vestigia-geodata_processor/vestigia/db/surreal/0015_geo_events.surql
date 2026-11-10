-- Vestigia geo: geo_event, one flat table with every event of a source in time order (visits at every level, activities,
-- paths and data gaps), each row complete on its own: Eastern times, place, address, Google label, Maps links, home,
-- night labels, the next event and the gap to it, and the point flags (twins, flips, noise) inside it.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002, 0004, 0007, 0012, 0013 (and 0014 for the
-- point flags).
--
-- Owner, 2026-11-10 10:35: "I need a flat but complete table with all events in order."
-- The record id is the readable code (below), so the table sorts in time order by id in Studio; a path starts at its
-- first GPS fix, not Google's block start. Within one minute the order is by kind letter (A, G, P, V). Rows are derived
-- and rebuilt by fn::geo_build_events; nothing in the raw tables changes.
-- In Surreal Studio: SELECT * FROM geo_event WHERE date_local = '2021-06-04' ORDER BY id;
--
-- Readable codes (owner 10:44: "a date-based ID… if the path ID was 04142024_0511, the points within it would be
-- 04142024_0511.1, .2 and so on"). Every event gets code = Eastern start YYYYMMDD_HHMM plus its kind: V (visit; nested
-- V1, V2), A (activity), P (path), G (gap), e.g. 20240414_0511_P; each point gets its path's code plus .<seq>, e.g.
-- 20240414_0511_P.3. Year first (Claude's change to the owner's month-first example) so the codes sort as text. The code is
-- the geo_event record id (owner 10:45: the date-based id is the answer to the sort order); two events of one kind that
-- start the same minute (4 of 21,983 on 2026-11-10) both get _<segment index>.

USE NS analysis DB geo;

REMOVE TABLE IF EXISTS geo_view_events_ordered;
REMOVE TABLE IF EXISTS geo_event;
DEFINE TABLE geo_event SCHEMAFULL
    COMMENT 'Every event of a source in time order, flat (visits, activities, paths, gaps); rebuilt by fn::geo_build_events';
DEFINE FIELD IF NOT EXISTS source           ON geo_event TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS ref              ON geo_event TYPE record<geo_visit|geo_activity|geo_path|geo_gap> COMMENT 'The event itself: follow it';
DEFINE FIELD IF NOT EXISTS kind             ON geo_event TYPE string COMMENT 'visit | activity | path | gap';
DEFINE FIELD IF NOT EXISTS level            ON geo_event TYPE option<int> COMMENT 'Visit hierarchy level (0 = top)';
DEFINE FIELD IF NOT EXISTS start_utc        ON geo_event TYPE datetime;
DEFINE FIELD IF NOT EXISTS end_utc          ON geo_event TYPE option<datetime>;
DEFINE FIELD IF NOT EXISTS start_et         ON geo_event TYPE string COMMENT 'Eastern YYYY-MM-DD HH:MM:SS';
DEFINE FIELD IF NOT EXISTS end_et           ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS date_local       ON geo_event TYPE string COMMENT 'Eastern day YYYY-MM-DD';
DEFINE FIELD IF NOT EXISTS weekday          ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS start_hour       ON geo_event TYPE option<int>;
DEFINE FIELD IF NOT EXISTS duration_s       ON geo_event TYPE option<int>;
DEFINE FIELD IF NOT EXISTS duration_hm      ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS type             ON geo_event TYPE option<string> COMMENT 'Visit semantic type or activity type';
DEFINE FIELD IF NOT EXISTS probability      ON geo_event TYPE option<float>;
DEFINE FIELD IF NOT EXISTS place_name       ON geo_event TYPE option<string> COMMENT 'Visit: Radar label or short address; activity, gap: where it ends';
DEFINE FIELD IF NOT EXISTS address          ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS map_link         ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS google_place     ON geo_event TYPE option<string> COMMENT 'Google place named by the export (separate label)';
DEFINE FIELD IF NOT EXISTS google_address   ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS google_place_url ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS lat              ON geo_event TYPE option<float>;
DEFINE FIELD IF NOT EXISTS lng              ON geo_event TYPE option<float>;
DEFINE FIELD IF NOT EXISTS from_place       ON geo_event TYPE option<string> COMMENT 'Activity, gap: where it starts';
DEFINE FIELD IF NOT EXISTS from_address     ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS from_map_link    ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS distance_mi      ON geo_event TYPE option<float>;
DEFINE FIELD IF NOT EXISTS points           ON geo_event TYPE option<int> COMMENT 'GPS points recorded during the event';
DEFINE FIELD IF NOT EXISTS at_home          ON geo_event TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS home_address     ON geo_event TYPE option<string> COMMENT 'Home base in effect that day';
DEFINE FIELD IF NOT EXISTS home_distance_mi ON geo_event TYPE option<float>;
DEFINE FIELD IF NOT EXISTS home_unknown     ON geo_event TYPE option<bool> COMMENT 'Visit on a day with no dated home base on file';
DEFINE FIELD IF NOT EXISTS night_event      ON geo_event TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS overnight        ON geo_event TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS late_night       ON geo_event TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS late_start       ON geo_event TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS next_event       ON geo_event TYPE option<record<geo_visit|geo_activity|geo_path>> COMMENT 'Top-level events and gaps: the next event';
DEFINE FIELD IF NOT EXISTS gap_to_next_s    ON geo_event TYPE option<int>;
DEFINE FIELD IF NOT EXISTS gap_to_next_hm   ON geo_event TYPE option<string>;
DEFINE FIELD IF NOT EXISTS gap_moved        ON geo_event TYPE option<bool> COMMENT 'Gap: the next event starts somewhere else';
DEFINE FIELD IF NOT EXISTS gap_after_night  ON geo_event TYPE option<bool> COMMENT 'Gap: after a night event or starting 22:00-07:00';
DEFINE FIELD IF NOT EXISTS twin_points      ON geo_event TYPE option<int> COMMENT 'Points inside it that are near-copies (both phones on her)';
DEFINE FIELD IF NOT EXISTS flip_points      ON geo_event TYPE option<int> COMMENT 'Points inside it that jump away and back (likely the other phone)';
DEFINE FIELD IF NOT EXISTS noise_points     ON geo_event TYPE option<int> COMMENT 'Points inside it flagged as noise (hidden on the map)';
DEFINE FIELD IF NOT EXISTS code             ON geo_event TYPE option<string> COMMENT 'Readable id: Eastern start YYYYMMDD_HHMM + kind (V, V1…, A, P, G)';
DEFINE FIELD IF NOT EXISTS code             ON geo_point_d TYPE option<string> COMMENT 'Readable id: its path code + .<seq>, e.g. 20240414_0511_P.3';
DEFINE INDEX IF NOT EXISTS geo_event_code ON geo_event FIELDS code;
DEFINE INDEX IF NOT EXISTS geo_point_d_code ON geo_point_d FIELDS code;
DEFINE INDEX IF NOT EXISTS geo_event_day  ON geo_event FIELDS source, date_local;

DEFINE FUNCTION OVERWRITE fn::geo_code($t: datetime, $kind: string) {
    RETURN string::concat(time::format(fn::geo_local($t), '%Y%m%d_%H%M'), '_', $kind);
} COMMENT 'Readable event code: Eastern YYYYMMDD_HHMM_<kind> (V, V1…, A, P, G)';
DEFINE INDEX IF NOT EXISTS geo_event_kind ON geo_event FIELDS source, kind;
DEFINE INDEX IF NOT EXISTS geo_event_start ON geo_event FIELDS source, start_utc;
DEFINE FIELD IF NOT EXISTS seg ON geo_event TYPE option<int> COMMENT 'Segment index of the event in the export (gap: of the link)';

DEFINE FUNCTION OVERWRITE fn::geo_build_events($src: record<geo_source>, $from: datetime, $to: datetime) {
    DELETE geo_event WHERE source = $src AND start_utc >= $from AND start_utc < $to;
    LET $v = SELECT
            of.segment_index AS seg,
            source, of AS ref, 'visit' AS kind, of.hierarchy_level ?? 0 AS level,
            fn::geo_code(of.start_utc, IF (of.hierarchy_level ?? 0) = 0 THEN 'V' ELSE string::concat('V', <string> of.hierarchy_level) END) AS code,
            of.start_utc AS start_utc, of.end_utc AS end_utc, fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et,
            date_local, weekday, hour_local AS start_hour, duration_s, duration_hm,
            of.semantic_type AS type, of.visit_probability AS probability,
            place_name, address, map_link, google_place_name AS google_place, google_address, google_place_url,
            of.location.coordinates[1] AS lat, of.location.coordinates[0] AS lng,
            at_home, home.address AS home_address, home_distance_mi, home_unknown,
            night_event, overnight, late_night, late_start,
            next_event, gap_to_next_s, gap_to_next_hm
        FROM geo_visit_d WHERE source = $src AND of.start_utc >= $from AND of.start_utc < $to;
    LET $a = SELECT
            of.segment_index AS seg,
            source, of AS ref, 'activity' AS kind, fn::geo_code(of.start_utc, 'A') AS code,
            of.start_utc AS start_utc, of.end_utc AS end_utc, fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et,
            date_local, weekday, hour_local AS start_hour, duration_s, duration_hm,
            of.activity_type AS type, of.activity_probability AS probability,
            end_place_name AS place_name, end_address AS address, end_map_link AS map_link,
            of.end_location.coordinates[1] AS lat, of.end_location.coordinates[0] AS lng,
            start_place_name AS from_place, start_address AS from_address, start_map_link AS from_map_link,
            distance_mi, route_points AS points,
            night_event, overnight, late_night, late_start,
            (of->geo_next)[0].out AS next_event, (of->geo_next)[0].gap_s AS gap_to_next_s, (of->geo_next)[0].gap_hm AS gap_to_next_hm
        FROM geo_activity_d WHERE source = $src AND of.start_utc >= $from AND of.start_utc < $to;
    LET $p = SELECT
            of.segment_index AS seg,
            source, of AS ref, 'path' AS kind, fn::geo_code(first_point_utc ?? of.start_utc, 'P') AS code,
            first_point_utc ?? of.start_utc AS start_utc, last_point_utc ?? of.end_utc AS end_utc,
            fn::geo_et(first_point_utc ?? of.start_utc) AS start_et, fn::geo_et(last_point_utc ?? of.end_utc) AS end_et,
            date_local, weekday, hour_local AS start_hour, duration_s, duration_hm,
            distance_mi, of.point_count AS points,
            night_event, overnight, late_night, late_start,
            (of->geo_next)[0].out AS next_event, (of->geo_next)[0].gap_s AS gap_to_next_s, (of->geo_next)[0].gap_hm AS gap_to_next_hm
        FROM geo_path_d WHERE source = $src AND (first_point_utc ?? of.start_utc) >= $from AND (first_point_utc ?? of.start_utc) < $to;
    LET $gaps = SELECT *, (IF before_kind = 'path' THEN type::record('geo_path_d', record::id(before)).last_point_utc ELSE before.end_utc END) AS gs
                FROM geo_gap WHERE source = $src;
    LET $g = SELECT
            record::id(id)[2] AS seg,
            source, id AS ref, 'gap' AS kind, fn::geo_code(gs, 'G') AS code,
            gs AS start_utc, gs + type::duration(string::concat(<string> gap_s, 's')) AS end_utc,
            gap_start_et AS start_et, gap_end_et AS end_et, date_local, time::format(fn::geo_local(gs), '%A') AS weekday,
            gap_start_hour AS start_hour, gap_s AS duration_s, gap_hm AS duration_hm,
            after_place AS place_name, after_address AS address, after_map_link AS map_link,
            to_point.coordinates[1] AS lat, to_point.coordinates[0] AS lng,
            before_place AS from_place, before_address AS from_address, before_map_link AS from_map_link,
            distance_mi, points_in_gap AS points,
            after AS next_event, gap_s AS gap_to_next_s, gap_hm AS gap_to_next_hm,
            moved AS gap_moved, after_night AS gap_after_night
        FROM $gaps WHERE gs >= $from AND gs < $to;
    LET $all = array::concat($v, $a, $p, $g);
    LET $dup = (SELECT VALUE code FROM (SELECT code, count() AS n FROM $all GROUP BY code) WHERE n > 1);
    INSERT INTO geo_event (array::map($all, |$e| object::extend($e, {
        id: type::record('geo_event', IF $e.code IN $dup THEN string::concat($e.code, '_', <string> $e.seg) ELSE $e.code END)
    }))) RETURN NONE;
    RETURN { events: (SELECT kind, count() AS n FROM geo_event WHERE source = $src AND start_utc >= $from AND start_utc < $to GROUP BY kind),
             shared_minute_codes: $dup };
} COMMENT 'Rebuild geo_event for one source in [from, to) (run year by year); the record id is the readable code (two events of one kind starting the same minute get _<segment>), so the table sorts in time order';

DEFINE FUNCTION OVERWRITE fn::geo_point_codes($src: record<geo_source>, $from: datetime, $to: datetime) {
    UPDATE geo_point_d SET code = string::concat(
            fn::geo_code(type::record('geo_path_d', record::id(path)).first_point_utc ?? path.start_utc, 'P'), '.', <string> of.seq)
        WHERE source = $src AND of.time_utc >= $from AND of.time_utc < $to RETURN NONE;
    RETURN (SELECT count() AS n FROM geo_point_d WHERE source = $src AND code != NONE AND of.time_utc >= $from AND of.time_utc < $to GROUP ALL)[0].n ?? 0;
} COMMENT 'Write the readable point codes (path code + .seq) for one source in [from, to) (run year by year)';

DEFINE FUNCTION OVERWRITE fn::geo_event_point_flags($src: record<geo_source>, $from: datetime, $to: datetime) {
    LET $sha = record::id($src);
    FOR $e IN (SELECT id, start_utc, end_utc FROM geo_event WHERE source = $src AND start_utc >= $from AND start_utc < $to AND kind != 'gap') {
        LET $f = (SELECT count(type::record('geo_point_d', record::id(of)).twin_of != NONE) AS twin,
                         count(type::record('geo_point_d', record::id(of)).flip = true) AS flip,
                         count(type::record('geo_point_d', record::id(of)).noise = true) AS noise
                  FROM geo_point_t:[$sha, $e.start_utc]..=[$sha, $e.end_utc ?? $e.start_utc, 999999, 999999] GROUP ALL)[0];
        UPDATE $e.id SET twin_points = $f.twin ?? 0, flip_points = $f.flip ?? 0, noise_points = $f.noise ?? 0 RETURN NONE;
    };
    RETURN (SELECT math::sum(twin_points) AS twins, math::sum(flip_points) AS flips, math::sum(noise_points) AS noise
            FROM geo_event WHERE source = $src AND start_utc >= $from AND start_utc < $to GROUP ALL)[0];
} COMMENT 'Count twin, flip and noise points inside each event of one source in [from, to) (after fn::geo_detect_noise; run month by month)';

DEFINE FUNCTION OVERWRITE fn::geo_events($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int) {
    RETURN SELECT * OMIT source FROM geo_event WHERE source = $src AND start_utc >= $from AND start_utc < $to ORDER BY id LIMIT $limit;
} COMMENT 'Every event of one source in [from, to), flat, in time order';
