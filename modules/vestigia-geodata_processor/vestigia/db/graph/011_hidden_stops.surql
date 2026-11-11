-- Vestigia geo graph (analysis/geo2): hidden stops — steps that took much longer than their distance needs.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11. Owner 14:13-14:19: flag point-to-point durations more than 125% / 150% of the
-- expected time; haversine for point to point (no API calls), Radar for whole trips; full-resolution coordinates.
-- Looked up: functions/geo (geo::distance = haversine metres), functions/array (array::windows, array::filter).
-- Expected time for a GPS step = straight-line distance / her own median straight-line speed for that mode, measured from
-- the same steps (self-calibrated, so normal road detours are already inside the median). The mode of a step is the mode
-- of the trip whose time span contains it; with no trip, the path's own median speed decides (over 3 m/s: car, else foot).

DEFINE FUNCTION OVERWRITE fn::trip_spans($from: datetime, $to: datetime) {
    LET $sel = |$t: string, $m: string| (SELECT start, end, $m AS mode FROM type::table($t) WHERE start < $to AND end > $from);
    RETURN array::concat(array::concat($sel('driving_to', 'car'), $sel('walking_to', 'foot')), array::concat($sel('cycling_to', 'bike'), $sel('travelled_to', 'car')));
} COMMENT 'Trips overlapping [from, to) with their start, end and mode (car, foot, bike); unknown-mode trips count as car';

-- Every consecutive pair of GPS fixes in [from, to), full resolution: metres (haversine), seconds, metres per second, mode.
-- Kept small (segment number, times, two [lng, lat]) and read one calendar year at a time: a single array may not exceed
-- 16 MiB on 4.0.1 (array::windows over the whole record hit that limit).
DEFINE FUNCTION OVERWRITE fn::gps_steps_year($from: datetime, $to: datetime) {
    LET $x = fn::export_sha();
    LET $p = SELECT record::id(track)[2] AS seg, time, point.coordinates AS c FROM track_point:[$x, $from]..[$x, $to];
    LET $trips = fn::trip_spans($from, $to);
    LET $steps = array::filter(array::map(array::windows($p, 2), |$w: any| {
        seg: $w[1].seg, same: $w[0].seg = $w[1].seg, t0: $w[0].time, t1: $w[1].time,
        m: geo::distance(<geometry<point>> $w[0].c, <geometry<point>> $w[1].c), s: time::unix($w[1].time) - time::unix($w[0].time), p0: $w[0].c, p1: $w[1].c
    }), |$s: any| $s.same AND $s.s > 0);
    RETURN array::map($steps, |$s: any| {
        seg: $s.seg, t0: $s.t0, t1: $s.t1, m: $s.m, s: $s.s, p0: $s.p0, p1: $s.p1, mps: $s.m / $s.s,
        mode: (array::filter($trips, |$t: any| $t.start <= $s.t0 AND $t.end >= $s.t1)[0].mode) ?? NONE
    });
} COMMENT 'Consecutive GPS fixes within one path in [from, to) (keep the window to about a quarter): full-resolution haversine metres, seconds, speed, the two [lng, lat] and the mode of the trip containing the step';

DEFINE FUNCTION OVERWRITE fn::gps_steps($from: datetime, $to: datetime) {
    -- one calendar quarter at a time (owner 2026-11-11 14:37: "quarterly chunks are pretty manageable")
    LET $q0 = math::floor((time::year($from) * 12 + time::month($from) - 1) / 3);
    LET $q1 = math::floor((time::year($to) * 12 + time::month($to) - 1) / 3);
    RETURN array::flatten(array::map(array::range($q0, $q1 + 1), |$q: int| {
        LET $f = <datetime> string::concat(<string> math::floor($q / 4), '-', string::slice(string::concat('0', <string> (($q % 4) * 3 + 1)), -2), '-01T00:00:00Z');
        LET $n = $q + 1;
        LET $t = <datetime> string::concat(<string> math::floor($n / 4), '-', string::slice(string::concat('0', <string> (($n % 4) * 3 + 1)), -2), '-01T00:00:00Z');
        RETURN fn::gps_steps_year(IF $f < $from THEN $from ELSE $f END, IF $t > $to THEN $to ELSE $t END);
    }));
} COMMENT 'fn::gps_steps_year for any window, one calendar quarter at a time';

-- Options: from, to (UTC datetimes), ratio (default 1.5 = 150%), min_m (default 100: shorter steps are GPS jitter and are
-- not judged by speed), limit (default 2000).
DEFINE FUNCTION OVERWRITE fn::slow_steps($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_m = $o.min_m ?? 100;
    LET $all = fn::gps_steps($from, $to);
    LET $judged0 = array::filter($all, |$s: any| $s.m >= $min_m);
    -- a path with no covering trip takes its mode from its own median speed
    LET $judged = array::map($judged0, |$s: any| IF $s.mode != NONE THEN $s ELSE object::extend($s, { mode: IF $s.mps > 3 THEN 'car' ELSE 'foot' END, mode_inferred: true }) END);
    LET $v_car = math::median(array::filter($judged, |$s: any| $s.mode = 'car').mps);
    LET $v_foot = math::median(array::filter($judged, |$s: any| $s.mode = 'foot').mps);
    LET $v_bike = math::median(array::filter($judged, |$s: any| $s.mode = 'bike').mps) ?? $v_car;
    LET $rated = array::map($judged, |$s: any| {
        LET $v = IF $s.mode = 'foot' THEN $v_foot ELSE IF $s.mode = 'bike' THEN $v_bike ELSE $v_car END;
        LET $exp = $s.m / $v;
        RETURN object::extend($s, { expected_s: math::round($exp), ratio: math::fixed($s.s / $exp, 2), excess_s: math::round($s.s - $exp) });
    });
    LET $flagged = array::filter($rated, |$s: any| $s.ratio > $ratio);
    RETURN {
        ratio: $ratio, min_m: $min_m, from: $from, to: $to,
        speeds_mps: { car: $v_car, foot: $v_foot, bike: $v_bike },
        steps: array::len($all), judged: array::len($judged), jitter_steps: array::len($all) - array::len($judged), flagged: array::len($flagged),
        rows: array::slice((SELECT seg, mode, mode_inferred, fn::et(t0) AS from_et, fn::et(t1) AS to_et, math::round(m) AS metres, s AS seconds,
                                   expected_s, ratio, excess_s, p0 AS from_lnglat, p1 AS to_lnglat
                            FROM $flagged ORDER BY excess_s DESC), 0, $o.limit ?? 2000)
    };
} COMMENT 'GPS steps (consecutive fixes, full resolution) that took more than ratio (default 1.5) times the expected time at her own median speed for the mode; steps under min_m (default 100 m) are jitter and not judged; worst excess first';

-- Visit to visit: the time from leaving one visit to arriving at the next, against the straight-line distance between
-- the two spots at her median car speed (the step medians above). Options as fn::slow_steps.
DEFINE FUNCTION OVERWRITE fn::slow_legs($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_m = $o.min_m ?? 200;
    LET $v = $o.car_mps ?? math::median(array::filter(fn::gps_steps($from, $to), |$s: any| $s.mode = 'car' AND $s.m >= 100).mps);
    LET $legs = SELECT in AS before, out AS after, in.end AS left_at, out.start AS arrived_at, gap_s, distance_m,
                       in.address AS from_address, out.address AS to_address
                FROM followed_by WHERE in.end >= $from AND in.end < $to AND distance_m >= $min_m AND gap_s > 0;
    LET $rated = SELECT *, math::round(distance_m / $v) AS expected_s, math::fixed(gap_s / (distance_m / $v), 2) AS ratio,
                        math::round(gap_s - distance_m / $v) AS excess_s FROM $legs;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN { ratio: $ratio, car_mps: $v, legs: array::len($rated), flagged: array::len($flagged),
             rows: (SELECT before, after, fn::et(left_at) AS left_et, fn::et(arrived_at) AS arrived_et, fn::hm(gap_s) AS took, fn::hm(expected_s) AS expected,
                           ratio, fn::hm(excess_s) AS excess, excess_s, math::fixed(distance_m / 1609.344f, 1) AS miles, from_address, to_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) };
} COMMENT 'Visit-to-visit legs whose time between leaving and arriving is more than ratio (default 1.5) times the straight-line distance at her median car speed; legs under min_m (default 200 m) skipped; worst excess first';
