-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): twins, flips and noise, ported from the old analysis/geo file db/surreal/0014 as
-- READ-ONLY reads with a date window (the old fn::geo_detect_noise wrote flags onto every point; these write nothing).
-- Byline: Claude Code · Opus 5.5 · 2026-11-11 (flips by track_step.next, noise per path; spots as "lat, lng" text with
-- address and place, owner 21:49); Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope (export /
-- person / format in the options; each path is read in its own export's id range). Owner 18:41 "Yes, port them". The rules and their meaning are unchanged:
--   twin (owner 2026-11-10 10:29, both phones on her): a fix whose previous fix in the same path is 0 < m <= twin_max_m and
--     <= twin_window_s seconds earlier. On geo2 2026-11-11: 84 such steps (the old file found 84 pairs at 0-20 m).
--   flip (owner 2026-11-10 10:33, "when she left the other phone with our daughter. That is the significant part"):
--     Dawarich sandwich check, a fix that jumps at least noise_spike_min_m away and back at more than
--     impossible_speed_mph while its neighbours are within normal speed of each other. Never noise.
--   noise (owner 2026-11-10 10:22-10:25, stationary drift, radius noise_stay_radius_m, adjustable): duplicate (exact copy
--     of the previous fix: 0 m, same time), stay_jitter_visit, stay_jitter_between, stay_jitter_edge, stay_jitter_cluster,
--     in that order. A fix inside a visit but farther than dd_far_m is never noise (a second-device candidate).
--   noise_m: the smallest same-place radius at which the fix would count as noise, so the radius can change at read time.
-- A step under a minute counts as one minute for speeds (the export records minutes). Previous and next fixes come from
-- the stored steps: the step arriving at a fix has the fix's own id (track_step:<fix id>), the step leaving it is that
-- step's next. Fixes, steps, visits and neighbourhoods are read per path by record-id range; nothing builds a whole-window
-- array.

DEFINE FUNCTION OVERWRITE fn::mph_ms($m: number, $s: number) {
    RETURN $m / 1609.344 / (math::max([60, $s]) / 3600.0);
} COMMENT "Miles per hour for metres over seconds; under a minute counts as one minute (minute-resolution export)";

-- Twins: both phones on her, a near-copy of the previous fix in the same minute.
DEFINE FUNCTION OVERWRITE fn::dd_twins($o: option<object>) {
    LET $w = fn::dd_window($o); LET $tmax = fn::rule('twin_max_m'); LET $ts = fn::rule('twin_window_s');
    -- Read per export inside the closure, shaped outside it (a projection with ORDER BY inside a closure ran 15 times slower)
    LET $st = array::flatten(array::map($w.xs, |$x: string| (SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, track, cur, prev, t1, m, s, p1 FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $w.from]..[$x, $w.to]), $o) WHERE m > 0 AND m <= $tmax AND s <= $ts)));
    LET $hit = SELECT track, cur AS fix, prev AS twin_of, fn::et(t1) AS at_et, math::fixed(m, 1) AS metres, s AS seconds, fn::location_spot(p1, p1_record, 'location', $o) AS spot FROM $st ORDER BY at_et;
    RETURN fn::location_result(({ twin_max_m: $tmax, twin_window_s: $ts, flagged: array::len($hit), rows: array::slice($hit, 0, $o.limit ?? 2000) }), $o);
} COMMENT "Twins (both phones on her) in the exports in scope (export / person / format; every export when none): fixes within twin_max_m of the previous fix of the same path and at most twin_window_s later";

-- Flips: a fix that jumps away and back at impossible speed while its neighbours are within normal speed of each other.
-- Two-stage streaming read: stage 1 reads the window's steps that already break the rule on their own (long and too fast)
-- with the step that follows each in its path (track_step.next); stage 2 checks the return step on that small set.
DEFINE FUNCTION OVERWRITE fn::dd_flips($o: option<object>) {
    LET $w = fn::dd_window($o); LET $f0 = $w.from; LET $f1 = $w.to;
    LET $jump = fn::rule('noise_spike_min_m'); LET $vmax = fn::rule('impossible_speed_mph');
    LET $st = array::flatten(array::map($w.xs, |$x: string| (SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, track, cur, t0, t1, p0, p1, m, s, next.{m, s, p1} AS n FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $f0]..[$x, $f1]), $o)
              WHERE m >= $jump AND next != NONE AND fn::mph_ms(m, s) > $vmax)));
    LET $hit = SELECT * FROM $st WHERE n.m >= $jump AND fn::mph_ms(n.m, n.s) > $vmax AND fn::mph_ms(geo::distance(p0, n.p1), s + n.s) <= $vmax;
    RETURN fn::location_result(({ jump_m: $jump, mph: $vmax, flagged: array::len($hit),
             rows: (SELECT track, cur AS fix, fn::et(t1) AS at_et, fn::location_spot(p1, p1_record, 'location', $o) AS spot, fn::location_spot(p0, p0_record, 'location', $o) AS before_spot, fn::location_spot(n.p1, next_record, 'location', $o) AS after_spot,
                           math::round(m) AS jump_m, math::round(n.m) AS back_m, math::round(fn::mph_ms(m, s)) AS mph_out, math::round(fn::mph_ms(n.m, n.s)) AS mph_back
                    FROM array::slice($hit, 0, $o.limit ?? 2000)) }), $o);
} COMMENT "Flips (likely the other phone) in the exports in scope (export / person / format; every export when none): a fix at least noise_spike_min_m from both neighbours, reached and left faster than impossible_speed_mph, while the neighbours are within that speed of each other; pairs by track_step.next";

-- One path's verdicts for its fixes in [c.from, c.to). Reads, all by record-id range: the path's fixes (filtered to the
-- path, since paths overlap), every fix (any path) within noise_stay_window_min of the path, the top-level visits that
-- started up to the longest visit before the path and up to its end, and the first top-level visit after the path. The
-- step arriving at each fix is track_step:<fix id>; the step leaving it is that step's next. Rows carry raw points; the
-- caller turns the ones it returns into spot text.
DEFINE FUNCTION OVERWRITE fn::noise_path($tr: record<track>, $c: object) {
    -- step C: the path's own first and last fix bound every read (Google's block is used nowhere)
    LET $x = record::id($tr)[0]; LET $w0 = $tr.derived.first_fix ?? record::id($tr)[1]; LET $w1 = $tr.derived.last_fix ?? $tr.end; LET $f0 = $c.from; LET $f1 = $c.to;
    LET $fx = SELECT id, time, point FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $w0]..=[$x, $w1, 2147483647, 2147483647]), $c) WHERE track = $tr AND time >= $f0 AND time < $f1;
    IF array::len($fx) = 0 { RETURN []; };
    LET $n0 = $w0 - $c.win; LET $n1 = $w1 + $c.win;
    LET $nb = SELECT time, point FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $n0]..=[$x, $n1, 2147483647, 2147483647]), $c);
    LET $v0 = $w0 - $c.back;
    LET $vs = SELECT id, start, end, point ?? out.point AS p FROM fn::location_rows((SELECT VALUE id FROM visited:[$x, $v0]..=[$x, $w1, 2147483647]), $c) WHERE level = 0;
    LET $next_visit = SELECT id, start, end, point ?? out.point AS p FROM fn::location_rows((SELECT VALUE id FROM visited:[$x, $w1]..[$x, d'2100-01-01T00:00:00Z']), $c) WHERE level = 0 AND start > $w1 LIMIT 1;
    LET $vall = array::concat($vs, $next_visit);
    LET $r = $c.r; LET $far = $c.far; LET $win = $c.win; LET $minpts = $c.minpts; LET $vmax = $c.vmax; LET $jump = $c.jump; LET $tmax = $c.tmax; LET $ts = $c.ts;
    RETURN array::map($fx, |$f: any| {
        LET $t = $f.time; LET $loc = $f.point;
        LET $sid = type::record('track_step', record::id($f.id));
        LET $a = (SELECT prev, m, s, p0, next.{m, s, p1} AS n FROM fn::location_rows([$sid], $c))[0];
        LET $b = $a.n;
        LET $spike = $a != NONE AND $b != NONE AND $a.m >= $jump AND $b.m >= $jump
            AND fn::mph_ms($a.m, $a.s) > $vmax AND fn::mph_ms($b.m, $b.s) > $vmax
            AND fn::mph_ms(geo::distance($a.p0, $b.p1), $a.s + $b.s) <= $vmax;
        LET $twin = $a != NONE AND $a.m > 0 AND $a.m <= $tmax AND $a.s <= $ts;
        LET $dup = $a != NONE AND $a.m = 0 AND $a.s = 0;
        LET $visit = array::last(array::filter($vs, |$v: any| $v.start <= $t AND $v.end >= $t));
        LET $pv = array::last(array::filter($vs, |$v: any| $v.start <= $t));
        LET $nv = array::first(array::filter($vall, |$v: any| $v.start > $t));
        LET $vdist = IF $visit != NONE THEN geo::distance($loc, $visit.p) ELSE NONE END;
        LET $dp = IF $pv != NONE THEN geo::distance($loc, $pv.p) ELSE NONE END;
        LET $dn = IF $nv != NONE THEN geo::distance($loc, $nv.p) ELSE NONE END;
        LET $between = $visit = NONE AND $pv != NONE AND $nv != NONE AND geo::distance($pv.p, $nv.p) <= $r AND $dp <= $r;
        LET $edge_p = $visit = NONE AND $dp != NONE AND $dp <= $r;
        LET $edge_n = $visit = NONE AND $dn != NONE AND $dn <= $r;
        LET $t0 = $t - $win; LET $t1 = $t + $win;
        LET $near = array::filter($nb, |$q: any| $q.time >= $t0 AND $q.time <= $t1).point;
        LET $center = IF array::len($near) >= $minpts
            THEN <geometry<point>> [math::median(array::map($near, |$q: any| $q.coordinates[0])), math::median(array::map($near, |$q: any| $q.coordinates[1]))]
            ELSE NONE END;
        LET $spread = IF $center != NONE THEN math::max(array::map($near, |$q: any| geo::distance($q, $center))) ELSE NONE END;
        LET $edge = array::filter([$dp, $dn], |$d: any| $d != NONE);
        LET $stay_m = IF $visit != NONE THEN $vdist ELSE IF $visit = NONE AND array::len($edge) > 0 THEN math::min($edge) ELSE NONE END;
        LET $cluster_m = IF $center != NONE AND ($vdist = NONE OR $vdist <= $far) THEN $spread ELSE NONE END;
        LET $cand = array::filter([$stay_m, $cluster_m], |$d: any| $d != NONE AND $d <= $far);
        LET $noise_m = IF $dup THEN 0 ELSE IF array::len($cand) > 0 THEN math::fixed(math::min($cand), 1) ELSE NONE END;
        LET $reason = IF $dup THEN 'duplicate'
            ELSE IF $visit != NONE AND $vdist <= $r THEN 'stay_jitter_visit'
            ELSE IF $between THEN 'stay_jitter_between'
            ELSE IF $edge_p OR $edge_n THEN 'stay_jitter_edge'
            ELSE IF ($vdist = NONE OR $vdist <= $far) AND $spread != NONE AND $spread <= $r THEN 'stay_jitter_cluster'
            ELSE NONE END;
        RETURN { fix: $f.id, track: $tr, time: $t, point: $loc, noise: $reason != NONE, reason: $reason, noise_m: $noise_m,
                 center_record: IF $reason = 'stay_jitter_visit' THEN $visit.id ELSE IF $reason = 'stay_jitter_between' THEN $pv.id ELSE IF $reason = 'stay_jitter_edge' THEN (IF $edge_p THEN $pv.id ELSE $nv.id END) ELSE NONE END,
                 center: IF $reason = 'stay_jitter_visit' THEN $visit.p ELSE IF $reason = 'stay_jitter_between' THEN $pv.p
                     ELSE IF $reason = 'stay_jitter_edge' THEN (IF $edge_p THEN $pv.p ELSE $nv.p END)
                     ELSE IF $reason = 'stay_jitter_cluster' THEN $center ELSE NONE END,
                 metres_from_visit: IF $vdist != NONE THEN math::round($vdist) ELSE NONE END,
                 twin: $twin, twin_of: IF $twin THEN $a.prev ELSE NONE END, twin_m: IF $twin THEN math::fixed($a.m, 1) ELSE NONE END,
                 flip: $spike, flip_m: IF $spike THEN math::round($a.m) ELSE NONE END };
    });
} COMMENT "Noise, twin and flip verdict rows for one path's fixes in [c.from, c.to) (helper of fn::noise_points; c holds the window and the rules); fixes and visits are read in the path's own export (the sha in its id); rows carry raw points";

-- Noise, twin and flip verdict for every fix in the window. Options: from, to, radius_m (default noise_stay_radius_m,
-- capped at dd_far_m), only ('noise' | 'kept' | 'twins' | 'flips' | 'all', default 'all'), limit.
-- Per path: paths whose first fix is up to the longest path (first to last fix) before `from` (step C: track ids hold the first fix).
-- Each path returns small counts and at most `limit` picked rows; the rows returned are those of the first paths (in path
-- start order) that fill the limit, so no call ever joins the whole window's rows.
DEFINE FUNCTION OVERWRITE fn::noise_points($o: option<object>) {
    LET $w = fn::dd_window($o); LET $x = $w.x; LET $xs = $w.xs;
    LET $far = fn::rule('dd_far_m');
    LET $c = object::extend($o ?? {}, { x: $x, from: $w.from, to: $w.to, far: $far, r: math::min([$o.radius_m ?? fn::rule('noise_stay_radius_m'), $far]),
               win: duration::from_mins(fn::rule('noise_stay_window_min')), minpts: fn::rule('noise_stay_min_points'),
               vmax: fn::rule('impossible_speed_mph'), jump: fn::rule('noise_spike_min_m'), tmax: fn::rule('twin_max_m'), ts: fn::rule('twin_window_s'),
               -- an empty scope skips the reads: math::max over no rows is a float, not NONE, and duration::from_secs refuses it
               back: duration::from_secs(IF array::len($xs) = 0 THEN 86400 ELSE (SELECT VALUE math::max(duration_s) FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs GROUP ALL)[0] ?? 86400 END) });
    LET $span = duration::from_secs(IF array::len($xs) = 0 THEN 86400 ELSE (SELECT VALUE math::max(derived.duration_s) FROM track WHERE record::id(id)[0] INSIDE $xs GROUP ALL)[0] ?? 86400 END);
    LET $p0 = $w.from - $span; LET $p1 = $w.to;
    LET $tracks = array::flatten(array::map($xs, |$x: string| (SELECT VALUE id FROM track:[$x, $p0]..[$x, $p1])));
    LET $only = $o.only ?? 'all'; LET $lim = $o.limit ?? 2000;
    LET $reasons = [NONE, 'duplicate', 'stay_jitter_between', 'stay_jitter_cluster', 'stay_jitter_edge', 'stay_jitter_visit'];
    LET $per = array::map($tracks, |$tr: record<track>| {
        LET $rows = fn::noise_path($tr, $c);
        LET $pick = IF $only = 'noise' THEN array::filter($rows, |$p: any| $p.noise) ELSE IF $only = 'kept' THEN array::filter($rows, |$p: any| !$p.noise)
            ELSE IF $only = 'twins' THEN array::filter($rows, |$p: any| $p.twin) ELSE IF $only = 'flips' THEN array::filter($rows, |$p: any| $p.flip) ELSE $rows END;
        RETURN { points: array::len($rows), noise: array::len(array::filter($rows, |$p: any| $p.noise)),
                 twins: array::len(array::filter($rows, |$p: any| $p.twin)), flips: array::len(array::filter($rows, |$p: any| $p.flip)),
                 by_reason: array::map($reasons, |$k: any| array::len(array::filter($rows, |$p: any| $p.reason = $k))),
                 picked: array::len($pick), rows: array::slice($pick, 0, $lim) };
    });
    LET $cut = array::fold($per, { n: 0, k: 0 }, |$acc: object, $p: object| IF $acc.n >= $lim THEN $acc ELSE { n: $acc.n + $p.picked, k: $acc.k + 1 } END);
    LET $rows = array::slice(array::flatten(array::slice($per, 0, $cut.k).rows), 0, $lim);
    LET $points = math::sum($per.points); LET $noise = math::sum($per.noise);
    RETURN fn::location_result(({ radius_m: $c.r, points: $points, noise: $noise, kept: $points - $noise, twins: math::sum($per.twins), flips: math::sum($per.flips),
             reasons: array::filter(array::map($reasons, |$k: any, $i: int| { reason: $k, points: math::sum(array::map($per, |$p: any| $p.by_reason[$i])) }), |$g: any| $g.points > 0),
             only: $only,
             rows: (SELECT fix, track, fn::et(time) AS time_et, fn::location_spot(point, fix, 'location', $o) AS spot, noise, reason, noise_m, fn::location_spot(center, center_record, 'location', $o) AS stay_center,
                           metres_from_visit, twin, twin_of, twin_m, flip, flip_m FROM $rows) }), $o);
} COMMENT "Noise, twin and flip verdict for every GPS fix in [from, to) of the exports in scope (export / person / format; every export when none), computed at read time per path (nothing written): duplicate, stay_jitter_visit/between/edge/cluster at radius_m (default noise_stay_radius_m, capped at dd_far_m), noise_m, stay_center, twin, flip; points as spot text with address and place";
