-- Vestigia geo graph (analysis/geo2): hidden stops — steps, legs and trips that took much longer than they should have.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11. Owner 14:13-14:20: the ratio is the detector (flag durations over 125% /
-- 150% of expected); haversine for point to point (no API calls), Radar routing for whole trips; full resolution.
-- Needs 010 (route_estimate) and 011 (track_step, built by fn::build_track_steps_range and fn::build_step_modes).
-- Expected time for a GPS step = straight-line metres / her own median speed for the mode, taken over the WHOLE record,
-- so a flag never depends on the dates asked for. Steps under min_m are GPS jitter and are not judged.

REMOVE FUNCTION IF EXISTS fn::gps_steps_year;
REMOVE FUNCTION IF EXISTS fn::gps_steps;
REMOVE FUNCTION IF EXISTS fn::trip_spans;

DEFINE FUNCTION OVERWRITE fn::step_speeds($min_m: number) {
    LET $g = SELECT mode, math::median(mps) AS v, count() AS n FROM track_step WHERE m >= $min_m AND s > 0 AND mode != NONE GROUP BY mode;
    LET $all = (SELECT VALUE math::median(mps) FROM track_step WHERE m >= $min_m AND s > 0 GROUP ALL)[0];
    LET $car = (array::filter($g, |$r: any| $r.mode = 'car')[0].v) ?? $all;
    RETURN { car: $car, foot: (array::filter($g, |$r: any| $r.mode = 'foot')[0].v) ?? $all,
             bike: (array::filter($g, |$r: any| $r.mode = 'bike')[0].v) ?? $car, steps_by_mode: $g };
} COMMENT "Her median straight-line speed (m/s) per mode over every stored step of min_m or more; a mode with no steps falls back to car (bike) or all steps";

-- Options: from, to (UTC datetimes, default whole record), ratio (default 1.5), min_m (default 100), limit (default 2000).
DEFINE FUNCTION OVERWRITE fn::slow_steps($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_m = $o.min_m ?? 100;
    LET $v = fn::step_speeds($min_m);
    LET $all = (SELECT count() AS n FROM track_step WHERE t0 >= $from AND t0 < $to GROUP ALL)[0].n ?? 0;
    LET $rated = SELECT id, track, trip, mode, mode_source, t0, t1, m, s, p0, p1,
                        m / (IF mode = 'foot' THEN $v.foot ELSE IF mode = 'bike' THEN $v.bike ELSE $v.car END) AS expected_s
                 FROM track_step WHERE t0 >= $from AND t0 < $to AND m >= $min_m AND s > 0 AND mode != NONE;
    LET $rated2 = SELECT *, s / expected_s AS ratio, s - expected_s AS excess_s FROM $rated;
    LET $flagged = SELECT * FROM $rated2 WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN {
        ratio: $ratio, min_m: $min_m, from: $from, to: $to, speeds_mps: { car: $v.car, foot: $v.foot, bike: $v.bike },
        steps: $all, judged: array::len($rated2), jitter_steps: $all - array::len($rated2), flagged: array::len($flagged),
        over: { r125: array::len(array::filter($rated2, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated2, |$r: any| $r.ratio > 1.5)),
                r200: array::len(array::filter($rated2, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated2, |$r: any| $r.ratio > 3)) },
        rows: (SELECT id, track, trip, mode, mode_source, fn::et(t0) AS from_et, fn::et(t1) AS to_et, math::round(m) AS metres, s AS seconds,
                      math::round(expected_s) AS expected_s, math::fixed(ratio, 2) AS ratio, math::round(excess_s) AS excess_s, fn::hm(math::round(excess_s)) AS excess,
                      p0.coordinates AS from_lnglat, p1.coordinates AS to_lnglat
               FROM array::slice($flagged, 0, $o.limit ?? 2000))
    };
} COMMENT "GPS steps (stored, full resolution) that took more than ratio (default 1.5) times the expected time at her whole-record median speed for the mode; steps under min_m (default 100 m) are jitter; worst excess first; counts over 125/150/200/300%";

-- Visit to visit: time from leaving one visit to arriving at the next, against the straight-line distance between the two
-- spots at her whole-record median car step speed. Options as fn::slow_steps; min_m default 200.
DEFINE FUNCTION OVERWRITE fn::slow_legs($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_m = $o.min_m ?? 200;
    LET $v = $o.car_mps ?? fn::step_speeds(100).car;
    LET $legs = SELECT in AS before, out AS after, in.end AS left_at, out.start AS arrived_at, gap_s, distance_m,
                       in.address AS from_address, out.address AS to_address
                FROM followed_by WHERE in.end >= $from AND in.end < $to AND distance_m >= $min_m AND gap_s > 0;
    LET $rated = SELECT *, distance_m / $v AS expected_s, gap_s / (distance_m / $v) AS ratio, gap_s - distance_m / $v AS excess_s FROM $legs;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN { ratio: $ratio, car_mps: $v, legs: array::len($rated), flagged: array::len($flagged),
             over: { r125: array::len(array::filter($rated, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($rated, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated, |$r: any| $r.ratio > 3)) },
             rows: (SELECT before, after, fn::et(left_at) AS left_et, fn::et(arrived_at) AS arrived_et, fn::hm(gap_s) AS took, fn::hm(math::round(expected_s)) AS expected,
                           math::fixed(ratio, 2) AS ratio, fn::hm(math::round(excess_s)) AS excess, math::round(excess_s) AS excess_s,
                           math::fixed(distance_m / 1609.344f, 1) AS miles, from_address, to_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) };
} COMMENT "Visit-to-visit legs whose time between leaving and arriving is more than ratio (default 1.5) times the straight-line distance at her whole-record median car speed; legs under min_m (default 200 m) skipped; worst excess first";

-- Whole trips against the routed time Radar gave (route_estimate, keyed exactly as fn::route_orders sent them: start and
-- end 4-decimal keys, mode, Eastern hour of the start). Options: from, to, ratio (default 1.5), limit.
DEFINE FUNCTION OVERWRITE fn::slow_trips($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5;
    LET $sel = |$t: string, $mode: string| (SELECT id, start, end, distance_m, start_address, end_address, $mode AS mode,
                    type::record('route_estimate', [fn::key4(from_point ?? from.point), fn::key4(to_point ?? out.point), $mode, time::hour(fn::local(start))]) AS route
                FROM type::table($t) WHERE start >= $from AND start < $to AND (from_point ?? from.point) != NONE AND (to_point ?? out.point) != NONE AND (distance_m ?? 0) >= 200);
    LET $trips = array::concat(array::concat($sel('driving_to', 'car'), $sel('walking_to', 'foot')), array::concat($sel('cycling_to', 'bike'), $sel('travelled_to', 'car')));
    LET $timed = SELECT *, duration::millis(end - start) / 1000f AS took_s, route.duration_s AS expected_s, route.distance_m AS route_m FROM $trips;
    LET $rated = SELECT *, took_s / expected_s AS ratio, took_s - expected_s AS excess_s FROM $timed WHERE expected_s > 0;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN { ratio: $ratio, trips: array::len($trips), judged: array::len($rated), no_route: array::len($trips) - array::len($rated), flagged: array::len($flagged),
             median_ratio: IF array::len($rated) > 0 THEN math::median($rated.ratio) ELSE NONE END,
             over: { r125: array::len(array::filter($rated, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($rated, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated, |$r: any| $r.ratio > 3)) },
             rows: (SELECT id AS trip, mode, fn::et(start) AS start_et, fn::et(end) AS end_et, fn::hm(math::round(took_s)) AS took, fn::hm(math::round(expected_s)) AS expected,
                           math::fixed(ratio, 2) AS ratio, fn::hm(math::round(excess_s)) AS excess, math::round(excess_s) AS excess_s,
                           math::fixed((distance_m ?? 0) / 1609.344f, 1) AS miles, math::fixed((route_m ?? 0) / 1609.344f, 1) AS route_miles, start_address, end_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) };
} COMMENT "Whole trips (200 m or more) whose recorded duration is more than ratio (default 1.5) times the Radar routed duration for the same start, end, mode and Eastern hour; worst excess first; counts over 125/150/200/300%";

-- Repeated routes (owner 2026-11-11 17:06): a trip she makes often, judged against her OWN usual time for that route.
-- Route = mode + start address + end address (Radar label of the start and end spot; the spot key when there is no
-- label). Usual = her median time over every trip on the route in the whole record, so a flag never depends on the dates
-- asked for. Only routes with min_trips or more (default 5) are judged. Options: from, to, ratio (default 1.5),
-- min_trips, limit. Radar's ratio for the same trip is shown beside it, unchanged.
DEFINE FUNCTION OVERWRITE fn::slow_repeats($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_trips = $o.min_trips ?? 5;
    LET $sel = |$t: string, $mode: string| (SELECT id, start, end, distance_m, $mode AS mode,
                    from.labels.address ?? record::id(from) AS a0, out.labels.address ?? record::id(out) AS a1,
                    duration::millis(end - start) / 1000f AS took_s
                FROM type::table($t) WHERE from != NONE AND out != NONE AND (distance_m ?? 0) >= 200);
    LET $all = array::concat(array::concat($sel('driving_to', 'car'), $sel('walking_to', 'foot')), array::concat($sel('cycling_to', 'bike'), $sel('travelled_to', 'car')));
    LET $routes = SELECT mode, a0, a1, count() AS n, math::median(took_s) AS usual_s FROM $all GROUP BY mode, a0, a1;
    LET $rep = SELECT * FROM $routes WHERE n >= $min_trips AND usual_s > 0;
    LET $m = object::from_entries(array::map($rep, |$r: any| [string::concat($r.mode, '|', $r.a0, '|', $r.a1), { n: $r.n, usual_s: $r.usual_s }]));
    LET $on = SELECT *, $m[string::concat(mode, '|', a0, '|', a1)] AS route FROM $all WHERE start >= $from AND start < $to;
    LET $rated = SELECT *, took_s / route.usual_s AS ratio, took_s - route.usual_s AS excess_s FROM $on WHERE route != NONE;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN { ratio: $ratio, min_trips: $min_trips, routes: array::len($rep), trips_on_routes: array::len($rated), flagged: array::len($flagged),
             over: { r125: array::len(array::filter($rated, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($rated, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated, |$r: any| $r.ratio > 3)) },
             rows: (SELECT id AS trip, mode, fn::et(start) AS start_et, fn::et(end) AS end_et, fn::hm(math::round(took_s)) AS took,
                           fn::hm(math::round(route.usual_s)) AS usual, route.n AS route_trips, math::fixed(ratio, 2) AS ratio,
                           fn::hm(math::round(excess_s)) AS excess, math::round(excess_s) AS excess_s,
                           math::fixed((distance_m ?? 0) / 1609.344f, 1) AS miles, a0 AS from_address, a1 AS to_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) };
} COMMENT "Trips on routes she repeats (min_trips or more, default 5; route = mode + start address + end address) that took more than ratio (default 1.5) times her own median time for that route over the whole record; worst excess first";
