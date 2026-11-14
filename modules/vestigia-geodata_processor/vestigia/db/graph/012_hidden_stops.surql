-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): hidden stops — steps, legs and trips that took much longer than they should have.
-- Byline: Claude Code · Opus 5.5 · 2026-11-11 (spots as "lat, lng" text with address and place, owner 21:49); Claude Code · Opus · 2026-11-13
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
-- (reads now take their scope from fn::scope: options export / person / format; her speeds and routes are those of the exports in scope). Owner 14:13-14:20: the ratio is the detector (flag durations over 125% /
-- 150% of expected); haversine for point to point (no API calls), Radar routing for whole trips; full resolution.
-- Needs 010 (route_estimate) and 011 (track_step, built by fn::build_track_steps_range and fn::build_step_modes).
-- Expected time for a GPS step = straight-line metres / her own median speed for the mode, taken over the WHOLE record,
-- so a flag never depends on the dates asked for. Steps under min_m are GPS jitter and are not judged.

REMOVE FUNCTION IF EXISTS fn::gps_steps_year;
REMOVE FUNCTION IF EXISTS fn::gps_steps;
REMOVE FUNCTION IF EXISTS fn::trip_spans;

DEFINE FUNCTION OVERWRITE fn::step_speeds($min_m: number, $s: option<object>) {
    LET $xs = ($s ?? fn::scope(NONE)).exports;
    -- the steps of each export by its id range (each step id starts with the export sha), then grouped
    LET $st = array::flatten(array::map($xs, |$x: string| (SELECT mode, mps FROM fn::location_rows((SELECT VALUE id FROM track_step:[$x, d'1900-01-01T00:00:00Z']..[$x, d'9999-01-01T00:00:00Z']), $s) WHERE m >= $min_m AND s > 0)));
    LET $g = SELECT mode, math::median(mps) AS v, count() AS n FROM $st WHERE mode != NONE GROUP BY mode;
    LET $all = (SELECT VALUE math::median(mps) FROM $st GROUP ALL)[0];
    LET $car = (array::filter($g, |$r: any| $r.mode = 'car')[0].v) ?? $all;
    RETURN { car: $car, foot: (array::filter($g, |$r: any| $r.mode = 'foot')[0].v) ?? $all,
             bike: (array::filter($g, |$r: any| $r.mode = 'bike')[0].v) ?? $car, steps_by_mode: $g };
} COMMENT "Her median straight-line speed (m/s) per mode over every stored step of min_m or more of the exports in scope ($s: a resolved fn::scope; every export when NONE); a mode with no steps falls back to car (bike) or all steps";

-- Options: from, to (UTC datetimes, default whole record), ratio (default 1.5), min_m (default 100), limit (default 2000).
DEFINE FUNCTION OVERWRITE fn::slow_steps($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_m = $o.min_m ?? 100;
    LET $sc = fn::scope($o); LET $xs = $sc.exports;
    LET $v = fn::step_speeds($min_m, object::extend($sc, $o ?? {}));
    LET $all = (SELECT count() AS n FROM fn::location_rows((SELECT VALUE id FROM track_step WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND t0 >= $from AND t0 < $to GROUP ALL)[0].n ?? 0;
    LET $rated = SELECT prev AS p0_record, cur AS p1_record, next.cur AS next_record, id, track, trip, mode, mode_source, t0, t1, m, s, p0, p1,
                        m / (IF mode = 'foot' THEN $v.foot ELSE IF mode = 'bike' THEN $v.bike ELSE $v.car END) AS expected_s
                 FROM fn::location_rows((SELECT VALUE id FROM track_step WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND t0 >= $from AND t0 < $to AND m >= $min_m AND s > 0 AND mode != NONE;
    LET $rated2 = SELECT *, s / expected_s AS ratio, s - expected_s AS excess_s FROM $rated;
    LET $flagged = SELECT * FROM $rated2 WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN fn::location_result(({
        ratio: $ratio, min_m: $min_m, from: $from, to: $to, speeds_mps: { car: $v.car, foot: $v.foot, bike: $v.bike },
        steps: $all, judged: array::len($rated2), jitter_steps: $all - array::len($rated2), flagged: array::len($flagged),
        over: { r125: array::len(array::filter($rated2, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated2, |$r: any| $r.ratio > 1.5)),
                r200: array::len(array::filter($rated2, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated2, |$r: any| $r.ratio > 3)) },
        rows: (SELECT id, track, trip, mode, mode_source, fn::et(t0) AS from_et, fn::et(t1) AS to_et, math::round(m) AS metres, s AS seconds,
                      math::round(expected_s) AS expected_s, math::fixed(ratio, 2) AS ratio, math::round(excess_s) AS excess_s, fn::hm(math::round(excess_s)) AS excess,
                      fn::location_spot(p0, p0_record, 'location', $o) AS from_spot, fn::location_spot(p1, p1_record, 'location', $o) AS to_spot
               FROM array::slice($flagged, 0, $o.limit ?? 2000))
    }), $o);
} COMMENT "GPS steps (stored, full resolution) of the exports in scope (export / person / format; every export when none) that took more than ratio (default 1.5) times the expected time at her whole-record median speed for the mode; steps under min_m (default 100 m) are jitter; worst excess first; counts over 125/150/200/300%";

-- Visit to visit: time from leaving one visit to arriving at the next, against the straight-line distance between the two
-- spots at her whole-record median car step speed. Options as fn::slow_steps; min_m default 200.
DEFINE FUNCTION OVERWRITE fn::slow_legs($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_m = $o.min_m ?? 200;
    LET $sc = fn::scope($o); LET $xs = $sc.exports;
    LET $v = $o.car_mps ?? fn::step_speeds(100, object::extend($sc, $o ?? {})).car;
    LET $legs = SELECT in.id AS before, out.id AS after, in.end AS left_at, out.start AS arrived_at, gap_s, distance_m,
                       in.address AS from_address, out.address AS to_address
                FROM fn::location_rows((SELECT VALUE id FROM followed_by WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND in.end >= $from AND in.end < $to AND distance_m >= $min_m AND gap_s > 0;
    LET $rated = SELECT *, distance_m / $v AS expected_s, gap_s / (distance_m / $v) AS ratio, gap_s - distance_m / $v AS excess_s FROM $legs;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN fn::location_result(({ ratio: $ratio, car_mps: $v, legs: array::len($rated), flagged: array::len($flagged),
             over: { r125: array::len(array::filter($rated, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($rated, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated, |$r: any| $r.ratio > 3)) },
             rows: (SELECT before, after, fn::et(left_at) AS left_et, fn::et(arrived_at) AS arrived_et, fn::hm(gap_s) AS took, fn::hm(math::round(expected_s)) AS expected,
                           math::fixed(ratio, 2) AS ratio, fn::hm(math::round(excess_s)) AS excess, math::round(excess_s) AS excess_s,
                           math::fixed(distance_m / 1609.344f, 1) AS miles, from_address, to_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) }), $o);
} COMMENT "Visit-to-visit legs of the exports in scope (export / person / format; every export when none) whose time between leaving and arriving is more than ratio (default 1.5) times the straight-line distance at her whole-record median car speed; legs under min_m (default 200 m) skipped; worst excess first";

-- Whole trips against the routed time Radar gave (route_estimate, keyed exactly as fn::route_orders sent them: start and
-- end 4-decimal keys, mode, Eastern hour of the start). Options: from, to, ratio (default 1.5), limit.
DEFINE FUNCTION OVERWRITE fn::slow_trips($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $xs = fn::scope($o).exports;
    LET $t0 = SELECT id, start, end, distance_m, start_address, end_address, fn::mode_class(mode) AS mode, from_point ?? from.point AS a, to_point ?? out.point AS b, fn::mode_rank(mode) AS rank
              FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND start >= $from AND start < $to AND (from_point ?? from.point) != NONE AND (to_point ?? out.point) != NONE AND (distance_m ?? 0) >= 200 ORDER BY rank, id;
    LET $trips = SELECT id, start, end, distance_m, start_address, end_address, mode,
                        type::record('route_estimate', [fn::key4(a), fn::key4(b), mode, time::hour(fn::local(start))]) AS route FROM $t0;
    LET $timed = SELECT *, duration::millis(end - start) / 1000f AS took_s, route.duration_s AS expected_s, route.distance_m AS route_m FROM $trips;
    LET $rated = SELECT *, took_s / expected_s AS ratio, took_s - expected_s AS excess_s FROM $timed WHERE expected_s > 0;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN fn::location_result(({ ratio: $ratio, trips: array::len($trips), judged: array::len($rated), no_route: array::len($trips) - array::len($rated), flagged: array::len($flagged),
             median_ratio: IF array::len($rated) > 0 THEN math::median($rated.ratio) ELSE NONE END,
             over: { r125: array::len(array::filter($rated, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($rated, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated, |$r: any| $r.ratio > 3)) },
             rows: (SELECT id AS trip, mode, fn::et(start) AS start_et, fn::et(end) AS end_et, fn::hm(math::round(took_s)) AS took, fn::hm(math::round(expected_s)) AS expected,
                           math::fixed(ratio, 2) AS ratio, fn::hm(math::round(excess_s)) AS excess, math::round(excess_s) AS excess_s,
                           math::fixed((distance_m ?? 0) / 1609.344f, 1) AS miles, math::fixed((route_m ?? 0) / 1609.344f, 1) AS route_miles, start_address, end_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) }), $o);
} COMMENT "Whole trips (200 m or more) of the exports in scope (export / person / format; every export when none) whose recorded duration is more than ratio (default 1.5) times the Radar routed duration for the same start, end, mode and Eastern hour; worst excess first; counts over 125/150/200/300%";

-- Repeated routes (owner 2026-11-11 17:06): a trip she makes often, judged against her OWN usual time for that route.
-- Route = mode + start address + end address (Radar label of the start and end spot; the spot key when there is no
-- label). Usual = her median time over every trip on the route in the whole record, so a flag never depends on the dates
-- asked for. Only routes with min_trips or more (default 5) are judged. Options: from, to, ratio (default 1.5),
-- min_trips, limit. Radar's ratio for the same trip is shown beside it, unchanged.
DEFINE FUNCTION OVERWRITE fn::slow_repeats($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5; LET $min_trips = $o.min_trips ?? 5; LET $xs = fn::scope($o).exports;
    LET $all = SELECT id, start, end, distance_m, fn::mode_class(mode) AS mode,
                      IF type::is_record(from) THEN from.labels.address ?? record::id(from) ELSE from.key END AS a0,
                      IF type::is_record(out) THEN out.labels.address ?? record::id(out) ELSE out.key END AS a1,
                      from.labels.address ?? from.labels.place_name AS a0_label, out.labels.address ?? out.labels.place_name AS a1_label,
                      duration::millis(end - start) / 1000f AS took_s, fn::mode_rank(mode) AS rank
               FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND from != NONE AND out != NONE AND (distance_m ?? 0) >= 200 ORDER BY rank, id;
    LET $routes = SELECT mode, a0, a1, count() AS n, math::median(took_s) AS usual_s FROM $all GROUP BY mode, a0, a1;
    LET $rep = SELECT * FROM $routes WHERE n >= $min_trips AND usual_s > 0;
    LET $m = object::from_entries(array::map($rep, |$r: any| [string::concat($r.mode, '|', $r.a0, '|', $r.a1), { n: $r.n, usual_s: $r.usual_s }]));
    LET $on = SELECT *, $m[string::concat(mode, '|', a0, '|', a1)] AS route FROM $all WHERE start >= $from AND start < $to;
    LET $rated = SELECT *, took_s / route.usual_s AS ratio, took_s - route.usual_s AS excess_s FROM $on WHERE route != NONE;
    LET $flagged = SELECT * FROM $rated WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN fn::location_result(({ ratio: $ratio, min_trips: $min_trips, routes: array::len($rep), trips_on_routes: array::len($rated), flagged: array::len($flagged),
             over: { r125: array::len(array::filter($rated, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($rated, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($rated, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($rated, |$r: any| $r.ratio > 3)) },
             rows: (SELECT id AS trip, mode, fn::et(start) AS start_et, fn::et(end) AS end_et, fn::hm(math::round(took_s)) AS took,
                           fn::hm(math::round(route.usual_s)) AS usual, route.n AS route_trips, math::fixed(ratio, 2) AS ratio,
                           fn::hm(math::round(excess_s)) AS excess, math::round(excess_s) AS excess_s,
                           math::fixed((distance_m ?? 0) / 1609.344f, 1) AS miles, a0_label ?? a0 AS from_address, a1_label ?? a1 AS to_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) }), $o);
} COMMENT "Trips on routes she repeats (min_trips or more, default 5; route = mode + start address + end address) that took more than ratio (default 1.5) times her own median time for that route over the whole record of the exports in scope (export / person / format; every export when none); worst excess first";

-- Point to point INSIDE a trip (owner 17:39: the haversine point-to-point check is the unclassified-stop detector).
-- The chain is the trip's own start point at its start time, every GPS fix inside the trip span (any path), and the trip's
-- end point at its end time; each consecutive pair is judged. Why: the flagged May 2024 trips have no fixes for most of
-- their span (05-07/08: none in 16h 35m), so per-path steps cannot see the hidden time; the start -> first fix pair can.
-- Expected time for a pair = the larger of (haversine metres / her whole-record median speed for the trip's mode) and her
-- recording cadence (median seconds between consecutive fixes, whole record, 240 s on 2026-11-11), because no pair can
-- be expected to be shorter than the recorder's interval. A pair at the same spot for hours scores hours / 4 min.
-- Fixes are read by record-id range (a WHERE on a parameter inside a function does not use an index on 4.0.1).
DEFINE FUNCTION OVERWRITE fn::trip_chain($trip: record, $start: datetime, $end: datetime, $a: geometry<point>, $b: geometry<point>, $o: option<object>) {
    LET $x = record::id($trip)[0];
    LET $fx = SELECT id, time, point FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $start]..=[$x, $end, 2147483647, 2147483647]), $o) ORDER BY time;
    RETURN array::concat(array::concat([{ id: 'start', time: $start, point: $a }], $fx), [{ id: 'end', time: $end, point: $b }]);
} COMMENT "A trip's point chain: its start point, every GPS fix of the trip's own export (the sha in the trip id) inside its span in time order, its end point";

-- Options: from, to (trip start, UTC), ratio (default 1.5), limit, trip (one trip id: judge only that trip).
DEFINE FUNCTION OVERWRITE fn::slow_trip_points($o: option<object>) {
    LET $from = <datetime> ($o.from ?? d'2000-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'2100-01-01T00:00:00Z');
    LET $ratio = $o.ratio ?? 1.5;
    LET $sc = fn::scope($o); LET $xs = $sc.exports;
    LET $v = fn::step_speeds(100, object::extend($sc, $o ?? {}));
    LET $cad = (SELECT VALUE math::median(s) FROM fn::location_rows((SELECT VALUE id FROM track_step WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND s > 0 GROUP ALL)[0] ?? 240f;
    LET $all = SELECT id, start, end, fn::mode_class(mode) AS mode, from_point ?? from.point AS a, to_point ?? out.point AS b,
                      from.labels.address AS from_address, out.labels.address AS to_address, fn::mode_rank(mode) AS rank
               FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND start >= $from AND start < $to AND (from_point ?? from.point) != NONE AND (to_point ?? out.point) != NONE ORDER BY rank, id;
    LET $trips = IF $o.trip != NONE THEN array::filter($all, |$t: any| $t.id = $o.trip) ELSE $all END;
    LET $pairs = array::flatten(array::map($trips, |$t: any| {
        LET $sp = IF $t.mode = 'foot' THEN $v.foot ELSE IF $t.mode = 'bike' THEN $v.bike ELSE $v.car END;
        LET $ch = fn::trip_chain($t.id, $t.start, $t.end, $t.a, $t.b, $o);
        RETURN array::map(array::windows($ch, 2), |$w: any| {
            LET $m = geo::distance($w[0].point, $w[1].point);
            LET $s = duration::millis($w[1].time - $w[0].time) / 1000f;
            LET $e = math::max([$m / $sp, $cad]);
            RETURN { trip: $t.id, mode: $t.mode, fixes: array::len($ch) - 2, t0: $w[0].time, t1: $w[1].time,
                     kind: string::concat(IF $w[0].id = 'start' THEN 'start' ELSE 'fix' END, ' -> ', IF $w[1].id = 'end' THEN 'end' ELSE 'fix' END),
                     p0_record: IF $w[0].id IN ['start','end'] THEN $t.id ELSE $w[0].id END, p1_record: IF $w[1].id IN ['start','end'] THEN $t.id ELSE $w[1].id END,
                     p0_role: IF $w[0].id = 'start' THEN 'start' ELSE IF $w[0].id = 'end' THEN 'end' ELSE 'location' END,
                     p1_role: IF $w[1].id = 'start' THEN 'start' ELSE IF $w[1].id = 'end' THEN 'end' ELSE 'location' END,
                     p0: $w[0].point, p1: $w[1].point, m: $m, s: $s, expected_s: $e, ratio: $s / $e, excess_s: $s - $e,
                     from_address: $t.from_address, to_address: $t.to_address };
        });
    }));
    LET $flagged = SELECT * FROM $pairs WHERE ratio > $ratio ORDER BY excess_s DESC;
    RETURN fn::location_result(({ ratio: $ratio, cadence_s: $cad, speeds_mps: { car: $v.car, foot: $v.foot, bike: $v.bike }, trips: array::len($trips),
             trips_without_fixes: array::len(array::distinct(array::filter($pairs, |$p: any| $p.fixes = 0).trip)),
             pairs: array::len($pairs), flagged: array::len($flagged),
             over: { r125: array::len(array::filter($pairs, |$r: any| $r.ratio > 1.25)), r150: array::len(array::filter($pairs, |$r: any| $r.ratio > 1.5)),
                     r200: array::len(array::filter($pairs, |$r: any| $r.ratio > 2)), r300: array::len(array::filter($pairs, |$r: any| $r.ratio > 3)) },
             rows: (SELECT trip, mode, kind, fixes, fn::et(t0) AS from_et, fn::et(t1) AS to_et, math::round(m) AS metres, fn::hm(math::round(s)) AS took,
                           fn::hm(math::round(expected_s)) AS expected, math::fixed(ratio, 2) AS ratio, fn::hm(math::round(excess_s)) AS excess,
                           math::round(excess_s) AS excess_s, fn::location_spot(p0, p0_record, p0_role, $o) AS from_spot, fn::location_spot(p1, p1_record, p1_role, $o) AS to_spot, from_address, to_address
                    FROM array::slice($flagged, 0, $o.limit ?? 2000)) }), $o);
} COMMENT "Unclassified stops inside the trips of the exports in scope (export / person / format; every export when none): each consecutive pair of the trip's start point, its GPS fixes and its end point, flagged when it took more than ratio (default 1.5) times the larger of haversine metres at her median speed for the mode and her recording cadence; worst excess first";
