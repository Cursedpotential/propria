-- Vestigia geo: review flags, views and read functions (all enrichment; raw tables untouched).
-- Byline: Claude Code · Opus 5.5 · 2026-11-09
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0001 and 0002.
--
-- Owner rules, 2026-11-09: each array of points is one path; a path should line up with an activity,
-- and when it does not, it is flagged for review (it may be case relevant: a phone turned off, data
-- deleted); nothing is disregarded; the rules live in the database so they are durable. Dual-device
-- logic is not settled: its draft test queries are db/surreal/queries/dual_device_tests.surql, not flags.
--
-- Run everything for a source: fn::geo_build(geo_source:⟨sha⟩). Re-running rewrites the same ids and
-- keeps geo_review.reviewed / note.

USE NS analysis DB geo;

-- ---------------------------------------------------------------- review table
DEFINE TABLE IF NOT EXISTS geo_review SCHEMAFULL
    COMMENT 'One row per finding to review; id [sha, rule, key] so a rebuild rewrites the same row and keeps reviewed/note';
DEFINE FIELD IF NOT EXISTS source      ON geo_review TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS rule        ON geo_review TYPE string;
DEFINE FIELD IF NOT EXISTS start_utc   ON geo_review TYPE datetime;
DEFINE FIELD IF NOT EXISTS end_utc     ON geo_review TYPE datetime;
DEFINE FIELD IF NOT EXISTS start_local ON geo_review TYPE timestamp VALUE fn::geo_local(start_utc);
DEFINE FIELD IF NOT EXISTS end_local   ON geo_review TYPE timestamp VALUE fn::geo_local(end_utc);
DEFINE FIELD IF NOT EXISTS date_local  ON geo_review TYPE string VALUE time::format(fn::geo_local(start_utc), '%Y-%m-%d') COMMENT 'Eastern calendar day YYYY-MM-DD';
DEFINE FIELD IF NOT EXISTS duration_s  ON geo_review TYPE int VALUE time::unix(end_utc) - time::unix(start_utc);
DEFINE FIELD IF NOT EXISTS duration_hm ON geo_review TYPE string VALUE fn::geo_hm(time::unix(end_utc) - time::unix(start_utc));
DEFINE FIELD IF NOT EXISTS path        ON geo_review TYPE option<record<geo_path>>;
DEFINE FIELD IF NOT EXISTS activity    ON geo_review TYPE option<record<geo_activity>>;
DEFINE FIELD IF NOT EXISTS before      ON geo_review TYPE option<record<geo_visit|geo_activity|geo_path>>
    COMMENT 'RECORDING_GAP: the last segment before the gap';
DEFINE FIELD IF NOT EXISTS after       ON geo_review TYPE option<record<geo_visit|geo_activity|geo_path>>
    COMMENT 'RECORDING_GAP: the first segment after the gap';
DEFINE FIELD IF NOT EXISTS detail      ON geo_review TYPE option<object> FLEXIBLE;
DEFINE FIELD IF NOT EXISTS reviewed    ON geo_review TYPE bool DEFAULT false;
DEFINE FIELD IF NOT EXISTS note        ON geo_review TYPE option<string>;
DEFINE INDEX IF NOT EXISTS geo_review_rule   ON geo_review FIELDS rule;
DEFINE INDEX IF NOT EXISTS geo_review_start  ON geo_review FIELDS start_utc;
DEFINE INDEX IF NOT EXISTS geo_review_source ON geo_review FIELDS source;

-- ---------------------------------------------------------------- rule: path alignment with activities
-- aligned: one activity starts within path_align_tolerance_min of the first point and ends within it of the last.
-- partial: overlaps exactly one activity (+-1 min) but is not aligned. multi_activity: overlaps two or more.
-- no_activity: overlaps none. single_point: the array has one point.
DEFINE FUNCTION OVERWRITE fn::geo_review_paths($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $tol = type::duration(string::concat((SELECT VALUE value FROM ONLY geo_parameter:path_align_tolerance_min), 'm'));
    LET $back = fn::geo_max_span($src, 'geo_activity') + 1m;
    FOR $p IN (SELECT id, of, first_point_utc AS f, last_point_utc AS l, of.point_count AS n, of.segment_index AS seg
               FROM geo_path_d WHERE source = $src) {
        LET $klo = $p.f - $back;
        LET $khi = $p.l + 1m;
        LET $k = (SELECT count() AS n FROM geo_activity_t:[$sha, $klo]..=[$sha, $khi, 999999]
                  WHERE movement = true AND end_utc >= $p.f - 1m GROUP ALL)[0].n ?? 0;
        LET $hlo = $p.f - $tol;
        LET $hhi = $p.f + $tol;
        LET $hit = (SELECT VALUE of FROM geo_activity_t:[$sha, $hlo]..=[$sha, $hhi, 999999]
                    WHERE movement = true AND end_utc >= $p.l - $tol AND end_utc <= $p.l + $tol LIMIT 1)[0];
        LET $class = IF $p.n = 1 THEN 'single_point'
                     ELSE IF $hit != NONE THEN 'aligned'
                     ELSE IF $k = 1 THEN 'partial'
                     ELSE IF $k > 1 THEN 'multi_activity'
                     ELSE 'no_activity' END;
        UPDATE $p.id SET alignment = $class, overlapping_activities = $k;
        LET $rule = string::concat('PATH_', string::uppercase($class));
        IF $class != 'aligned' {
            UPSERT type::record('geo_review', [$sha, $rule, $p.seg]) MERGE {
                source: $src, rule: $rule, start_utc: $p.f, end_utc: $p.l, path: $p.of,
                detail: { point_count: $p.n, overlapping_activities: $k }
            };
        };
    };
    RETURN (SELECT alignment, count() AS paths FROM geo_path_d WHERE source = $src GROUP BY alignment);
} COMMENT 'Classify every path of a source against its activities; flag every non-aligned path in geo_review';

-- ---------------------------------------------------------------- rule: activity with no GPS point
DEFINE FUNCTION OVERWRITE fn::geo_review_activities($src: record<geo_source>) {
    LET $sha = record::id($src);
    FOR $a IN (SELECT of, route_points, of.start_utc AS s, of.end_utc AS e, of.segment_index AS seg,
                      of.activity_type AS t, distance_mi FROM geo_activity_d
               WHERE source = $src AND of.raw_type = 'activity' AND route_points = 0) {
        UPSERT type::record('geo_review', [$sha, 'ACTIVITY_NO_POINTS', $a.seg]) MERGE {
            source: $src, rule: 'ACTIVITY_NO_POINTS', start_utc: $a.s, end_utc: $a.e, activity: $a.of,
            detail: { activity_type: $a.t, distance_mi: $a.distance_mi }
        };
    };
    RETURN (SELECT count() AS n FROM geo_review WHERE source = $src AND rule = 'ACTIVITY_NO_POINTS' GROUP ALL)[0].n ?? 0;
} COMMENT 'Flag every activity of a source that has no GPS point within its window (+-1 min)';

-- ---------------------------------------------------------------- rule: recording gap (nothing recorded)
-- Walk every level-0 visit, activity and path in start order, keeping the latest end so far; a start more
-- than geo_parameter:dwell_threshold_min after that latest end is a stretch with nothing recorded.
-- Matches the DuckDB check (167 gaps on Katrina Kinzel's export, 2026-11-09). Unreviewed, un-noted gap
-- rows are rebuilt each run; reviewed or noted ones are kept.
DEFINE FUNCTION OVERWRITE fn::geo_review_gaps($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $min = type::duration(string::concat((SELECT VALUE value FROM ONLY geo_parameter:dwell_threshold_min), 'm'));
    LET $ev = SELECT of, gs, en FROM geo_event_t:[$sha]..[$sha, ..] ORDER BY gs;
    LET $r = array::fold(array::slice($ev, 1), { max_end: $ev[0].en, last: $ev[0].of, gaps: [] }, |$acc, $x| {
        max_end: IF $x.en > $acc.max_end THEN $x.en ELSE $acc.max_end END,
        last: IF $x.en > $acc.max_end THEN $x.of ELSE $acc.last END,
        gaps: IF $x.gs > $acc.max_end + $min
              THEN array::append($acc.gaps, { s: $acc.max_end, e: $x.gs, before: $acc.last, after: $x.of })
              ELSE $acc.gaps END
    });
    DELETE geo_review WHERE source = $src AND rule = 'RECORDING_GAP' AND reviewed = false AND note = NONE;
    FOR $g IN $r.gaps {
        UPSERT type::record('geo_review', [$sha, 'RECORDING_GAP', time::unix($g.s)]) MERGE {
            source: $src, rule: 'RECORDING_GAP', start_utc: $g.s, end_utc: $g.e, before: $g.before, after: $g.after
        };
    };
    RETURN (SELECT count() AS n FROM geo_review WHERE source = $src AND rule = 'RECORDING_GAP' GROUP ALL)[0].n ?? 0;
} COMMENT 'Flag every stretch longer than dwell_threshold_min with no visit, activity or path recorded (phone off, data removed)';

-- ---------------------------------------------------------------- one call builds everything for a source
DEFINE FUNCTION OVERWRITE fn::geo_build($src: record<geo_source>) {
    RETURN {
        index: fn::geo_build_index($src),
        visits: fn::geo_build_visits($src),
        activities: fn::geo_build_activities($src),
        points: fn::geo_build_points($src),
        paths: fn::geo_build_paths($src),
        within: fn::geo_build_within($src),
        chain: fn::geo_build_chain($src),
        review_paths: fn::geo_review_paths($src),
        review_activities_without_points: fn::geo_review_activities($src),
        review_recording_gaps: fn::geo_review_gaps($src)
    };
} COMMENT 'Build every derived table, relation and review flag for one source; safe to re-run';

-- ---------------------------------------------------------------- views (kept current by SurrealDB on every write)
DEFINE TABLE IF NOT EXISTS geo_view_review_by_rule AS
    SELECT source, rule, count() AS findings, math::sum(duration_s) AS total_s FROM geo_review GROUP BY source, rule
    COMMENT 'Findings per rule and source; fn::geo_hm(total_s) gives hours and minutes';
DEFINE TABLE IF NOT EXISTS geo_view_path_alignment AS
    SELECT source, alignment, count() AS paths FROM geo_path_d GROUP BY source, alignment
    COMMENT 'Paths per alignment class';
DEFINE TABLE IF NOT EXISTS geo_view_visit_day AS
    SELECT source, date_local, count() AS visits, math::sum(duration_s) AS visit_s FROM geo_visit_d
    WHERE level0 = true GROUP BY source, date_local
    COMMENT 'Level-0 visits and time at places per Eastern day';
DEFINE TABLE IF NOT EXISTS geo_view_place AS
    SELECT source, place_id, semantic_type, count() AS visits, math::min(start_utc) AS first_seen, math::max(end_utc) AS last_seen
    FROM geo_visit GROUP BY source, place_id, semantic_type
    COMMENT 'One row per place and semantic type: visit count, first and last seen (raw values only)';

-- ---------------------------------------------------------------- read functions
DEFINE FUNCTION OVERWRITE fn::geo_day($src: record<geo_source>, $date: string) {
    RETURN SELECT seq, meta::tb(in) AS kind,
                  type::record(string::concat(meta::tb(in), '_d'), record::id(in)) AS d,
                  in.semantic_type AS place_type, in.place_id AS place_id, in.activity_type AS activity_type,
                  gap_hm AS gap_to_next, in AS record
           FROM geo_next WHERE source = $src
             AND type::record(string::concat(meta::tb(in), '_d'), record::id(in)).date_local = $date
           ORDER BY seq FETCH d;
} COMMENT 'One Eastern day as the timeline chain (visit -> activity -> path -> ...): local times, hours and minutes, miles';

DEFINE FUNCTION OVERWRITE fn::geo_review_open($src: record<geo_source>, $rule: option<string>) {
    RETURN SELECT id, rule, fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et, duration_hm, path, activity, before, after, detail, note
           FROM geo_review WHERE source = $src AND reviewed = false AND ($rule = NONE OR rule = $rule)
           ORDER BY start_utc;
} COMMENT 'Open review findings for a source, optionally one rule, in time order';
