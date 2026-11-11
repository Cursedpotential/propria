-- Vestigia geo graph (analysis/geo2): second-device signals, ported from the old analysis/geo drafts (db/surreal/0005,
-- T1-T5) so they run on the graph with a date window like every other detector.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11. Owner 18:13-18:14: a second device may trail her, take a different path,
-- or stay behind when the other one moves; run all of the anomaly detectors over April and May 2024. Read-only: these
-- write nothing. The thresholds are the existing dd_* and multi_device_min_m rules (Claude proposals of 2026-11-09,
-- changeable in the rule table). Candidate signals, not verdicts. Fixes, steps and visits are read by record-id range on
-- time (inside a function the 4.0.1 planner does not use an index on a parameter).
-- Options for every function: from, to (UTC datetimes; default whole record), limit (rows, default 2000).

DEFINE FUNCTION OVERWRITE fn::dd_window($o: option<object>) {
    RETURN { x: fn::export_sha(), from: <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'), to: <datetime> ($o.to ?? d'2100-01-01T00:00:00Z') };
} COMMENT "Shared options for the second-device reads: export sha and the [from, to) window";

-- T1: GPS fixes recorded during a visit but far from the place of the visit.
DEFINE FUNCTION OVERWRITE fn::dd_off_visit($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x;
    LET $far = fn::rule('dd_far_m'); LET $edge = duration::from_mins(fn::rule('dd_edge_min'));
    LET $vs = SELECT id, start, end, point ?? out.point AS p, address, place_name FROM visited:[$x, $w.from]..[$x, $w.to] WHERE level = 0;
    LET $rows = array::flatten(array::map($vs, |$v: any| {
        LET $a = $v.start; LET $b = $v.end;
        RETURN SELECT $v.id AS visit, $v.address AS visit_address, $v.place_name AS visit_place, fn::et($v.start) AS visit_start_et, fn::et($v.end) AS visit_end_et,
                      id AS fix, fn::et(time) AS fix_et, point.coordinates AS fix_lnglat, math::round(geo::distance(point, $v.p)) AS metres_from_visit,
                      (time - $v.start < $edge OR $v.end - time < $edge) AS at_edge
               FROM track_point:[$x, $a]..=[$x, $b, 2147483647, 2147483647]
               WHERE time > $v.start AND time < $v.end AND geo::distance(point, $v.p) > $far;
    }));
    RETURN { far_m: $far, visits: array::len($vs), fixes_off_visit: array::len($rows), at_edge: array::len(array::filter($rows, |$r: any| $r.at_edge)),
             rows: array::slice((SELECT * FROM $rows ORDER BY metres_from_visit DESC), 0, $o.limit ?? 2000) };
} COMMENT "Second device T1: fixes inside a top-level visit but more than dd_far_m from its place; at_edge marks fixes within dd_edge_min of the visit start or end";

-- T5: visits with fixes both at the place and far away: one device stays, another moves.
DEFINE FUNCTION OVERWRITE fn::dd_flip_flop($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x;
    LET $far = fn::rule('dd_far_m'); LET $near = fn::rule('dd_near_m'); LET $min_each = $o.min_each ?? 2;
    LET $vs = SELECT id, start, end, point ?? out.point AS p, address, place_name FROM visited:[$x, $w.from]..[$x, $w.to] WHERE level = 0;
    LET $rows = array::map($vs, |$v: any| {
        LET $a = $v.start; LET $b = $v.end;
        LET $d = SELECT VALUE geo::distance(point, $v.p) FROM track_point:[$x, $a]..=[$x, $b, 2147483647, 2147483647] WHERE time > $v.start AND time < $v.end;
        LET $n = array::len(array::filter($d, |$m: any| $m <= $near)); LET $f = array::len(array::filter($d, |$m: any| $m > $far));
        RETURN { visit: $v.id, address: $v.address, place: $v.place_name, start_et: fn::et($v.start), end_et: fn::et($v.end), fixes: array::len($d), near: $n, far: $f, worst: math::min([$n, $f]) };
    });
    LET $hit = array::filter($rows, |$r: any| $r.near >= $min_each AND $r.far >= $min_each);
    RETURN { near_m: $near, far_m: $far, min_each: $min_each, visits: array::len($vs), flagged: array::len($hit),
             rows: array::slice((SELECT * FROM $hit ORDER BY worst DESC, start_et), 0, $o.limit ?? 2000) };
} COMMENT "Second device T5: top-level visits with at least min_each (default 2) fixes within dd_near_m of the place and min_each farther than dd_far_m";

-- T2: A -> B -> back to A within a short time, inside one path: two devices interleaved in one track.
DEFINE FUNCTION OVERWRITE fn::dd_aba_flip($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x;
    LET $leg = fn::rule('dd_flip_leg_m'); LET $ret = fn::rule('dd_flip_return_m'); LET $win = fn::rule('dd_flip_window_s');
    LET $st = SELECT track, prev, cur, t0, t1, p0, p1, m FROM track_step:[$x, $w.from]..[$x, $w.to] ORDER BY track, t0;
    LET $hit = array::filter(array::windows($st, 2), |$p: any|
        $p[0].track = $p[1].track AND $p[0].cur = $p[1].prev AND $p[0].m >= $leg AND $p[1].m >= $leg
        AND geo::distance($p[0].p0, $p[1].p1) <= $ret AND duration::secs($p[1].t1 - $p[0].t0) <= $win);
    RETURN { leg_m: $leg, return_m: $ret, window_s: $win, steps: array::len($st), flagged: array::len($hit),
             rows: array::slice(array::map($hit, |$p: any| { track: $p[0].track, a_et: fn::et($p[0].t0), b_et: fn::et($p[0].t1), back_et: fn::et($p[1].t1),
                 a: $p[0].p0.coordinates, b: $p[0].p1.coordinates, back: $p[1].p1.coordinates, leg1_m: math::round($p[0].m), leg2_m: math::round($p[1].m),
                 return_m: math::round(geo::distance($p[0].p0, $p[1].p1)) }), 0, $o.limit ?? 2000) };
} COMMENT "Second device T2: inside one path, a fix jumps at least dd_flip_leg_m away and the next comes back within dd_flip_return_m of the first, all within dd_flip_window_s";

-- T3: consecutive fixes with the same timestamp far apart.
DEFINE FUNCTION OVERWRITE fn::dd_jump($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x; LET $jump = fn::rule('dd_jump_m');
    LET $hit = SELECT track, fn::et(t0) AS at_et, p0.coordinates AS from_lnglat, p1.coordinates AS to_lnglat, math::round(m) AS metres
               FROM track_step:[$x, $w.from]..[$x, $w.to] WHERE s = 0 AND m >= $jump ORDER BY at_et;
    RETURN { jump_m: $jump, flagged: array::len($hit), rows: array::slice($hit, 0, $o.limit ?? 2000) };
} COMMENT "Second device T3: consecutive fixes of one path with the same timestamp at least dd_jump_m apart";

-- T4: fixes at the same minute in different paths, far apart: two devices recording at once.
DEFINE FUNCTION OVERWRITE fn::dd_cross_path($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x; LET $min = fn::rule('multi_device_min_m');
    LET $fx = SELECT time, track, point FROM track_point:[$x, $w.from]..[$x, $w.to];
    LET $g = SELECT time, array::group(track) AS tracks, array::group(point) AS pts, count() AS n FROM $fx GROUP BY time;
    LET $multi = array::filter($g, |$r: any| array::len($r.tracks) > 1);
    LET $rows = array::filter(array::map($multi, |$r: any| { at_et: fn::et($r.time), tracks: $r.tracks, fixes: $r.n, points: $r.pts.coordinates,
        spread_m: math::round(math::max(array::flatten(array::map($r.pts, |$a: any| array::map($r.pts, |$b: any| geo::distance($a, $b)))))) }), |$r: any| $r.spread_m > $min);
    RETURN { min_m: $min, same_minute_in_two_paths: array::len($multi), flagged: array::len($rows), rows: array::slice($rows, 0, $o.limit ?? 2000) };
} COMMENT "Second device T4: fixes at the same minute in different paths more than multi_device_min_m apart";

-- Impossible speed between consecutive fixes of one path (rule impossible_speed_mph).
DEFINE FUNCTION OVERWRITE fn::dd_impossible_speed($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x; LET $mph = fn::rule('impossible_speed_mph');
    LET $hit = SELECT track, fn::et(t0) AS from_et, fn::et(t1) AS to_et, math::round(m) AS metres, s AS seconds, math::round(mps * 2.23694) AS mph,
                      p0.coordinates AS from_lnglat, p1.coordinates AS to_lnglat
               FROM track_step:[$x, $w.from]..[$x, $w.to] WHERE s > 0 AND mps * 2.23694 > $mph ORDER BY from_et;
    RETURN { mph: $mph, flagged: array::len($hit), rows: array::slice($hit, 0, $o.limit ?? 2000) };
} COMMENT "Consecutive fixes of one path farther apart than a car could go at impossible_speed_mph";

DEFINE FUNCTION OVERWRITE fn::second_device($o: option<object>) {
    RETURN { off_visit: fn::dd_off_visit($o), flip_flop: fn::dd_flip_flop($o), aba_flip: fn::dd_aba_flip($o), jump: fn::dd_jump($o),
             cross_path: fn::dd_cross_path($o), impossible_speed: fn::dd_impossible_speed($o) };
} COMMENT "All second-device reads (T1-T5 and impossible speed) for one window";
