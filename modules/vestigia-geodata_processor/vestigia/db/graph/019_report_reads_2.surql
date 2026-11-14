-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): more reads behind the report templates (reports design, phase 3b and data quality).
-- Read-only; every threshold is an option with its default in the COMMENT and echoed in the result.
-- Byline: Claude Code · Fable 5.2 · 2026-11-12; Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
-- (export / person / format in the options; every export when none), never $subject. Owner 2026-11-12 16:11: "Start this".
-- Sources named in the design (docs/design/2026-11-11-reports-and-analysis.md, C3): Song et al. 2010 and Qin et al. 2012
-- (location entropy and predictability), Wen et al. 2024 (transitions she rarely makes).
-- Looked up: functions/math (log2, mean, stddev, abs), functions/array (group, map, sort), functions/geo (distance).

-- ---------------------------------------------------------------- predictability
DEFINE FUNCTION OVERWRITE fn::entropy_bits($counts: option<array>) {
    LET $n = array::filter($counts ?? [], |$x: any| $x != NONE AND $x > 0);
    LET $total = math::sum($n);
    IF $total = 0 { RETURN NONE; };
    RETURN math::fixed(0f - math::sum(array::map($n, |$x: any| ($x / <float> $total) * math::log2($x / <float> $total))), 3);
} COMMENT 'Shannon entropy in bits of a list of counts: 0 when everything is one place, log2(k) when k places are visited equally';

DEFINE FUNCTION OVERWRITE fn::predictability($o: option<object>) {
    LET $w = fn::win($o); LET $by = IF $o.by = 'month' THEN 'month' ELSE 'week' END; LET $xs = fn::scope($o).exports;
    LET $v = SELECT IF $by = 'month' THEN derived.local_month ELSE derived.local_week END AS period, IF type::is_record(out) THEN out.labels.address ?? out.labels.place_name ?? out.key ELSE out.key END AS place
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $w.f AND start < $w.t;
    LET $c = SELECT period, place, count() AS n FROM $v GROUP BY period, place;
    LET $g = SELECT period, math::sum(n) AS visits, count() AS places, array::group([[place, n]]) AS pairs, math::max(n) AS top_n FROM $c GROUP BY period;
    -- array::group keeps one of each value, so the counts are collected as [place, count] pairs and read back out.
    LET $h = SELECT *, fn::entropy_bits(array::map(pairs, |$e: any| $e[1])) AS entropy_bits FROM $g;
    LET $rows = SELECT period, visits, places, entropy_bits,
                       IF places > 1 THEN math::fixed(entropy_bits / math::log2(places), 2) ELSE 0 END AS evenness,
                       fn::pct(top_n, visits) AS top_place_pct
                FROM $h ORDER BY period;
    RETURN fn::location_result(({ by: $by, periods: array::len($rows), mean_entropy_bits: math::fixed(math::mean($rows.entropy_bits), 3), sd_entropy_bits: math::fixed(math::stddev($rows.entropy_bits), 3), rows: $rows }), $o);
} COMMENT 'How regular her movement is, per Eastern week (or per month with by: month): visits, unique places, the location entropy in bits over the places visited (higher means time spread over more places), evenness (entropy as a share of its maximum for that many places) and the share of visits at the top place. A rise in entropy means the routine changed';

-- ---------------------------------------------------------------- unusual days
DEFINE FUNCTION OVERWRITE fn::unusual_days($o: option<object>) {
    LET $d = fn::daily_measures($o).rows;
    LET $base = SELECT weekday, count() AS days, math::mean(visits) AS m_visits, math::stddev(visits) AS s_visits, math::mean(places) AS m_places, math::stddev(places) AS s_places,
                       math::mean(trip_miles) AS m_miles, math::stddev(trip_miles) AS s_miles, math::mean(hours_at_home) AS m_home, math::stddev(hours_at_home) AS s_home,
                       math::mean(radius_mi) AS m_radius, math::stddev(radius_mi) AS s_radius
                FROM $d GROUP BY weekday;
    LET $z = array::map($d, |$r: any| {
        LET $b = (SELECT * FROM $base WHERE weekday = $r.weekday)[0];
        LET $zs = { visits: IF $b.s_visits > 0 THEN ($r.visits - $b.m_visits) / $b.s_visits ELSE 0 END, places: IF $b.s_places > 0 THEN ($r.places - $b.m_places) / $b.s_places ELSE 0 END,
                    trip_miles: IF $b.s_miles > 0 THEN ($r.trip_miles - $b.m_miles) / $b.s_miles ELSE 0 END,
                    hours_at_home: IF $b.s_home > 0 THEN ($r.hours_at_home - $b.m_home) / $b.s_home ELSE 0 END,
                    radius_mi: IF $b.s_radius > 0 AND $r.radius_mi != NONE THEN ($r.radius_mi - $b.m_radius) / $b.s_radius ELSE 0 END };
        LET $abs = array::map(object::entries($zs), |$e: any| [math::abs($e[1]), $e[0], $e[1]]);
        LET $top = array::sort($abs, false)[0];
        RETURN { day: $r.day, weekday: $r.weekday, score: math::fixed(math::sum(array::map($abs, |$e: any| $e[0])), 2), stands_out: $top[1],
                 stands_out_z: math::fixed($top[2], 2), visits: $r.visits, places: $r.places, trip_miles: $r.trip_miles, hours_at_home: $r.hours_at_home, radius_mi: $r.radius_mi,
                 usual_visits: math::fixed($b.m_visits, 1), usual_places: math::fixed($b.m_places, 1), usual_trip_miles: math::fixed($b.m_miles, 1), usual_hours_at_home: math::fixed($b.m_home, 1) };
    });
    RETURN fn::location_result(({ days: array::len($z), weekday_baseline: (SELECT weekday, days, math::fixed(m_visits, 1) AS visits, math::fixed(m_places, 1) AS places, math::fixed(m_miles, 1) AS trip_miles,
                                                     math::fixed(m_home, 1) AS hours_at_home, math::fixed(m_radius, 2) AS radius_mi FROM $base ORDER BY days DESC),
             rows: (SELECT * FROM $z ORDER BY score DESC LIMIT $o.limit ?? 200) }), $o);
} COMMENT 'Days that differ most from her usual day of that weekday, within the window: for each day, how many standard deviations its visits, unique places, trip miles, hours at home and radius of gyration sit from the mean of the same weekday; the score is the sum of those distances and stands_out names the largest one. Highest score first (limit default 200), with the weekday baselines used';

-- ---------------------------------------------------------------- transitions
DEFINE FUNCTION OVERWRITE fn::rare_transitions($o: option<object>) {
    LET $w = fn::win($o); LET $min_from = $o.min_from ?? 10; LET $max_n = $o.max_times ?? 1; LET $xs = fn::scope($o).exports;
    LET $f = SELECT IF type::is_record(in.out) THEN in.address ?? in.place_name ?? <string> in.out ELSE in.out.key END AS from_key,
                    IF type::is_record(out.out) THEN out.address ?? out.place_name ?? <string> out.out ELSE out.out.key END AS to_key, in.address ?? in.place_name ?? <string> in.out AS from_place_label, out.address ?? out.place_name ?? <string> out.out AS to_place_label, out.start AS at, out.map_link AS to_map_link
             FROM fn::location_rows((SELECT VALUE id FROM followed_by WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND same_place = false AND in.end >= $w.f AND in.end < $w.t;
    LET $grouped = SELECT from_key, to_key, array::group([from_place_label]) AS from_labels, array::group([to_place_label]) AS to_labels, count() AS times, time::min(at) AS first, time::max(at) AS last, array::first(array::group([to_map_link])) AS to_map_link FROM $f GROUP BY from_key, to_key;
    LET $pairs = SELECT *, array::first(from_labels) AS from_place, array::first(to_labels) AS to_place OMIT from_labels, to_labels FROM $grouped;
    LET $from = SELECT from_key, math::sum(times) AS departures, count() AS destinations FROM $pairs GROUP BY from_key;
    LET $j = SELECT *, (SELECT VALUE departures FROM $from WHERE from_key = $parent.from_key)[0] ?? 0 AS departures FROM $pairs WHERE times <= $max_n;
    RETURN fn::location_result(({ min_from: $min_from, max_times: $max_n, transitions: array::len($pairs),
             usual: (SELECT from_place, to_place, times, fn::et(first) AS first_et, fn::et(last) AS last_et FROM $pairs ORDER BY times DESC LIMIT 50),
             rows: (SELECT fn::et(first) AS at_et, time::format(fn::local(first), '%A') AS weekday, time::hour(fn::local(first)) AS hour, from_place, to_place, times, departures,
                           fn::pct(times, departures) AS share_pct, to_map_link
                    FROM $j WHERE departures >= $min_from ORDER BY departures DESC, at_et LIMIT $o.limit ?? 1000) }), $o);
} COMMENT 'Moves from one place to the next that she rarely makes: every place-to-place move in the window is counted, and a move is listed when it happened at most max_times (default 1) from a place she left at least min_from times (default 10). Rows give when it happened, the two places and how many times she left the first; the 50 most usual moves are returned for comparison';

-- ---------------------------------------------------------------- trip distance mismatches
DEFINE FUNCTION OVERWRITE fn::distance_mismatch($o: option<object>) {
    LET $w = fn::win($o); LET $factor = $o.factor ?? 5; LET $min_m = $o.min_m ?? 500; LET $xs = fn::scope($o).exports;
    LET $t = SELECT start, end, <string> mode AS mode, distance_m, duration_s, geo::distance(from_point, to_point) AS straight_m,
                    start_address AS from_address, to_point, from_point
             FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o)
             WHERE record::id(id)[0] INSIDE $xs AND start >= $w.f AND start < $w.t AND distance_m != NONE AND from_point != NONE AND to_point != NONE;
    LET $bad = SELECT *, IF distance_m < straight_m * 0.9 THEN 'shorter than the straight line' ELSE 'much longer than the straight line' END AS why
               FROM $t WHERE straight_m >= $min_m AND (distance_m < straight_m * 0.9 OR distance_m > straight_m * $factor);
    RETURN fn::location_result(({ factor: $factor, min_m: $min_m, trips_checked: array::len($t), mismatches: array::len($bad),
             rows: (SELECT fn::et(start) AS start_et, fn::et(end) AS end_et, mode, why, math::fixed(distance_m / 1609.344f, 1) AS recorded_mi, math::fixed(straight_m / 1609.344f, 1) AS straight_mi,
                           math::fixed(distance_m / straight_m, 1) AS ratio, fn::hm(duration_s) AS duration_hm, from_address, fn::map_link(from_point) AS from_map_link, fn::map_link(to_point) AS to_map_link
                    FROM $bad ORDER BY start_et LIMIT $o.limit ?? 1000) }), $o);
} COMMENT 'Trips whose recorded distance disagrees with their two ends: the straight line between the start and end points against the distance Google recorded. Listed when the ends are at least min_m apart (default 500) and the recorded distance is under 90% of the straight line (not possible) or more than factor times it (default 5)';
