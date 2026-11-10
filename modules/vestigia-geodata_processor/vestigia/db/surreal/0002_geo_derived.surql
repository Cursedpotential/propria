-- Vestigia geo DERIVED tables and the stored functions that build them.
-- Byline: Claude Code · Fable 5.1 · 2026-11-05; rewritten for the raw/derived split on SurrealDB 4.0 by
-- Claude Code · Opus 5.5 · 2026-11-09
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo.
--
-- Owner rules this file follows (2026-11-05 / 2026-11-09):
--   * keep enrichments separate from raw data tables: every derived value is in a *_d table whose
--     record id is the raw record's id key (geo_visit:[sha, seg] -> geo_visit_d:[sha, seg]), with
--     `of` linking back; the raw tables of 0001 are never written by this file;
--   * the build lives in the database so it is durable (fn::geo_build), not in a desktop script;
--   * hours and minutes for the outward view, seconds kept; miles to a tenth; Eastern time;
--   * no speed until a snap-to-road API validates the points;
--   * each array of points is one path; its real times are its first and last point, not Google's
--     ~2-hour window.
-- SurrealDB has no time-zone database (a datetime is UTC); fn::geo_local applies the US Eastern
-- daylight-saving rule in force since 2007 and returns a 4.0 `timestamp` (local clock time). Every
-- value it produced was compared with DuckDB's America/Detroit conversion when this was built.
-- DEFINEs are IF NOT EXISTS (functions OVERWRITE, so a corrected function replaces the old one).

USE NS analysis DB geo;

-- ---------------------------------------------------------------- helpers
DEFINE FUNCTION OVERWRITE fn::geo_hm($s: int) {
    LET $a = math::abs($s);
    LET $h = math::floor($a / 3600);
    LET $m = math::floor(($a % 3600) / 60);
    LET $sign = IF $s < 0 THEN '-' ELSE '' END;
    RETURN IF $h > 0 THEN string::concat($sign, $h, 'h ', $m, 'm') ELSE string::concat($sign, $m, 'm') END;
} COMMENT 'Seconds -> "3h 20m" / "45m" / "-2m"';

DEFINE FUNCTION OVERWRITE fn::geo_local($t: datetime) {
    LET $y = time::year($t);
    LET $mar1 = <datetime> string::concat($y, '-03-01T07:00:00Z');
    LET $nov1 = <datetime> string::concat($y, '-11-01T06:00:00Z');
    LET $dst_start = $mar1 + type::duration(string::concat((7 - time::wday($mar1)) % 7 + 7, 'd'));
    LET $dst_end = $nov1 + type::duration(string::concat((7 - time::wday($nov1)) % 7, 'd'));
    RETURN <timestamp> (IF $t >= $dst_start AND $t < $dst_end THEN $t - 4h ELSE $t - 5h END);
} COMMENT 'UTC datetime -> US Eastern local timestamp (DST: 2nd Sunday of March 2:00 to 1st Sunday of November 2:00, rule since 2007)';

-- The night labels (night_event, late_start, overnight, late_night) are computed by fn::geo_night_flags in
-- 0012_geo_night_rules.surql (owner 2026-11-10); the old fn::geo_overnight became fn::geo_night_event there.

-- ---------------------------------------------------------------- parameters
DEFINE TABLE IF NOT EXISTS geo_parameter SCHEMAFULL COMMENT 'Named analysis parameters, judge-readable';
DEFINE FIELD IF NOT EXISTS value           ON geo_parameter TYPE any;
DEFINE FIELD IF NOT EXISTS description     ON geo_parameter TYPE string;
DEFINE FIELD IF NOT EXISTS plausible_range ON geo_parameter TYPE option<string>;
UPSERT geo_parameter:overnight_window SET value = { start: '22:00', end: '07:00' },
    description = 'Eastern local window an event must touch, or cross midnight, to count as overnight',
    plausible_range = '21:00-23:00 start, 06:00-08:00 end';
UPSERT geo_parameter:multi_device_min_m SET value = 100,
    description = 'Min metres between same-time points to call them physically impossible for one device',
    plausible_range = '50-200 (urban vs rural)';
UPSERT geo_parameter:impossible_speed_mph SET value = 120,
    description = 'Speed above which travel is impossible (not computed until snap-to-road validation)',
    plausible_range = '100-200';
UPSERT geo_parameter:dwell_threshold_min SET value = 15,
    description = 'Min minutes with nothing recorded, or stationary inside a path, worth flagging',
    plausible_range = '10-30';
UPSERT geo_parameter:cluster_radius_m SET value = 200,
    description = 'Radius for home-base / frequent-place candidate clustering', plausible_range = '100-500';
UPSERT geo_parameter:path_anchor_tolerance_min SET value = 5,
    description = 'Max minutes to attach a path to a neighbouring activity when their windows do not overlap',
    plausible_range = '3-10';
UPSERT geo_parameter:path_align_tolerance_min SET value = 10,
    description = 'A path is aligned when one activity starts and ends within this many minutes of its first and last point',
    plausible_range = '2-15';

-- ---------------------------------------------------------------- derived tables
DEFINE TABLE IF NOT EXISTS geo_visit_d SCHEMAFULL COMMENT 'Derived values for geo_visit (same id key)';
DEFINE FIELD IF NOT EXISTS of          ON geo_visit_d TYPE record<geo_visit>;
DEFINE FIELD IF NOT EXISTS source      ON geo_visit_d TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS duration_s  ON geo_visit_d TYPE int;
DEFINE FIELD IF NOT EXISTS duration_hm ON geo_visit_d TYPE string VALUE fn::geo_hm(duration_s);
DEFINE FIELD IF NOT EXISTS start_local ON geo_visit_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS end_local   ON geo_visit_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS date_local  ON geo_visit_d TYPE string COMMENT 'Eastern calendar day YYYY-MM-DD (text: a date type showed as the evening before in Studio)';
DEFINE FIELD IF NOT EXISTS weekday     ON geo_visit_d TYPE string;
DEFINE FIELD IF NOT EXISTS hour_local  ON geo_visit_d TYPE int;
DEFINE FIELD IF NOT EXISTS overnight   ON geo_visit_d TYPE bool;
DEFINE FIELD IF NOT EXISTS level0      ON geo_visit_d TYPE bool COMMENT 'Top-level stay (hierarchy_level 0 or absent)';
DEFINE INDEX IF NOT EXISTS geo_visit_d_date   ON geo_visit_d FIELDS date_local;
DEFINE INDEX IF NOT EXISTS geo_visit_d_source ON geo_visit_d FIELDS source;

DEFINE TABLE IF NOT EXISTS geo_activity_d SCHEMAFULL COMMENT 'Derived values for geo_activity (same id key)';
DEFINE FIELD IF NOT EXISTS of           ON geo_activity_d TYPE record<geo_activity>;
DEFINE FIELD IF NOT EXISTS source       ON geo_activity_d TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS duration_s   ON geo_activity_d TYPE int;
DEFINE FIELD IF NOT EXISTS duration_hm  ON geo_activity_d TYPE string VALUE fn::geo_hm(duration_s);
DEFINE FIELD IF NOT EXISTS distance_m   ON geo_activity_d TYPE option<float> COMMENT 'Google distanceMeters';
DEFINE FIELD IF NOT EXISTS distance_mi  ON geo_activity_d TYPE option<float>
    VALUE IF distance_m != NONE THEN math::fixed(distance_m / 1609.344, 1) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS start_local  ON geo_activity_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS end_local    ON geo_activity_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS date_local   ON geo_activity_d TYPE string COMMENT 'Eastern calendar day YYYY-MM-DD';
DEFINE FIELD IF NOT EXISTS weekday      ON geo_activity_d TYPE string;
DEFINE FIELD IF NOT EXISTS hour_local   ON geo_activity_d TYPE int;
DEFINE FIELD IF NOT EXISTS overnight    ON geo_activity_d TYPE bool;
DEFINE FIELD IF NOT EXISTS route_points ON geo_activity_d TYPE int COMMENT 'Points recorded inside its window (+-1 min)';
DEFINE INDEX IF NOT EXISTS geo_activity_d_date   ON geo_activity_d FIELDS date_local;
DEFINE INDEX IF NOT EXISTS geo_activity_d_source ON geo_activity_d FIELDS source;

DEFINE TABLE IF NOT EXISTS geo_path_d SCHEMAFULL COMMENT 'Derived values for geo_path (same id key)';
DEFINE FIELD IF NOT EXISTS of               ON geo_path_d TYPE record<geo_path>;
DEFINE FIELD IF NOT EXISTS source           ON geo_path_d TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS first_point_utc  ON geo_path_d TYPE datetime;
DEFINE FIELD IF NOT EXISTS last_point_utc   ON geo_path_d TYPE datetime;
DEFINE FIELD IF NOT EXISTS path_time_source ON geo_path_d TYPE string COMMENT 'points_first_last | points_single';
DEFINE FIELD IF NOT EXISTS distinct_times   ON geo_path_d TYPE int;
DEFINE FIELD IF NOT EXISTS duration_s       ON geo_path_d TYPE int;
DEFINE FIELD IF NOT EXISTS duration_hm      ON geo_path_d TYPE string VALUE fn::geo_hm(duration_s);
DEFINE FIELD IF NOT EXISTS distance_m       ON geo_path_d TYPE float COMMENT 'Sum of point-to-point haversine steps';
DEFINE FIELD IF NOT EXISTS distance_mi      ON geo_path_d TYPE float VALUE math::fixed(distance_m / 1609.344, 1);
DEFINE FIELD IF NOT EXISTS activity         ON geo_path_d TYPE option<record<geo_activity>>
    COMMENT 'Activity this path rides inside: most overlap, else nearest within path_anchor_tolerance_min';
DEFINE FIELD IF NOT EXISTS anchor           ON geo_path_d TYPE string COMMENT 'overlap | nearest | none';
DEFINE FIELD IF NOT EXISTS alignment        ON geo_path_d TYPE option<string>
    COMMENT 'aligned | partial | multi_activity | no_activity | single_point (fn::geo_review_paths)';
DEFINE FIELD IF NOT EXISTS overlapping_activities ON geo_path_d TYPE option<int>;
DEFINE FIELD IF NOT EXISTS start_local      ON geo_path_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS end_local        ON geo_path_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS date_local       ON geo_path_d TYPE string COMMENT 'Eastern calendar day YYYY-MM-DD';
DEFINE FIELD IF NOT EXISTS weekday          ON geo_path_d TYPE string;
DEFINE FIELD IF NOT EXISTS hour_local       ON geo_path_d TYPE int;
DEFINE FIELD IF NOT EXISTS overnight        ON geo_path_d TYPE bool;
DEFINE INDEX IF NOT EXISTS geo_path_d_activity  ON geo_path_d FIELDS activity;
DEFINE INDEX IF NOT EXISTS geo_path_d_alignment ON geo_path_d FIELDS alignment;
DEFINE INDEX IF NOT EXISTS geo_path_d_date      ON geo_path_d FIELDS date_local;
DEFINE INDEX IF NOT EXISTS geo_path_d_source    ON geo_path_d FIELDS source;
DEFINE INDEX IF NOT EXISTS geo_path_d_src_time  ON geo_path_d FIELDS source, first_point_utc;

DEFINE TABLE IF NOT EXISTS geo_point_d SCHEMAFULL COMMENT 'Derived values for geo_point (same id key)';
DEFINE FIELD IF NOT EXISTS of           ON geo_point_d TYPE record<geo_point>;
DEFINE FIELD IF NOT EXISTS source       ON geo_point_d TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS path         ON geo_point_d TYPE record<geo_path>;
DEFINE FIELD IF NOT EXISTS time_local   ON geo_point_d TYPE timestamp;
DEFINE FIELD IF NOT EXISTS gap_prev_s   ON geo_point_d TYPE option<int> COMMENT 'Seconds since the previous point of the array';
DEFINE FIELD IF NOT EXISTS gap_prev_hm  ON geo_point_d TYPE option<string>
    VALUE IF gap_prev_s != NONE THEN fn::geo_hm(gap_prev_s) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS step_m       ON geo_point_d TYPE option<float> COMMENT 'Haversine metres from the previous point';
DEFINE FIELD IF NOT EXISTS step_mi      ON geo_point_d TYPE option<float>
    VALUE IF step_m != NONE THEN math::fixed(step_m / 1609.344, 1) ELSE NONE END;
DEFINE FIELD IF NOT EXISTS duplicate_of ON geo_point_d TYPE option<record<geo_point>>
    COMMENT 'Same time and coordinates as an earlier array point (arrays overlap at their clock edges)';
DEFINE INDEX IF NOT EXISTS geo_point_d_path   ON geo_point_d FIELDS path;
DEFINE INDEX IF NOT EXISTS geo_point_d_source ON geo_point_d FIELDS source;
DEFINE INDEX IF NOT EXISTS geo_point_d_dup    ON geo_point_d FIELDS duplicate_of;

-- ---------------------------------------------------------------- relations (enrichment, never on raw rows)
DEFINE TABLE IF NOT EXISTS geo_next TYPE RELATION IN geo_visit|geo_activity|geo_path OUT geo_visit|geo_activity|geo_path
    SCHEMAFULL COMMENT 'Timeline order over level-0 visits, activities and paths; gap_s = next start - previous end (signed)';
DEFINE FIELD IF NOT EXISTS source ON geo_next TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS seq    ON geo_next TYPE int;
DEFINE FIELD IF NOT EXISTS gap_s  ON geo_next TYPE int;
DEFINE FIELD IF NOT EXISTS gap_hm ON geo_next TYPE string VALUE fn::geo_hm(gap_s);
DEFINE INDEX IF NOT EXISTS geo_next_source ON geo_next FIELDS source, seq;

DEFINE TABLE IF NOT EXISTS geo_within TYPE RELATION IN geo_visit OUT geo_visit
    SCHEMAFULL COMMENT 'Nested visit -> the level-0 visit whose window contains it';
DEFINE FIELD IF NOT EXISTS source ON geo_within TYPE record<geo_source>;
DEFINE INDEX IF NOT EXISTS geo_within_source ON geo_within FIELDS source;

-- ---------------------------------------------------------------- time-keyed lookup tables (derived, rebuilt per source)
-- "What lies between these two times" is a record-id range read on these ids, the fastest lookup
-- SurrealDB has; an index range on a datetime field cost 0.2-0.36 s per lookup here (measured
-- 2026-11-09), a record range about 0.3 ms.
DEFINE TABLE IF NOT EXISTS geo_point_t SCHEMAFULL COMMENT 'Points keyed [sha, time_utc, segment_index, seq] for time-range reads';
DEFINE FIELD IF NOT EXISTS of ON geo_point_t TYPE record<geo_point>;
DEFINE TABLE IF NOT EXISTS geo_activity_t SCHEMAFULL COMMENT 'Activities keyed [sha, start_utc, segment_index] for time-range reads';
DEFINE FIELD IF NOT EXISTS of      ON geo_activity_t TYPE record<geo_activity>;
DEFINE FIELD IF NOT EXISTS end_utc ON geo_activity_t TYPE datetime;
DEFINE FIELD IF NOT EXISTS movement ON geo_activity_t TYPE bool COMMENT 'raw_type = activity (not a trip memory)';
DEFINE TABLE IF NOT EXISTS geo_visit_t SCHEMAFULL COMMENT 'Visits keyed [sha, start_utc, segment_index] for time-range reads';
DEFINE FIELD IF NOT EXISTS of      ON geo_visit_t TYPE record<geo_visit>;
DEFINE FIELD IF NOT EXISTS end_utc ON geo_visit_t TYPE datetime;
DEFINE FIELD IF NOT EXISTS level0  ON geo_visit_t TYPE bool;
DEFINE TABLE IF NOT EXISTS geo_path_t SCHEMAFULL COMMENT 'Paths keyed [sha, first_point_utc, segment_index] for time-range reads';
DEFINE FIELD IF NOT EXISTS of      ON geo_path_t TYPE record<geo_path>;
DEFINE FIELD IF NOT EXISTS end_utc ON geo_path_t TYPE datetime COMMENT 'last point time';

-- ---------------------------------------------------------------- build functions
DEFINE FUNCTION OVERWRITE fn::geo_build_index($src: record<geo_source>) {
    LET $sha = record::id($src);
    DELETE geo_point_t WHERE record::id(id)[0] = $sha;
    DELETE geo_activity_t WHERE record::id(id)[0] = $sha;
    DELETE geo_visit_t WHERE record::id(id)[0] = $sha;
    INSERT INTO geo_point_t (SELECT [$sha, time_utc, segment_index, seq] AS id, id AS of FROM geo_point WHERE source = $src);
    INSERT INTO geo_activity_t (SELECT [$sha, start_utc, segment_index] AS id, id AS of, end_utc, raw_type = 'activity' AS movement
                                FROM geo_activity WHERE source = $src);
    INSERT INTO geo_visit_t (SELECT [$sha, start_utc, segment_index] AS id, id AS of, end_utc, (hierarchy_level ?? 0) = 0 AS level0
                             FROM geo_visit WHERE source = $src);
    RETURN {
        points: (SELECT count() AS n FROM geo_point_t:[$sha]..[$sha, ..] GROUP ALL)[0].n ?? 0,
        activities: (SELECT count() AS n FROM geo_activity_t:[$sha]..[$sha, ..] GROUP ALL)[0].n ?? 0,
        visits: (SELECT count() AS n FROM geo_visit_t:[$sha]..[$sha, ..] GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Build the time-keyed lookup tables for one source (points, activities, visits)';

-- Longest activity / visit of a source: how far back a range read must start to catch one still in progress.
DEFINE FUNCTION OVERWRITE fn::geo_max_span($src: record<geo_source>, $table: string) {
    RETURN type::duration(string::concat(math::max(
        SELECT VALUE time::unix(end_utc) - time::unix(start_utc) FROM type::table($table) WHERE source = $src) ?? 0, 's'));
} COMMENT 'Longest span of a source in geo_activity or geo_visit, as a duration';

DEFINE FUNCTION OVERWRITE fn::geo_build_visits($src: record<geo_source>) {
    FOR $v IN (SELECT id, start_utc, end_utc, hierarchy_level FROM geo_visit WHERE source = $src) {
        LET $s = fn::geo_local($v.start_utc);
        LET $e = fn::geo_local($v.end_utc);
        UPSERT type::record('geo_visit_d', record::id($v.id)) CONTENT {
            of: $v.id, source: $src, duration_s: time::unix($v.end_utc) - time::unix($v.start_utc),
            start_local: $s, end_local: $e, date_local: time::format($s, '%Y-%m-%d'), weekday: time::format($s, '%A'),
            hour_local: time::hour($s), level0: ($v.hierarchy_level ?? 0) = 0
        };
        UPDATE type::record('geo_visit_d', record::id($v.id)) MERGE fn::geo_night_flags($s, $e) RETURN NONE;
    };
    RETURN (SELECT count() AS n FROM geo_visit_d WHERE source = $src GROUP ALL)[0].n;
} COMMENT 'Build geo_visit_d for one source';

DEFINE FUNCTION OVERWRITE fn::geo_build_activities($src: record<geo_source>) {
    LET $sha = record::id($src);
    FOR $a IN (SELECT id, start_utc, end_utc, distance_meters FROM geo_activity WHERE source = $src) {
        LET $s = fn::geo_local($a.start_utc);
        LET $e = fn::geo_local($a.end_utc);
        LET $f = $a.start_utc - 1m;
        LET $t = $a.end_utc + 1m;
        LET $n = (SELECT count() AS n FROM geo_point_t:[$sha, $f]..=[$sha, $t, 999999, 999999] GROUP ALL)[0].n ?? 0;
        UPSERT type::record('geo_activity_d', record::id($a.id)) CONTENT {
            of: $a.id, source: $src, duration_s: time::unix($a.end_utc) - time::unix($a.start_utc),
            distance_m: $a.distance_meters, start_local: $s, end_local: $e, date_local: time::format($s, '%Y-%m-%d'),
            weekday: time::format($s, '%A'), hour_local: time::hour($s),
            route_points: $n
        };
        UPDATE type::record('geo_activity_d', record::id($a.id)) MERGE fn::geo_night_flags($s, $e) RETURN NONE;
    };
    RETURN (SELECT count() AS n FROM geo_activity_d WHERE source = $src GROUP ALL)[0].n;
} COMMENT 'Build geo_activity_d for one source (route_points by a time-range read on geo_point_t)';

DEFINE FUNCTION OVERWRITE fn::geo_build_points($src: record<geo_source>) {
    LET $sha = record::id($src);
    FOR $p IN (SELECT id, path, segment_index, seq, time_utc, location FROM geo_point WHERE source = $src) {
        LET $prev = IF $p.seq > 1 THEN type::record('geo_point', [$sha, $p.segment_index, $p.seq - 1]) ELSE NONE END;
        UPSERT type::record('geo_point_d', record::id($p.id)) CONTENT {
            of: $p.id, source: $src, path: $p.path, time_local: fn::geo_local($p.time_utc),
            gap_prev_s: IF $prev != NONE THEN time::unix($p.time_utc) - time::unix($prev.time_utc) ELSE NONE END,
            step_m: IF $prev != NONE THEN math::fixed(geo::distance($prev.location, $p.location), 1) ELSE NONE END,
            duplicate_of: NONE
        };
    };
    FOR $g IN (SELECT time_utc, location, array::sort(array::group(id)) AS ids, count() AS n
               FROM geo_point WHERE source = $src GROUP BY time_utc, location) {
        IF $g.n > 1 {
            FOR $d IN array::slice($g.ids, 1) {
                UPDATE type::record('geo_point_d', record::id($d)) SET duplicate_of = $g.ids[0];
            };
        };
    };
    RETURN {
        points: (SELECT count() AS n FROM geo_point_d WHERE source = $src GROUP ALL)[0].n,
        duplicates: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND duplicate_of != NONE GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Build geo_point_d for one source: local time, gap and step from the previous point of the array, duplicate marks';

DEFINE FUNCTION OVERWRITE fn::geo_build_paths($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $tol = type::duration(string::concat((SELECT VALUE value FROM ONLY geo_parameter:path_anchor_tolerance_min), 'm'));
    LET $back = fn::geo_max_span($src, 'geo_activity') + $tol;
    DELETE geo_path_t WHERE record::id(id)[0] = $sha;
    FOR $p IN (SELECT id, segment_index AS seg FROM geo_path WHERE source = $src) {
        LET $times = SELECT VALUE time_utc FROM geo_point:[$sha, $p.seg]..=[$sha, $p.seg, 999999] ORDER BY time_utc;
        LET $first = $times[0];
        LET $last = $times[array::len($times) - 1];
        LET $dist = math::sum(SELECT VALUE step_m ?? 0 FROM geo_point_d:[$sha, $p.seg]..=[$sha, $p.seg, 999999]);
        LET $lo = $first - $back;
        LET $hi = $last + $tol;
        LET $cand = (SELECT of AS id,
                time::unix(IF end_utc < $last THEN end_utc ELSE $last END)
              - time::unix(IF record::id(id)[1] > $first THEN record::id(id)[1] ELSE $first END) AS ov,
                ($first >= record::id(id)[1] AND $first <= end_utc) OR ($last >= record::id(id)[1] AND $last <= end_utc) AS inside
            FROM geo_activity_t:[$sha, $lo]..=[$sha, $hi, 999999]
            WHERE movement = true AND end_utc >= $first - $tol
            ORDER BY inside DESC, ov DESC LIMIT 1)[0];
        LET $anchor = IF $cand = NONE THEN 'none' ELSE IF $cand.ov > 0 OR $cand.inside THEN 'overlap' ELSE 'nearest' END;
        LET $s = fn::geo_local($first);
        LET $e = fn::geo_local($last);
        UPSERT type::record('geo_path_d', record::id($p.id)) MERGE {
            of: $p.id, source: $src, first_point_utc: $first, last_point_utc: $last,
            distinct_times: array::len(array::distinct($times)),
            path_time_source: IF array::len(array::distinct($times)) >= 2 THEN 'points_first_last' ELSE 'points_single' END,
            duration_s: time::unix($last) - time::unix($first), distance_m: $dist,
            activity: $cand.id ?? NONE, anchor: $anchor,
            start_local: $s, end_local: $e, date_local: time::format($s, '%Y-%m-%d'), weekday: time::format($s, '%A'),
            hour_local: time::hour($s)
        };
        UPDATE type::record('geo_path_d', record::id($p.id)) MERGE fn::geo_night_flags($s, $e) RETURN NONE;
        CREATE type::record('geo_path_t', [$sha, $first, $p.seg]) CONTENT { of: $p.id, end_utc: $last };
    };
    RETURN (SELECT anchor, count() AS paths FROM geo_path_d WHERE source = $src GROUP BY anchor);
} COMMENT 'Build geo_path_d (first/last point times, distance, the activity it rides inside) and geo_path_t for one source';

DEFINE TABLE IF NOT EXISTS geo_event_t SCHEMAFULL
    COMMENT 'Chain order keyed [sha, sort time, rank visit 0 / activity 1 / path 2, segment_index]';
DEFINE FIELD IF NOT EXISTS of ON geo_event_t TYPE record<geo_visit|geo_activity|geo_path>;
DEFINE FIELD IF NOT EXISTS en ON geo_event_t TYPE datetime COMMENT 'end (a path: its last point)';
DEFINE FIELD IF NOT EXISTS gs ON geo_event_t TYPE datetime COMMENT 'start used for the gap (a path: its first point)';

DEFINE FUNCTION OVERWRITE fn::geo_build_chain($src: record<geo_source>) {
    LET $sha = record::id($src);
    DELETE geo_next WHERE source = $src;
    DELETE geo_event_t WHERE record::id(id)[0] = $sha;
    INSERT INTO geo_event_t (SELECT [$sha, start_utc, 0, segment_index] AS id, id AS of, end_utc AS en, start_utc AS gs
                             FROM geo_visit WHERE source = $src AND (hierarchy_level ?? 0) = 0);
    INSERT INTO geo_event_t (SELECT [$sha, start_utc, 1, segment_index] AS id, id AS of, end_utc AS en, start_utc AS gs
                             FROM geo_activity WHERE source = $src AND raw_type = 'activity');
    INSERT INTO geo_event_t (SELECT [$sha,
            IF activity != NONE AND activity.start_utc > first_point_utc THEN activity.start_utc ELSE first_point_utc END,
            2, of.segment_index] AS id, of, last_point_utc AS en, first_point_utc AS gs
        FROM geo_path_d WHERE source = $src);
    LET $ev = SELECT of, en, gs FROM geo_event_t:[$sha]..[$sha, ..];
    FOR $i IN 0..(array::len($ev) - 1) {
        LET $a = $ev[$i];
        LET $b = $ev[$i + 1];
        RELATE ($a.of) -> (type::record('geo_next', [$sha, $i])) -> ($b.of) CONTENT {
            source: $src, seq: $i, gap_s: time::unix($b.gs) - time::unix($a.en)
        };
    };
    RETURN (SELECT count() AS n FROM geo_next WHERE source = $src GROUP ALL)[0].n;
} COMMENT 'Rebuild the geo_next chain for one source over level-0 visits, activities and paths';

DEFINE FUNCTION OVERWRITE fn::geo_build_within($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $back = fn::geo_max_span($src, 'geo_visit');
    DELETE geo_within WHERE source = $src;
    FOR $v IN (SELECT id, segment_index, start_utc, end_utc FROM geo_visit WHERE source = $src AND hierarchy_level > 0) {
        LET $lo = $v.start_utc - $back;
        LET $hi = $v.start_utc;
        LET $host_visit = (SELECT VALUE of FROM geo_visit_t:[$sha, $lo]..=[$sha, $hi, 999999]
                           WHERE level0 = true AND end_utc >= $v.end_utc ORDER BY id DESC LIMIT 1)[0];
        IF $host_visit != NONE {
            RELATE ($v.id) -> (type::record('geo_within', [$sha, $v.segment_index])) -> ($host_visit) CONTENT { source: $src };
        };
    };
    RETURN (SELECT count() AS n FROM geo_within WHERE source = $src GROUP ALL)[0].n ?? 0;
} COMMENT 'Rebuild the nested-visit -> host level-0 visit links for one source';
