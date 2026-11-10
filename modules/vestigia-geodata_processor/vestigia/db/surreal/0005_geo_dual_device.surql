-- Vestigia geo: DRAFT dual-device tests as stored functions, so Surreal Studio can call them in one line.
-- Byline: Claude Code · Opus 5.5 · 2026-11-09
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Read-only functions; they write nothing.
-- Owner, 2026-11-09: points recorded during a visit are an anomaly because more than one device wrote to
-- this file; the dual-device logic is not settled. These are candidate signals, NOT review flags.
-- The dd_* thresholds are Claude's proposals, not owner rules; they live in geo_parameter so they can be
-- changed in Studio. INSERT IGNORE keeps a value someone already changed when this file is re-applied.

INSERT IGNORE INTO geo_parameter [
    { id: 'dd_far_m', value: 500, description: 'DRAFT dual-device: a point this far from its visit place counts as far (T1, T5)', plausible_range: '300-1000' },
    { id: 'dd_near_m', value: 100, description: 'DRAFT dual-device: a point this close to its visit place counts as near (T5)', plausible_range: '50-150' },
    { id: 'dd_edge_min', value: 2, description: 'DRAFT dual-device: minutes from a visit start/end within which a point is labelled at_edge (T1)', plausible_range: '1-5' },
    { id: 'dd_flip_leg_m', value: 1000, description: 'DRAFT dual-device: minimum length of each leg of an A-B-A flip (T2)', plausible_range: '500-2000' },
    { id: 'dd_flip_return_m', value: 200, description: 'DRAFT dual-device: the third point is back within this distance of the first (T2)', plausible_range: '100-300' },
    { id: 'dd_flip_window_s', value: 600, description: 'DRAFT dual-device: an A-B-A flip completes within this many seconds (T2)', plausible_range: '300-1200' },
    { id: 'dd_jump_m', value: 1500, description: 'DRAFT dual-device: consecutive points in the same minute this far apart (T3)', plausible_range: '1000-3000' }
];

DEFINE FUNCTION OVERWRITE fn::geo_param($name: string) {
    RETURN (SELECT VALUE value FROM ONLY type::record('geo_parameter', $name));
} COMMENT 'Value of one geo_parameter row by name';

-- T1
DEFINE FUNCTION OVERWRITE fn::geo_dd_off_visit($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $far = fn::geo_param('dd_far_m');
    LET $edge = type::duration(string::concat(fn::geo_param('dd_edge_min'), 'm'));
    LET $vs = SELECT id, start_utc, end_utc, location, semantic_type FROM geo_visit
              WHERE source = $src AND (hierarchy_level ?? 0) = 0;
    RETURN array::flatten(array::map($vs, |$v| (
        SELECT of AS point, fn::geo_et(of.time_utc) AS time_et, $v.id AS visit, $v.semantic_type AS visit_type,
               type::record('geo_point_d', record::id(of)).address AS point_address,
               type::record('geo_point_d', record::id(of)).place_name AS point_place_name,
               type::record('geo_point_d', record::id(of)).map_link AS point_map_link,
               type::record('geo_visit_d', record::id($v.id)).address AS visit_address,
               type::record('geo_visit_d', record::id($v.id)).place_name AS visit_place_name,
               type::record('geo_visit_d', record::id($v.id)).google_place_name AS visit_google_place_name,
               math::round(geo::distance(of.location, $v.location)) AS dist_m,
               (of.time_utc - $v.start_utc < $edge OR $v.end_utc - of.time_utc < $edge) AS at_edge
        FROM geo_point_t:[$sha, $v.start_utc]..=[$sha, $v.end_utc, 999999, 999999]
        WHERE of.time_utc > $v.start_utc AND of.time_utc < $v.end_utc
          AND geo::distance(of.location, $v.location) > $far
          AND type::record('geo_point_d', record::id(of)).duplicate_of = NONE
    )));
} COMMENT 'DRAFT T1: points strictly inside a level-0 visit but farther than dd_far_m from its place; at_edge labelled, not dropped';

-- T5
DEFINE FUNCTION OVERWRITE fn::geo_dd_flip_flop($src: record<geo_source>, $min_each: int) {
    LET $sha = record::id($src);
    LET $far = fn::geo_param('dd_far_m');
    LET $near = fn::geo_param('dd_near_m');
    LET $vs = SELECT id, start_utc, end_utc, location, semantic_type FROM geo_visit
              WHERE source = $src AND (hierarchy_level ?? 0) = 0;
    LET $rows = array::map($vs, |$v| {
        LET $d = SELECT VALUE geo::distance(of.location, $v.location)
                 FROM geo_point_t:[$sha, $v.start_utc]..=[$sha, $v.end_utc, 999999, 999999]
                 WHERE of.time_utc > $v.start_utc AND of.time_utc < $v.end_utc;
        LET $n = array::len(array::filter($d, |$x| $x <= $near));
        LET $f = array::len(array::filter($d, |$x| $x > $far));
        LET $vd = type::record('geo_visit_d', record::id($v.id));
        RETURN { visit: $v.id, type: $v.semantic_type, start_et: fn::geo_et($v.start_utc), points: array::len($d),
                 address: $vd.address, place_name: $vd.place_name, google_place_name: $vd.google_place_name,
                 google_place_url: $vd.google_place_url, map_link: $vd.map_link,
                 near: $n, far: $f, worst: math::min([$n, $f]) };
    });
    RETURN SELECT * FROM array::filter($rows, |$r| $r.near >= $min_each AND $r.far >= $min_each)
           ORDER BY worst DESC, start_et;
} COMMENT 'DRAFT T5: level-0 visits with at least $min_each near and $min_each far points; worst first';

-- T2
DEFINE FUNCTION OVERWRITE fn::geo_dd_aba_flip($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $leg = fn::geo_param('dd_flip_leg_m');
    LET $ret = fn::geo_param('dd_flip_return_m');
    LET $win = fn::geo_param('dd_flip_window_s');
    RETURN SELECT of AS point, fn::geo_et(of.time_utc) AS time_et, address, place_name, map_link, prev.address AS prev_address,
                  step_m AS leg2_m, prev.step_m AS leg1_m, return_m
    FROM (
        SELECT *, type::record('geo_point_d', [$sha, of.segment_index, of.seq - 1]) AS prev,
                  geo::distance(of.location, type::record('geo_point', [$sha, of.segment_index, of.seq - 2]).location) AS return_m,
                  time::unix(of.time_utc) - time::unix(type::record('geo_point', [$sha, of.segment_index, of.seq - 2]).time_utc) AS span_s
        FROM geo_point_d WHERE source = $src AND of.seq >= 3 AND step_m >= $leg
    ) WHERE prev.step_m >= $leg AND return_m <= $ret AND span_s <= $win
    ORDER BY time_et;
} COMMENT 'DRAFT T2: A -> B -> back to A within one array (legs >= dd_flip_leg_m, return <= dd_flip_return_m, within dd_flip_window_s)';

-- T3
DEFINE FUNCTION OVERWRITE fn::geo_dd_same_minute_jump($src: record<geo_source>) {
    LET $jump = fn::geo_param('dd_jump_m');
    RETURN SELECT of AS point, fn::geo_et(of.time_utc) AS time_et, address, place_name, map_link, step_m FROM geo_point_d
           WHERE source = $src AND gap_prev_s = 0 AND step_m >= $jump ORDER BY time_et;
} COMMENT 'DRAFT T3: consecutive points of one array in the same minute, at least dd_jump_m apart';

-- T4
DEFINE FUNCTION OVERWRITE fn::geo_dd_cross_array($src: record<geo_source>) {
    LET $min = fn::geo_param('multi_device_min_m');
    LET $g = SELECT time_utc, array::group(path) AS paths, array::group(location) AS locs, count() AS n
             FROM geo_point WHERE source = $src GROUP BY time_utc;
    LET $multi = array::filter($g, |$r| array::len(array::distinct($r.paths)) > 1);
    RETURN array::filter(array::map($multi, |$r| {
        time_et: fn::geo_et($r.time_utc), paths: array::distinct($r.paths), n: $r.n,
        spread_m: math::round(math::max(array::flatten(array::map($r.locs, |$a| array::map($r.locs, |$b| geo::distance($a, $b))))))
    }), |$r| $r.spread_m > $min);
} COMMENT 'DRAFT T4: different arrays with points at the same minute more than multi_device_min_m apart';

DEFINE FUNCTION OVERWRITE fn::geo_dd_summary($src: record<geo_source>) {
    LET $t1 = fn::geo_dd_off_visit($src);
    RETURN {
        t1_off_visit_points: array::len($t1),
        t1_at_edge: array::len(array::filter($t1, |$x| $x.at_edge)),
        t1_visits: array::len(array::distinct($t1.visit)),
        t5_flip_flop_visits_3_each: array::len(fn::geo_dd_flip_flop($src, 3)),
        t2_aba_flips: array::len(fn::geo_dd_aba_flip($src)),
        t3_same_minute_jumps: array::len(fn::geo_dd_same_minute_jump($src)),
        t4_cross_array: array::len(fn::geo_dd_cross_array($src))
    };
} COMMENT 'DRAFT: counts for every dual-device test on one source';
