-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): the two-phone pattern in the points, and the second-device signals by day.
-- Byline: Claude Code · Fable 5.2 · 2026-11-13. Owner 2026-11-12 23:29-23:31: when she carries both phones there are two
-- parallel tracks, sometimes about 100 m apart; "It's the points that get screwy and the paths. The points don't separate,
-- they end up intermixed" and "points that every other point doesn't necessarily line up correctly. That's a sign."
-- Read-only; candidate signals, not verdicts. Steps are read by record-id range on time, as in 014.
-- Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope (export / person / format in the options;
-- every export when none); each export's steps are read by its own id range and the results joined.
-- Options: from, to (UTC; default whole record), limit, and the thresholds named in each COMMENT.

DEFINE FUNCTION OVERWRITE fn::dd_alternating($o: option<object>) {
    LET $w = fn::dd_window($o); LET $f0 = $w.from; LET $f1 = $w.to;
    LET $leg = $o.leg_m ?? 100; LET $min = $o.min_alternations ?? 3; LET $back = $o.back_ratio ?? 0.5;
    -- A point, the next point and the one after: the middle one is away from both, and the outer two line up.
    LET $st = array::flatten(array::map($w.xs, |$x: string| (SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, track, t0, p0, p1, m, next.{m, p1} AS n FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $f0]..[$x, $f1]), $o) WHERE m >= $leg AND next != NONE)));
    LET $two = SELECT p0_record, p1_record, track, t0, p0, p1, m, n.m AS m2, geo::distance(p0, n.p1) AS back_m FROM $st WHERE n.m >= $leg;
    LET $alt = SELECT p0_record, p1_record, track, t0, p0, p1, m, back_m FROM $two WHERE back_m < $back * math::min([m, m2]);
    LET $by = SELECT track, count() AS alternations, math::median(m) AS median_m, math::max(m) AS longest_m, time::min(t0) AS first, time::max(t0) AS last
              FROM $alt GROUP BY track;
    LET $all = array::flatten(array::map($w.xs, |$x: string| (SELECT track, count() AS steps FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, $f0]..[$x, $f1]), $o) GROUP BY track)));
    LET $steps = object::from_entries((SELECT VALUE [<string> track, steps] FROM $all));
    LET $hit = SELECT *, $steps[<string> track] AS steps FROM $by WHERE alternations >= $min;
    -- One pair of spots per path: its widest alternation.
    LET $shown = SELECT *, (SELECT VALUE [fn::location_spot(p0, p0_record, 'location', $o), fn::location_spot(p1, p1_record, 'location', $o)] FROM $alt WHERE track = $parent.track ORDER BY m DESC LIMIT 1)[0] AS ex FROM $hit;
    RETURN fn::location_result(({ leg_m: $leg, min_alternations: $min, back_ratio: $back, paths_checked: array::len($all), flagged: array::len($hit),
             by_year: (SELECT year, count() AS paths, math::sum(alternations) AS alternations FROM (SELECT string::slice(fn::et(first), 0, 4) AS year, alternations FROM $hit) GROUP BY year ORDER BY year),
             rows: (SELECT fn::et(first) AS start_et, fn::et(last) AS end_et, alternations, steps + 1 AS points, fn::pct(alternations, steps) AS alternating_pct,
                           math::round(median_m) AS apart_m, math::round(longest_m) AS farthest_m, ex[0] AS one_spot, ex[1] AS other_spot
                    FROM $shown ORDER BY alternations DESC, start_et LIMIT $o.limit ?? 2000) }), $o);
} COMMENT "Two phones on one path: inside one path, a point is at least leg_m (default 100) from the point before it and the point after it, while those two outer points are within back_ratio (default 0.5) of the shorter leg of each other, so every other point lines up and neighbours do not. A path is listed when that happens at least min_alternations times (default 3): when, how many alternations, the share of its steps, the usual and farthest distance between the two sets of points, and one pair of spots. Most alternations first, with counts per year";

DEFINE FUNCTION OVERWRITE fn::dd_days($o: option<object>) {
    LET $q = object::extend($o ?? {}, { limit: 100000 });
    LET $a = SELECT string::slice(fix_et, 0, 10) AS day, 'off' AS sig FROM fn::dd_off_visit($q).rows WHERE at_edge = false;
    LET $b = SELECT string::slice(start_et, 0, 10) AS day, 'stay' AS sig FROM fn::dd_flip_flop($q).rows;
    LET $c = SELECT string::slice(start_et, 0, 10) AS day, 'alt' AS sig FROM fn::dd_alternating($q).rows;
    LET $d = SELECT string::slice(at_et, 0, 10) AS day, 'jump' AS sig FROM fn::dd_jump($q).rows;
    LET $e = SELECT string::slice(at_et, 0, 10) AS day, 'cross' AS sig FROM fn::dd_cross_path($q).rows;
    LET $f = SELECT string::slice(from_et, 0, 10) AS day, 'speed' AS sig FROM fn::dd_impossible_speed($q).rows;
    LET $all = array::concat(array::concat(array::concat($a, $b), array::concat($c, $d)), array::concat($e, $f));
    LET $g = SELECT day, count(sig = 'alt') AS intermixed_paths, count(sig = 'stay') AS visits_stay_and_move, count(sig = 'off') AS points_away_from_visit,
                    count(sig = 'jump') AS same_time_jumps, count(sig = 'cross') AS two_paths_at_once, count(sig = 'speed') AS impossible_speeds
             FROM $all GROUP BY day;
    LET $rows = SELECT *, (IF intermixed_paths > 0 THEN 1 ELSE 0 END) + (IF visits_stay_and_move > 0 THEN 1 ELSE 0 END) + (IF points_away_from_visit > 0 THEN 1 ELSE 0 END) + (IF same_time_jumps > 0 THEN 1 ELSE 0 END)
                          + (IF two_paths_at_once > 0 THEN 1 ELSE 0 END) + (IF impossible_speeds > 0 THEN 1 ELSE 0 END) AS signals FROM $g;
    RETURN fn::location_result(({ days: array::len($rows), days_with_two_or_more: array::len(array::filter($rows, |$r: any| $r.signals >= 2)),
             days_with_intermixed_paths: array::len(array::filter($rows, |$r: any| $r.intermixed_paths > 0)),
             by_month: (SELECT month, count() AS days, math::sum(intermixed_paths) AS intermixed_paths FROM (SELECT string::slice(day, 0, 7) AS month, intermixed_paths FROM $rows) GROUP BY month ORDER BY month),
             rows: (SELECT * FROM $rows ORDER BY signals DESC, intermixed_paths DESC, day LIMIT $o.limit ?? 2000) }), $o);
} COMMENT "The second-device signals by Eastern day: for each day with any signal, how many intermixed paths (fn::dd_alternating), visits with points both at the place and far away, points far from the visit they fall inside (not at its edge), same-timestamp jumps, two paths at one minute and impossible speeds, and how many of those six kinds the day has. Most kinds first, with days per month";
