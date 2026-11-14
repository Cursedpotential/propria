-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): the reads behind the report templates that had none (reports design, phases 1 to 3b).
-- Each is one read-only function over a date window; a report section is "this function, shown this way". None changes a
-- record. Every threshold is an option with its default stated in the COMMENT, and is echoed in the result.
-- Byline: Claude Code · Fable 5.2 · 2026-11-12; Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
-- (export / person / format in the options; every export when none), never $subject. Owner 2026-11-12 16:11: "Start this" (behaviour measures, silence analysis,
-- place dossier, proximity, period comparison, data quality, court).
-- Design and sources: docs/design/2026-11-11-reports-and-analysis.md (C2 silences, C3 behaviour measures, D data quality).
-- Looked up: functions/geo (geo::distance in metres), functions/math (sqrt, pow, mean), functions/array (group, distinct,
-- map, filter), functions/type (type::point). 4.0.1 notes kept from 006: a parameter inside a GROUP BY aggregate evaluates
-- to nothing, so scalars are computed in a first SELECT and grouped in a second.

-- The window of an options object: from (inclusive) and to (exclusive), open-ended when not given.
DEFINE FUNCTION OVERWRITE fn::win($o: option<object>) {
    RETURN fn::location_result(({ f: $o.from ?? d'1970-01-01T00:00:00Z', t: $o.to ?? d'2100-01-01T00:00:00Z' }), $o);
} COMMENT 'The date window of an options object as { f, t }: from inclusive, to exclusive, open-ended when missing';

-- ---------------------------------------------------------------- silences
DEFINE FUNCTION OVERWRITE fn::night_silences($o: option<object>) {
    LET $w = fn::win($o); LET $min_s = ($o.min_hours ?? 3) * 3600; LET $r = fn::rules(NONE); LET $xs = fn::scope($o).exports;
    LET $rows = SELECT in.end AS a, out.start AS b, gap_s, distance_m, same_place,
                       in.address AS before_address, in.place_name AS before_place, in.semantic AS before_type, in.map_link AS before_map_link,
                       out.address AS after_address, out.place_name AS after_place, out.semantic AS after_type, out.map_link AS after_map_link
                FROM fn::location_rows((SELECT VALUE id FROM followed_by WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND gap_s >= $min_s AND in.end >= $w.f AND in.end < $w.t;
    LET $n = SELECT *, fn::overlap_s(fn::lsec(fn::local(a)), fn::lsec(fn::local(b)), $r.night_from, $r.night_to) AS night_s FROM $rows;
    LET $hit = SELECT * FROM $n WHERE night_s >= $min_s;
    RETURN fn::location_result(({ min_hours: $o.min_hours ?? 3, night_from: $r.night_from, night_to: $r.night_to, silences: array::len($hit),
             rows: (SELECT fn::et(a) AS silent_from_et, fn::et(b) AS silent_to_et, fn::hm(gap_s) AS gap_hm, fn::hm(<int> night_s) AS night_hm,
                           math::fixed(distance_m / 1609.344f, 1) AS moved_mi, same_place, before_address, before_place, before_type,
                           after_address, after_place, after_type, before_map_link, after_map_link, gap_s
                    FROM $hit ORDER BY gap_s DESC LIMIT $o.limit ?? 1000),
             by_month: (SELECT time::format(fn::local(a), '%Y-%m') AS month, count() AS silences, math::max(gap_s) AS longest_s FROM $hit GROUP BY month ORDER BY month) }), $o);
} COMMENT 'Silences between one top-level visit and the next with at least min_hours (default 3) of the silence inside the night window (the overnight_window rule, 22:00 to 07:00 Eastern): when it began and ended, how much of it was night, the place before and after, miles between them; longest first, and counts per month';

DEFINE FUNCTION OVERWRITE fn::could_reach($o: option<object>) {
    LET $w = fn::win($o); LET $min_s = ($o.min_hours ?? 1) * 3600; LET $mph = $o.speed_mph ?? 40; LET $detour = $o.detour ?? 1.3; LET $xs = fn::scope($o).exports;
    LET $rows = SELECT in.end AS a, out.start AS b, gap_s, distance_m,
                       in.address AS before_address, in.place_name AS before_place, in.map_link AS before_map_link,
                       out.address AS after_address, out.place_name AS after_place, out.map_link AS after_map_link
                FROM fn::location_rows((SELECT VALUE id FROM followed_by WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND same_place = false AND gap_s >= $min_s AND in.end >= $w.f AND in.end < $w.t;
    LET $d = SELECT *, <int> math::round(distance_m * $detour / ($mph * 0.44704)) AS drive_s FROM $rows;
    RETURN fn::location_result(({ min_hours: $o.min_hours ?? 1, speed_mph: $mph, detour: $detour, silences: array::len($d),
             rows: (SELECT fn::et(a) AS silent_from_et, fn::et(b) AS silent_to_et, fn::hm(gap_s) AS gap_hm, math::fixed(distance_m / 1609.344f, 1) AS straight_mi,
                           fn::hm(drive_s) AS drive_hm, fn::hm(math::max([0, gap_s - drive_s])) AS left_over_hm, gap_s - drive_s AS left_over_s,
                           before_address, before_place, after_address, after_place, before_map_link, after_map_link
                    FROM $d ORDER BY left_over_s LIMIT $o.limit ?? 1000) }), $o);
} COMMENT 'For each silence of at least min_hours (default 1) that ends at a different place: the straight-line miles between the two places, the drive time that distance needs (straight line times detour, default 1.3, at speed_mph, default 40; no routing call), and the time left over after the drive; least time left over first. A negative left_over_s means the move does not fit the silence at that speed';

DEFINE FUNCTION OVERWRITE fn::unusual_silences($o: option<object>) {
    LET $w = fn::win($o); LET $min_s = ($o.min_hours ?? 6) * 3600; LET $xs = fn::scope($o).exports;
    -- Her usual recording pattern over the whole record: visits that began in each weekday and hour.
    LET $starts = SELECT derived.local_weekday AS weekday, derived.local_hour AS hour FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0;
    LET $cells = SELECT weekday, hour, count() AS visits FROM $starts GROUP BY weekday, hour;
    LET $usual = math::mean($cells.visits);
    LET $gaps = SELECT in.end AS a, out.start AS b, gap_s, distance_m, same_place, time::format(fn::local(in.end), '%A') AS weekday, time::hour(fn::local(in.end)) AS hour,
                       in.address AS before_address, in.place_name AS before_place, out.address AS after_address, out.place_name AS after_place,
                       in.map_link AS before_map_link, out.map_link AS after_map_link
                FROM fn::location_rows((SELECT VALUE id FROM followed_by WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND gap_s >= $min_s AND in.end >= $w.f AND in.end < $w.t;
    LET $j = SELECT *, (SELECT VALUE visits FROM $cells WHERE weekday = $parent.weekday AND hour = $parent.hour)[0] ?? 0 AS usual_visits FROM $gaps;
    LET $hit = SELECT * FROM $j WHERE usual_visits >= $usual;
    RETURN fn::location_result(({ min_hours: $o.min_hours ?? 6, usual_visits_per_cell: math::fixed($usual, 1), silences: array::len($hit),
             rows: (SELECT fn::et(a) AS silent_from_et, fn::et(b) AS silent_to_et, weekday, hour, usual_visits, fn::hm(gap_s) AS gap_hm,
                           math::fixed(distance_m / 1609.344f, 1) AS moved_mi, same_place, before_address, before_place, after_address, after_place,
                           before_map_link, after_map_link, gap_s
                    FROM $hit ORDER BY usual_visits DESC, gap_s DESC LIMIT $o.limit ?? 1000),
             pattern: (SELECT weekday, hour, visits FROM $cells ORDER BY visits DESC LIMIT 168) }), $o);
} COMMENT 'Silences of at least min_hours (default 6) that began at a weekday and hour when she normally records: the usual pattern is the number of visits that began in each weekday-and-hour cell over the whole record, and a cell counts as usual when it holds at least the mean of all cells. Rows carry the cell and its count; the pattern itself is returned too';

-- ---------------------------------------------------------------- behaviour measures
DEFINE FUNCTION OVERWRITE fn::gyration_mi($pts: option<array>) {
    LET $p = array::filter($pts ?? [], |$x: any| $x != NONE);
    IF array::len($p) = 0 { RETURN NONE; };
    LET $c = type::point([math::mean(array::map($p, |$x: any| $x.coordinates[0])), math::mean(array::map($p, |$x: any| $x.coordinates[1]))]);
    RETURN math::fixed(math::sqrt(math::mean(array::map($p, |$x: any| math::pow(geo::distance($x, $c), 2)))) / 1609.344f, 2);
} COMMENT 'Radius of gyration in miles of a set of points: the root mean square distance from their centre (Oliveira et al. 2016). NONE for no points; 0 for one place';

DEFINE FUNCTION OVERWRITE fn::daily_measures($o: option<object>) {
    LET $w = fn::win($o); LET $r = fn::rules(NONE); LET $xs = fn::scope($o).exports;
    LET $v = SELECT <string> id AS vid, derived.local_date AS day, derived.local_weekday AS weekday, out AS loc, point ?? out.point AS p, duration_s,
                    IF effective_location.using_verified = true THEN (IF derived.at_home = true THEN duration_s ELSE 0 END) ELSE (IF semantic IN ['HOME', 'INFERRED_HOME'] THEN duration_s ELSE 0 END) END AS home_s,
                    derived.local_hour >= 22 OR derived.local_hour < 7 AS at_night
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $w.f AND start < $w.t;
    -- array::group keeps one of each value, so each visit's point is collected as a [visit, point] pair: a place visited
    -- twice in a day counts twice in the radius.
    LET $g = SELECT day, array::first(array::group([weekday])) AS weekday, count() AS visits, array::len(array::distinct(array::group([loc]))) AS places,
                    math::sum(duration_s) AS at_places_s, math::sum(home_s) AS home_s, array::group([[vid, p]]) AS pts,
                    array::group(IF at_night THEN [[vid, p]] ELSE [] END) AS night_pts
             FROM $v GROUP BY day;
    LET $t = SELECT date AS day, count() AS trips, math::sum(distance_m ?? 0) AS trip_m, math::sum(duration_s) AS trip_s
             FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND start >= $w.f AND start < $w.t GROUP BY day;
    LET $rows = SELECT day, weekday, visits, places, math::fixed(at_places_s / 3600f, 1) AS hours_at_places, math::fixed(home_s / 3600f, 1) AS hours_at_home,
                       (SELECT VALUE trips FROM $t WHERE day = $parent.day)[0] ?? 0 AS trips,
                       math::fixed(((SELECT VALUE trip_m FROM $t WHERE day = $parent.day)[0] ?? 0) / 1609.344f, 1) AS trip_miles,
                       fn::gyration_mi(array::map(pts, |$e: any| $e[1])) AS radius_mi, fn::gyration_mi(array::map(night_pts, |$e: any| $e[1])) AS night_radius_mi
                FROM $g ORDER BY day;
    RETURN fn::location_result(({ days: array::len($rows),
             mean: { visits: math::fixed(math::mean($rows.visits), 1), places: math::fixed(math::mean($rows.places), 1), hours_at_home: math::fixed(math::mean($rows.hours_at_home), 1),
                     trip_miles: math::fixed(math::mean($rows.trip_miles), 1), radius_mi: math::fixed(math::mean(array::filter($rows.radius_mi, |$x: any| $x != NONE)), 2) },
             rows: $rows }), $o);
} COMMENT 'The standard daily mobility measures, one row per Eastern day with a visit: visits, unique places, hours recorded at places, hours at places Google labels home, trips and trip miles, radius of gyration of the day (miles) and of the visits that began at night (22:00 to 07:00); plus the means over the window';

DEFINE FUNCTION OVERWRITE fn::near_home_base($p: option<geometry<point>>, $s: option<object>) {
    IF $p = NONE { RETURN false; };
    LET $rad = fn::place_radius_m();
    LET $people = ($s ?? fn::scope(NONE)).people;
    RETURN array::len((SELECT VALUE id FROM lived_at WHERE in INSIDE $people AND geo::distance(out.point, $p) <= $rad)) > 0;
} COMMENT 'True when a point lies within the place radius (the noise_stay_radius_m rule) of any entered home base of the people in scope ($s: a resolved fn::scope; everyone when NONE)';

DEFINE FUNCTION OVERWRITE fn::anchor_places($o: option<object>) {
    LET $w = fn::win($o); LET $min = $o.min_days ?? 3; LET $r = fn::rules(NONE); LET $sc = fn::scope($o); LET $xs = $sc.exports;
    LET $v = SELECT IF type::is_record(out) THEN out.labels.address ?? out.labels.place_name ?? out.key ELSE out.key END AS place, <string> semantic AS label, start, derived.local_weekday AS weekday, out AS loc,
                    fn::overlap_s(fn::lsec(fn::local(start)), fn::lsec(fn::local(end)), $r.present_hour, $r.present_hour + 1) > 0 AS at_night,
                    fn::overlap_s(fn::lsec(fn::local(start)), fn::lsec(fn::local(end)), 12, 13) > 0 AS at_midday
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $w.f AND start < $w.t;
    LET $night = SELECT place, count() AS nights, array::distinct(array::group([label])) AS google_labels, time::min(start) AS first, time::max(start) AS last,
                        array::first(array::group([loc])) AS loc FROM (SELECT * FROM $v WHERE at_night) GROUP BY place;
    LET $day = SELECT place, count() AS days, array::distinct(array::group([label])) AS google_labels, time::min(start) AS first, time::max(start) AS last,
                      array::first(array::group([loc])) AS loc FROM (SELECT * FROM $v WHERE at_midday AND weekday NOT IN ['Saturday', 'Sunday']) GROUP BY place;
    RETURN fn::location_result(({ present_hour: $r.present_hour, min_days: $min,
             night_places: (SELECT IF type::is_record(loc) THEN place ELSE loc.labels.address ?? loc.labels.place_name END AS place, nights, google_labels, fn::near_home_base(loc.point, $sc) AS is_home_base, fn::et(first) AS first_et, fn::et(last) AS last_et, fn::map_link(loc.point) AS map_link
                            FROM $night WHERE nights >= $min ORDER BY nights DESC),
             weekday_midday_places: (SELECT IF type::is_record(loc) THEN place ELSE loc.labels.address ?? loc.labels.place_name END AS place, days, google_labels, fn::near_home_base(loc.point, $sc) AS is_home_base, fn::et(first) AS first_et, fn::et(last) AS last_et, fn::map_link(loc.point) AS map_link
                                     FROM $day WHERE days >= $min ORDER BY days DESC) }), $o);
} COMMENT 'Home and anchor places computed from the visits, not from labels: each place where a visit covers the overnight_present_hour (03:00 Eastern) on at least min_days nights (default 3), and each place where a Monday-to-Friday visit covers 12:00 to 13:00, with the Google labels those visits carry and whether the place lies within the place radius of an entered home base';

-- ---------------------------------------------------------------- data quality
DEFINE FUNCTION OVERWRITE fn::coverage($o: option<object>) {
    LET $w = fn::win($o); LET $xs = fn::scope($o).exports;
    LET $p = array::flatten(array::map($xs, |$x: string| (SELECT time::format(fn::local(time), '%Y-%m-%d') AS day, time FROM fn::location_rows((SELECT VALUE id FROM track_point:[$x, $w.f]..[$x, $w.t]), $o) WHERE time >= $w.f AND time < $w.t)));
    LET $pd = SELECT day, count() AS points, time::min(time) AS first, time::max(time) AS last FROM $p GROUP BY day;
    LET $v = SELECT derived.local_date AS day, duration_s FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $w.f AND start < $w.t;
    LET $vd = SELECT day, count() AS visits, math::sum(duration_s) AS visit_s FROM $v GROUP BY day;
    LET $days = array::sort(array::distinct(array::concat($pd.day, $vd.day)));
    LET $rows = array::map($days, |$d: any| {
        LET $vr = (SELECT * FROM $vd WHERE day = $d)[0]; LET $pr = (SELECT * FROM $pd WHERE day = $d)[0];
        RETURN { day: $d, visits: $vr.visits ?? 0, hours_at_visits: math::fixed(($vr.visit_s ?? 0) / 3600f, 1), gps_points: $pr.points ?? 0,
                 first_fix_et: IF $pr = NONE THEN NONE ELSE fn::et($pr.first) END, last_fix_et: IF $pr = NONE THEN NONE ELSE fn::et($pr.last) END };
    });
    LET $first = array::first($days); LET $last = array::last($days);
    LET $span = IF $first = NONE THEN 0 ELSE duration::days(<datetime> string::concat($last, 'T00:00:00Z') - <datetime> string::concat($first, 'T00:00:00Z')) + 1 END;
    RETURN fn::location_result(({ first_day: $first, last_day: $last, days_in_span: $span, days_with_data: array::len($days), days_with_none: $span - array::len($days),
             days_with_visits: array::len($vd), days_with_gps_points: array::len($pd),
             by_month: (SELECT month, count() AS days_with_data, math::sum(visits) AS visits, math::sum(gps_points) AS gps_points
                        FROM (SELECT string::slice(day, 0, 7) AS month, visits, gps_points FROM $rows) GROUP BY month ORDER BY month),
             rows: $rows }), $o);
} COMMENT 'Coverage of the record per Eastern day in the window: visits, hours at visits, GPS points, first and last GPS fix; with the days in the span, the days that have any data and the days with none, and totals per month. A day with no row has no visit and no GPS point';

DEFINE FUNCTION OVERWRITE fn::band($p: option<number>) {
    RETURN IF $p = NONE THEN 'not given' ELSE IF $p < 0.3 THEN 'under 0.3' ELSE IF $p < 0.6 THEN '0.3 to 0.6' ELSE IF $p < 0.8 THEN '0.6 to 0.8' ELSE '0.8 and over' END;
} COMMENT 'A probability as one of five bands: not given, under 0.3, 0.3 to 0.6, 0.6 to 0.8, 0.8 and over';

DEFINE FUNCTION OVERWRITE fn::source_confidence($o: option<object>) {
    LET $w = fn::win($o); LET $low = $o.low ?? 0.5; LET $xs = fn::scope($o).exports;
    LET $v = SELECT probability, place_probability, start, address, place_name, <string> semantic AS label, map_link,
                    fn::band(probability) AS visit_band,
                    fn::band(place_probability) AS place_band
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $w.f AND start < $w.t;
    LET $t = SELECT <string> mode AS mode, probability,
                    fn::band(probability) AS band
             FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND start >= $w.f AND start < $w.t;
    RETURN fn::location_result(({ low: $low, visits: array::len($v), trips: array::len($t),
             visit_probability: (SELECT visit_band AS band, count() AS visits FROM $v GROUP BY band ORDER BY band),
             place_probability: (SELECT place_band AS band, count() AS visits FROM $v GROUP BY band ORDER BY band),
             activity_type_probability: (SELECT mode, band, count() AS trips FROM $t GROUP BY mode, band ORDER BY mode, band),
             lowest_visits: (SELECT fn::et(start) AS start_et, probability AS visit_probability, place_probability, label, address, place_name, map_link
                             FROM $v WHERE probability != NONE AND probability < $low ORDER BY visit_probability LIMIT $o.limit ?? 500) }), $o);
} COMMENT 'Google’s own confidence in its records, for the window: visits by visit-probability band and by place-probability band, trips by activity type and probability band, and the visits whose visit probability is under low (default 0.5), lowest first. These are the source file’s numbers, shown as given';

DEFINE FUNCTION OVERWRITE fn::method_rules() {
    RETURN { rules: (SELECT record::id(id) AS rule, `value` FROM rule ORDER BY rule), night_rules: fn::rules(NONE) };
} COMMENT 'Every saved analysis rule and its value (the thresholds the detectors and night labels read), and the night-label rules as one object: the method appendix of a report';
