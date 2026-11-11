-- Vestigia geo: the radar match table. Record -> the cached call made for the record's own request key.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10 (rewritten; the first version of this file searched by distance per record
-- and took 21 minutes for visits. This one is an id read per record and runs in seconds.)
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004 (geo_radar), 0024 (fn::geo_key4, geo_radar_key).
--
-- Owner, 2026-11-10:
--   19:41  "only send unique calls, cache the calls, then match and link and record in a radar match table before enriching"
--   19:44  "that match table needs to record the uuid of each hit"
--   20:09  "round the source to that 4th decimal but keep full resolution in the data"
--   22:02  nothing backfilled: a key exists only on a call that sent it
-- The rule: a record matches the call stored under its own key (fn::geo_key4 of its full coordinate), read through
-- geo_radar_key. No neighbour, no nearest, no borrowing. No key row = not asked yet; key row with answered = false =
-- asked, Radar returned nothing. Both show as no match; fn::geo_radar_match_summary tells them apart.

USE NS analysis DB geo;

-- The earlier search-based pieces. fn::geo_radar_missing (0019) is replaced by ops/radar_reverse.py orders().
REMOVE FUNCTION IF EXISTS fn::geo_radar_hit;
REMOVE FUNCTION IF EXISTS fn::geo_radar_missing;
REMOVE FUNCTION IF EXISTS fn::geo_radar_pick;
REMOVE FUNCTION IF EXISTS fn::geo_cell4_point;
REMOVE INDEX IF EXISTS geo_radar_r4 ON geo_radar;
REMOVE FIELD IF EXISTS r4 ON geo_radar;
REMOVE FUNCTION IF EXISTS fn::geo_r4;

DEFINE FUNCTION OVERWRITE fn::geo_radar_address($raw: any) {
    RETURN IF type::is_array($raw) THEN $raw[0] ELSE $raw.addresses[0] END;
} COMMENT 'The first address object of a stored reverse-geocode response (a whole response, or the bare address list older caches kept)';

DEFINE FUNCTION OVERWRITE fn::geo_match_of($rec: record, $role: string) {
    RETURN type::record('geo_radar_match', array::concat([$role], record::id($rec)));
} COMMENT 'The match row id for a record and role (visit | activity_start | activity_end | point); read .out, .call_id, .request_m, .answer_m from it';

-- ---------------------------------------------------------------- the match table
-- Idempotent: re-applying this file never drops rows (the first apply of the rewrite did, 2026-11-10 22:50, and the
-- visit links went empty until the table was rebuilt). Rows are only ever replaced by fn::geo_build_radar_matches.
DEFINE TABLE IF NOT EXISTS geo_radar_match TYPE RELATION IN geo_visit | geo_activity | geo_point OUT geo_radar SCHEMAFULL
    COMMENT 'Record -> the cached call made for the record own request key. Written by fn::geo_build_radar_matches; no row = no answered call under that key';
DEFINE FIELD IF NOT EXISTS source      ON geo_radar_match TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS role        ON geo_radar_match TYPE string COMMENT 'visit | activity_start | activity_end | point';
DEFINE FIELD IF NOT EXISTS call_id     ON geo_radar_match TYPE uuid COMMENT 'UUID of the call that was hit (geo_radar.call_id)';
DEFINE FIELD IF NOT EXISTS key         ON geo_radar_match TYPE string COMMENT 'The request key: the coordinate that was sent, as text';
DEFINE FIELD IF NOT EXISTS record_at   ON geo_radar_match TYPE geometry<point> COMMENT 'The coordinate of the record itself, full resolution';
DEFINE FIELD IF NOT EXISTS request_m   ON geo_radar_match TYPE float COMMENT 'Metres from the record to the coordinate that was sent (under 8 m by construction)';
DEFINE FIELD IF NOT EXISTS answer_m    ON geo_radar_match TYPE float COMMENT 'Metres from the record to the address point Radar returned';
DEFINE FIELD IF NOT EXISTS matched_at  ON geo_radar_match TYPE datetime DEFAULT time::now();
REMOVE FIELD IF EXISTS r4 ON geo_radar_match;
REMOVE FIELD IF EXISTS calls_under_key ON geo_radar_match;
DEFINE INDEX IF NOT EXISTS geo_radar_match_role ON geo_radar_match FIELDS source, role;
DEFINE INDEX IF NOT EXISTS geo_radar_match_call ON geo_radar_match FIELDS call_id;

DEFINE FUNCTION OVERWRITE fn::geo_build_radar_matches($src: record<geo_source>, $kind: string, $opts: option<object>) {
    LET $o = $opts ?? {};
    IF $kind = 'visits' {
        DELETE geo_radar_match WHERE source = $src AND role = 'visit' RETURN NONE;
        INSERT RELATION INTO geo_radar_match (
            SELECT fn::geo_match_of(id, 'visit') AS id, id AS in, c AS out, $src AS source, 'visit' AS role,
                   c.call_id AS call_id, c.key AS key, location AS record_at,
                   math::fixed(geo::distance(location, c.request), 1) AS request_m,
                   math::fixed(geo::distance(location, c.result), 1) AS answer_m
            FROM (SELECT id, location, fn::geo_call_for(location) AS c FROM geo_visit WHERE source = $src AND location != NONE)
            WHERE c != NONE AND c.answered = true) RETURN NONE;
    } ELSE IF $kind = 'activities' {
        DELETE geo_radar_match WHERE source = $src AND role IN ['activity_start', 'activity_end'] RETURN NONE;
        INSERT RELATION INTO geo_radar_match (
            SELECT fn::geo_match_of(id, 'activity_start') AS id, id AS in, c AS out, $src AS source, 'activity_start' AS role,
                   c.call_id AS call_id, c.key AS key, start_location AS record_at,
                   math::fixed(geo::distance(start_location, c.request), 1) AS request_m,
                   math::fixed(geo::distance(start_location, c.result), 1) AS answer_m
            FROM (SELECT id, start_location, fn::geo_call_for(start_location) AS c FROM geo_activity WHERE source = $src AND start_location != NONE)
            WHERE c != NONE AND c.answered = true) RETURN NONE;
        INSERT RELATION INTO geo_radar_match (
            SELECT fn::geo_match_of(id, 'activity_end') AS id, id AS in, c AS out, $src AS source, 'activity_end' AS role,
                   c.call_id AS call_id, c.key AS key, end_location AS record_at,
                   math::fixed(geo::distance(end_location, c.request), 1) AS request_m,
                   math::fixed(geo::distance(end_location, c.result), 1) AS answer_m
            FROM (SELECT id, end_location, fn::geo_call_for(end_location) AS c FROM geo_activity WHERE source = $src AND end_location != NONE)
            WHERE c != NONE AND c.answered = true) RETURN NONE;
    } ELSE IF $kind = 'points' {
        -- Points are built one time window at a time (from, to on time_utc) so one statement never holds all 39,974 rows.
        LET $from = $o.from ?? d'2000-01-01T00:00:00Z';
        LET $to = $o.to ?? d'2100-01-01T00:00:00Z';
        DELETE geo_radar_match WHERE source = $src AND role = 'point' AND in.time_utc >= $from AND in.time_utc < $to RETURN NONE;
        INSERT RELATION INTO geo_radar_match (
            SELECT fn::geo_match_of(id, 'point') AS id, id AS in, c AS out, $src AS source, 'point' AS role,
                   c.call_id AS call_id, c.key AS key, location AS record_at,
                   math::fixed(geo::distance(location, c.request), 1) AS request_m,
                   math::fixed(geo::distance(location, c.result), 1) AS answer_m
            FROM (SELECT id, location, fn::geo_call_for(location) AS c FROM geo_point
                  WHERE source = $src AND time_utc >= $from AND time_utc < $to AND location != NONE)
            WHERE c != NONE AND c.answered = true) RETURN NONE;
    } ELSE {
        THROW 'kind must be visits, activities or points';
    };
    RETURN fn::geo_radar_match_summary($src, { kinds: [$kind] });
} COMMENT 'Rebuild the radar match rows for one kind of record (visits | activities | points; points take { from, to } on time_utc): each record -> the answered call stored under its own request key, by id. Run after calls are stored and before fn::geo_link / fn::geo_label';

DEFINE FUNCTION OVERWRITE fn::geo_radar_match_summary($src: record<geo_source>, $opts: option<object>) {
    LET $o = $opts ?? {};
    LET $k = $o.k ?? [20, 50, 100];
    LET $kinds = $o.kinds ?? ['visits', 'activities'];
    -- On 4.0.1 a parameter inside a GROUP BY aggregate (count(answer_m <= $k0)) and a closure parameter read from a
    -- nested closure both evaluated to nothing, so each threshold is its own SELECT over the fetched rows.
    LET $m = SELECT role, request_m, answer_m FROM geo_radar_match WHERE source = $src;
    LET $t0 = <float> $k[0]; LET $t1 = <float> $k[1]; LET $t2 = <float> $k[2];
    LET $a0 = SELECT role, count() AS n FROM $m WHERE answer_m <= $t0 GROUP BY role;
    LET $a1 = SELECT role, count() AS n FROM $m WHERE answer_m <= $t1 GROUP BY role;
    LET $a2 = SELECT role, count() AS n FROM $m WHERE answer_m <= $t2 GROUP BY role;
    LET $by_role = array::map(array::distinct($m.role), |$role| {
        LET $d = array::filter($m, |$x| $x.role = $role);
        LET $n = <float> array::len($d);
        LET $c0 = <float> (array::filter($a0, |$a| $a.role = $role)[0].n ?? 0);
        LET $c1 = <float> (array::filter($a1, |$a| $a.role = $role)[0].n ?? 0);
        LET $c2 = <float> (array::filter($a2, |$a| $a.role = $role)[0].n ?? 0);
        RETURN { role: $role, matched: array::len($d), add_m: math::fixed(math::mean($d.answer_m), 1), max_request_m: math::max($d.request_m),
                 acc: [math::fixed($c0 / $n, 3), math::fixed($c1 / $n, 3), math::fixed($c2 / $n, 3)] };
    });
    LET $visits = IF 'visits' INSIDE $kinds THEN
        (SELECT count() AS records, count(c = NONE) AS not_asked, count(c != NONE AND c.answered = false) AS no_answer
         FROM (SELECT fn::geo_call_for(location) AS c FROM geo_visit WHERE source = $src AND location != NONE) GROUP ALL)[0] ELSE NONE END;
    LET $starts = IF 'activities' INSIDE $kinds THEN
        (SELECT count() AS records, count(c = NONE) AS not_asked, count(c != NONE AND c.answered = false) AS no_answer
         FROM (SELECT fn::geo_call_for(start_location) AS c FROM geo_activity WHERE source = $src AND start_location != NONE) GROUP ALL)[0] ELSE NONE END;
    LET $ends = IF 'activities' INSIDE $kinds THEN
        (SELECT count() AS records, count(c = NONE) AS not_asked, count(c != NONE AND c.answered = false) AS no_answer
         FROM (SELECT fn::geo_call_for(end_location) AS c FROM geo_activity WHERE source = $src AND end_location != NONE) GROUP ALL)[0] ELSE NONE END;
    LET $points = IF 'points' INSIDE $kinds THEN
        (SELECT count() AS records, count(c = NONE) AS not_asked, count(c != NONE AND c.answered = false) AS no_answer
         FROM (SELECT fn::geo_call_for(location) AS c FROM geo_point WHERE source = $src AND location != NONE) GROUP ALL)[0] ELSE NONE END;
    RETURN {
        thresholds_m: $k,
        matched: $by_role,
        records: { visit: $visits, activity_start: $starts, activity_end: $ends, point: $points }
    };
} COMMENT 'Radar matches for one source. Per role: matched rows, ADD (mean metres from record to the returned point), the furthest record from its sent coordinate, and Acc@k (share of matches within each threshold; default 20, 50, 100 m). Per record kind (default visits and activities; add points with kinds): records, not yet asked, asked but no answer. Read-only';
