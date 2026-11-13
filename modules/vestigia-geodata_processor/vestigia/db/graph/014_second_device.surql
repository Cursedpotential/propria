-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): second-device signals, ported from the old analysis/geo drafts (db/surreal/0005,
-- T1-T5) so they run on the graph with a date window like every other detector.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11 (T2 by track_step.next; spots as "lat, lng" text with address and place, owner 21:49);
-- Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope (export / person / format in the options);
-- each export's fixes, steps and visits are read by its own id range and the results joined, export by export.
-- Owner 18:13-18:14: a second device may trail her, take a different path,
-- or stay behind when the other one moves; run all of the anomaly detectors over April and May 2024. Read-only: these
-- write nothing. The thresholds are the existing dd_* and multi_device_min_m rules (Claude proposals of 2026-11-09,
-- changeable in the rule table). Candidate signals, not verdicts. Fixes, steps and visits are read by record-id range on
-- time (inside a function the 4.0.1 planner does not use an index on a parameter).
-- Options for every function: export / person / format (fn::scope; every export when none), from, to (UTC datetimes;
-- default whole record), limit (rows, default 2000).

DEFINE FUNCTION OVERWRITE fn::dd_window($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    RETURN { x: $xs[0], xs: $xs, from: <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'), to: <datetime> ($o.to ?? d'2100-01-01T00:00:00Z') };
} COMMENT "Shared options for the second-device reads: xs = the export sha256s in scope (fn::scope: export / person / format; every export when none), x = the first of them, and the [from, to) window";

-- T1: GPS fixes recorded during a visit but far from the place of the visit.
DEFINE FUNCTION OVERWRITE fn::dd_off_visit($o: option<object>) {
    LET $w = fn::dd_window($o);
    LET $far = fn::rule('dd_far_m'); LET $edge = duration::from_mins(fn::rule('dd_edge_min'));
    LET $vs = array::flatten(array::map($w.xs, |$x: string| (SELECT id, start, end, point ?? out.point AS p, address, place_name FROM fn::location_rows((SELECT VALUE id FROM visited:[$x, $w.from]..[$x, $w.to]), $o) WHERE level = 0)));
    LET $rows = array::flatten(array::map($vs, |$v: any| {
        LET $x = record::id($v.id)[0]; LET $a = $v.start; LET $b = $v.end;
        RETURN SELECT $v.id AS visit, $v.address AS visit_address, $v.place_name AS visit_place, fn::et($v.start) AS visit_start_et, fn::et($v.end) AS visit_end_et,
                      id AS fix, fn::et(time) AS fix_et, fn::location_spot(point, id, 'location', $o) AS fix_spot, math::round(geo::distance(point, $v.p)) AS metres_from_visit,
                      (time - $v.start < $edge OR $v.end - time < $edge) AS at_edge
               FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $a]..=[$x, $b, 2147483647, 2147483647]), $o)
               WHERE time > $v.start AND time < $v.end AND geo::distance(point, $v.p) > $far;
    }));
    RETURN fn::location_result(({ far_m: $far, visits: array::len($vs), fixes_off_visit: array::len($rows), at_edge: array::len(array::filter($rows, |$r: any| $r.at_edge)),
             rows: array::slice((SELECT * FROM $rows ORDER BY metres_from_visit DESC), 0, $o.limit ?? 2000) }), $o);
} COMMENT "Second device T1: fixes inside a top-level visit but more than dd_far_m from its place; at_edge marks fixes within dd_edge_min of the visit start or end";

-- T5: visits with fixes both at the place and far away: one device stays, another moves.
DEFINE FUNCTION OVERWRITE fn::dd_flip_flop($o: option<object>) {
    LET $w = fn::dd_window($o);
    LET $far = fn::rule('dd_far_m'); LET $near = fn::rule('dd_near_m'); LET $min_each = $o.min_each ?? 2;
    LET $vs = array::flatten(array::map($w.xs, |$x: string| (SELECT id, start, end, point ?? out.point AS p, address, place_name FROM fn::location_rows((SELECT VALUE id FROM visited:[$x, $w.from]..[$x, $w.to]), $o) WHERE level = 0)));
    LET $rows = array::map($vs, |$v: any| {
        LET $x = record::id($v.id)[0]; LET $a = $v.start; LET $b = $v.end;
        LET $d = SELECT VALUE geo::distance(point, $v.p) FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $a]..=[$x, $b, 2147483647, 2147483647]), $o) WHERE time > $v.start AND time < $v.end;
        LET $n = array::len(array::filter($d, |$m: any| $m <= $near)); LET $f = array::len(array::filter($d, |$m: any| $m > $far));
        RETURN { visit: $v.id, address: $v.address, place: $v.place_name, start_et: fn::et($v.start), end_et: fn::et($v.end), fixes: array::len($d), near: $n, far: $f, worst: math::min([$n, $f]) };
    });
    LET $hit = array::filter($rows, |$r: any| $r.near >= $min_each AND $r.far >= $min_each);
    RETURN fn::location_result(({ near_m: $near, far_m: $far, min_each: $min_each, visits: array::len($vs), flagged: array::len($hit),
             rows: array::slice((SELECT * FROM $hit ORDER BY worst DESC, start_et), 0, $o.limit ?? 2000) }), $o);
} COMMENT "Second device T5: top-level visits with at least min_each (default 2) fixes within dd_near_m of the place and min_each farther than dd_far_m";

-- T2: A -> B -> back to A within a short time, inside one path: two devices interleaved in one track.
-- Two-stage streaming read, no whole-window array: stage 1 reads the long steps of the window by record-id range (on the
-- later fix's time) with the step that follows each in its path (track_step.next, one record link per candidate); stage 2
-- applies the rest of the rule to that small set. The second step may end after `to`, so a pair whose first step is in
-- the window is never lost at the window edge.
DEFINE FUNCTION OVERWRITE fn::dd_aba_flip($o: option<object>) {
    LET $w = fn::dd_window($o); LET $f0 = $w.from; LET $f1 = $w.to;
    LET $leg = fn::rule('dd_flip_leg_m'); LET $ret = fn::rule('dd_flip_return_m'); LET $win = fn::rule('dd_flip_window_s');
    LET $st = array::flatten(array::map($w.xs, |$x: string| (SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, track, t0, t1, p0, p1, m, next.{m, t1, p1} AS n FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $f0]..[$x, $f1]), $o) WHERE m >= $leg AND next != NONE)));
    LET $hit = SELECT * FROM $st WHERE n.m >= $leg AND geo::distance(p0, n.p1) <= $ret AND duration::secs(n.t1 - t0) <= $win;
    RETURN fn::location_result(({ leg_m: $leg, return_m: $ret, window_s: $win, steps: math::sum(array::map($w.xs, |$x: string| (SELECT count() AS n FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $f0]..[$x, $f1]), $o) GROUP ALL)[0].n ?? 0)),
             long_steps: array::len($st), flagged: array::len($hit),
             rows: (SELECT track, fn::et(t0) AS a_et, fn::et(t1) AS b_et, fn::et(n.t1) AS back_et,
                           fn::location_spot(p0, p0_record, 'location', $o) AS a_spot, fn::location_spot(p1, p1_record, 'location', $o) AS b_spot, fn::location_spot(n.p1, next_record, 'location', $o) AS back_spot,
                           math::round(m) AS leg1_m, math::round(n.m) AS leg2_m, math::round(geo::distance(p0, n.p1)) AS return_m
                    FROM array::slice($hit, 0, $o.limit ?? 2000)) }), $o);
} COMMENT "Second device T2: inside one path, a fix jumps at least dd_flip_leg_m away and the next comes back within dd_flip_return_m of the first, all within dd_flip_window_s; pairs by track_step.next";

-- T3: consecutive fixes with the same timestamp far apart.
DEFINE FUNCTION OVERWRITE fn::dd_jump($o: option<object>) {
    LET $w = fn::dd_window($o); LET $jump = fn::rule('dd_jump_m');
    -- Rows are read per export inside the closure and shaped outside it: the same projection with ORDER BY inside a
    -- closure ran 15 times slower on 4.0.1 (measured 2026-11-13: 8.1 s against 0.7 s, whole record).
    LET $st = array::flatten(array::map($w.xs, |$x: string| (SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, track, t0, p0, p1, m FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $w.from]..[$x, $w.to]), $o) WHERE s = 0 AND m >= $jump)));
    LET $hit = SELECT track, fn::et(t0) AS at_et, fn::location_spot(p0, p0_record, 'location', $o) AS from_spot, fn::location_spot(p1, p1_record, 'location', $o) AS to_spot, math::round(m) AS metres FROM $st ORDER BY at_et;
    RETURN fn::location_result(({ jump_m: $jump, flagged: array::len($hit), rows: array::slice($hit, 0, $o.limit ?? 2000) }), $o);
} COMMENT "Second device T3: consecutive fixes of one path with the same timestamp at least dd_jump_m apart";

-- T4: fixes at the same minute in different paths, far apart: two devices recording at once.
DEFINE FUNCTION OVERWRITE fn::dd_cross_path($o: option<object>) {
    LET $w = fn::dd_window($o); LET $min = fn::rule('multi_device_min_m');
    LET $fx = array::flatten(array::map($w.xs, |$x: string| (SELECT id, time, track, point FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $w.from]..[$x, $w.to]), $o))));
    LET $g = SELECT time, array::group(track) AS tracks, array::group(point) AS pts, array::group([[id, point]]) AS fix_records, count() AS n FROM $fx GROUP BY time;
    LET $multi = array::filter($g, |$r: any| array::len($r.tracks) > 1);
    LET $rows = array::filter(array::map($multi, |$r: any| { at_et: fn::et($r.time), tracks: $r.tracks, fixes: $r.n, spots: IF fn::location_overlay_active($o) AND fn::location_has_kind('point:', $o) THEN array::map($r.fix_records, |$q: any| fn::location_spot($q[1], $q[0], 'location', $o)) ELSE array::map($r.pts, |$q: any| fn::spot_text($q)) END,
        spread_m: math::round(math::max(array::flatten(array::map($r.pts, |$a: any| array::map($r.pts, |$b: any| geo::distance($a, $b)))))) }), |$r: any| $r.spread_m > $min);
    RETURN fn::location_result(({ min_m: $min, same_minute_in_two_paths: array::len($multi), flagged: array::len($rows), rows: array::slice($rows, 0, $o.limit ?? 2000) }), $o);
} COMMENT "Second device T4: fixes at the same minute in different paths more than multi_device_min_m apart";

-- Impossible speed between consecutive fixes of one path (rule impossible_speed_mph).
DEFINE FUNCTION OVERWRITE fn::dd_impossible_speed($o: option<object>) {
    LET $w = fn::dd_window($o); LET $mph = fn::rule('impossible_speed_mph');
    LET $st = array::flatten(array::map($w.xs, |$x: string| (SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, track, t0, t1, m, s, mps, p0, p1 FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $w.from]..[$x, $w.to]), $o) WHERE s > 0 AND mps * 2.23694 > $mph)));
    LET $hit = SELECT track, fn::et(t0) AS from_et, fn::et(t1) AS to_et, math::round(m) AS metres, s AS seconds, math::round(mps * 2.23694) AS mph,
                      fn::location_spot(p0, p0_record, 'location', $o) AS from_spot, fn::location_spot(p1, p1_record, 'location', $o) AS to_spot
               FROM $st ORDER BY from_et;
    RETURN fn::location_result(({ mph: $mph, flagged: array::len($hit), rows: array::slice($hit, 0, $o.limit ?? 2000) }), $o);
} COMMENT "Consecutive fixes of one path farther apart than a car could go at impossible_speed_mph";

DEFINE FUNCTION OVERWRITE fn::second_device($o: option<object>) {
    RETURN fn::location_result(({ off_visit: fn::dd_off_visit($o), flip_flop: fn::dd_flip_flop($o), aba_flip: fn::dd_aba_flip($o), jump: fn::dd_jump($o),
             cross_path: fn::dd_cross_path($o), impossible_speed: fn::dd_impossible_speed($o) }), $o);
} COMMENT "All second-device reads (T1-T5 and impossible speed) for one window";
