-- DRAFT dual-device test queries over the geo tables. Read-only. NOT review flags.
-- Byline: Claude Code · Opus 5.5 · 2026-11-09 (rewritten for 4.0: no $parent, record-range reads)
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo.
-- Owner, 2026-11-09: points recorded during a visit are an anomaly because more than one device
-- wrote to this file; the dual-device logic is not settled. These are candidate tests to look at
-- with the owner, each a different signal. Thresholds come from geo_parameter where one exists; the
-- others are written inline and are Claude's proposals, not owner rules.
-- Each block starts with the same two LETs; run one block at a time.

USE NS analysis DB geo;

-- T1. OFF-VISIT POINTS: points recorded strictly inside a level-0 visit, more than 500 m from the
--     visit place. Points within 2 minutes of the visit start or end are labelled at_edge, not dropped.
LET $src = (SELECT VALUE id FROM geo_source)[0]; LET $sha = record::id($src);
LET $vs = SELECT id, start_utc, end_utc, location, semantic_type FROM geo_visit WHERE source = $src AND (hierarchy_level ?? 0) = 0;
RETURN array::flatten(array::map($vs, |$v| (
    SELECT of AS point, of.time_utc AS time_utc, $v.id AS visit, $v.semantic_type AS visit_type,
           math::round(geo::distance(of.location, $v.location)) AS dist_m,
           (of.time_utc - $v.start_utc < 2m OR $v.end_utc - of.time_utc < 2m) AS at_edge
    FROM geo_point_t:[$sha, $v.start_utc]..=[$sha, $v.end_utc, 999999, 999999]
    WHERE of.time_utc > $v.start_utc AND of.time_utc < $v.end_utc
      AND geo::distance(of.location, $v.location) > 500
      AND type::record('geo_point_d', record::id(of)).duplicate_of = NONE
)));

-- T5. VISIT FLIP-FLOP: per level-0 visit, how many of its inside points are near (<= 100 m) and far
--     (> 500 m) from the place; both counts high means the file alternates between two places in one stay.
LET $src = (SELECT VALUE id FROM geo_source)[0]; LET $sha = record::id($src);
LET $vs = SELECT id, start_utc, end_utc, location, semantic_type FROM geo_visit WHERE source = $src AND (hierarchy_level ?? 0) = 0;
LET $rows = array::map($vs, |$v| {
    LET $d = SELECT VALUE geo::distance(of.location, $v.location)
             FROM geo_point_t:[$sha, $v.start_utc]..=[$sha, $v.end_utc, 999999, 999999]
             WHERE of.time_utc > $v.start_utc AND of.time_utc < $v.end_utc;
    RETURN { visit: $v.id, type: $v.semantic_type, start_utc: $v.start_utc, points: array::len($d),
             near: array::len(array::filter($d, |$x| $x <= 100)), far: array::len(array::filter($d, |$x| $x > 500)) };
});
RETURN array::filter($rows, |$r| $r.near > 0 AND $r.far > 0);

-- T2. A-B-A FLIP: within one array, A -> B -> back to A within 10 minutes, each leg >= 1 km,
--     return <= 200 m from A.
LET $src = (SELECT VALUE id FROM geo_source)[0]; LET $sha = record::id($src);
SELECT of AS point, of.time_utc AS time_utc, step_m AS leg2_m, prev.step_m AS leg1_m, return_m
FROM (
    SELECT *, type::record('geo_point_d', [$sha, of.segment_index, of.seq - 1]) AS prev,
              geo::distance(of.location, type::record('geo_point', [$sha, of.segment_index, of.seq - 2]).location) AS return_m,
              time::unix(of.time_utc) - time::unix(type::record('geo_point', [$sha, of.segment_index, of.seq - 2]).time_utc) AS span_s
    FROM geo_point_d WHERE source = $src AND of.seq >= 3 AND step_m >= 1000
) WHERE prev.step_m >= 1000 AND return_m <= 200 AND span_s <= 600
ORDER BY time_utc;

-- T3. SAME-MINUTE JUMP: consecutive points of one array in the same minute, 1.5 km or more apart
--     (over 56 mph; the source records time to the minute only).
LET $src = (SELECT VALUE id FROM geo_source)[0];
SELECT of AS point, of.time_utc AS time_utc, step_m FROM geo_point_d
WHERE source = $src AND gap_prev_s = 0 AND step_m >= 1500 ORDER BY time_utc;

-- T4. SAME TIME, TWO PLACES ACROSS ARRAYS: points of different arrays at the same minute more than
--     geo_parameter:multi_device_min_m apart (the duplicate copy at an array edge is the same place, so it
--     never qualifies).
LET $src = (SELECT VALUE id FROM geo_source)[0];
LET $min = (SELECT VALUE value FROM ONLY geo_parameter:multi_device_min_m);
LET $g = SELECT time_utc, array::group(path) AS paths, array::group(location) AS locs, count() AS n
         FROM geo_point WHERE source = $src GROUP BY time_utc;
LET $multi = array::filter($g, |$r| array::len(array::distinct($r.paths)) > 1);
RETURN array::filter(array::map($multi, |$r| {
    time_utc: $r.time_utc, paths: array::distinct($r.paths), n: $r.n,
    spread_m: math::round(math::max(array::flatten(array::map($r.locs, |$a| array::map($r.locs, |$b| geo::distance($a, $b))))))
}), |$r| $r.spread_m > $min);
