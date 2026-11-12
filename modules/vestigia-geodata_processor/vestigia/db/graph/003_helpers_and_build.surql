-- Timeline graph, fresh build: helper functions and the derived-value builders. NS analysis, DB geo2. Needs 001, 002 and the loader.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10
-- Ported from the old geo database functions (fn::geo_local, geo_et, geo_hm, geo_rules, geo_labels, geo_overlap_s,
-- geo_same_place, geo_build_legs, geo_build_trips, geo_apply_home, geo_apply_night_rules), read 2026-11-10 23:20 from INFO FOR DB.
-- Settings come from the `rule` table (was geo_parameter). Every builder is set-based and takes a time window where the
-- table is large, so one statement never holds the whole record (allocation limit 16 MiB).
-- Doc pages: statements/define/function (typed params), statements/update, language-primitives/idioms (graph navigation).

USE NS analysis DB geo2;

-- ---------------------------------------------------------------- time and text helpers
DEFINE FUNCTION OVERWRITE fn::local($t: datetime) {
    LET $y = time::year($t);
    LET $mar1 = <datetime> string::concat($y, '-03-01T07:00:00Z');
    LET $nov1 = <datetime> string::concat($y, '-11-01T06:00:00Z');
    LET $dst_start = $mar1 + type::duration(string::concat((7 - time::wday($mar1)) % 7 + 7, 'd'));
    LET $dst_end = $nov1 + type::duration(string::concat((7 - time::wday($nov1)) % 7, 'd'));
    RETURN <timestamp> (IF $t >= $dst_start AND $t < $dst_end THEN $t - 4h ELSE $t - 5h END);
} COMMENT 'UTC datetime -> US Eastern wall-clock timestamp (DST second Sunday of March to first Sunday of November, rule since 2007)';

DEFINE FUNCTION OVERWRITE fn::et($t: any) {
    RETURN IF $t = NONE THEN NONE ELSE IF type::is_datetime($t) THEN time::format(fn::local($t), '%Y-%m-%d %H:%M:%S') ELSE time::format($t, '%Y-%m-%d %H:%M:%S') END;
} COMMENT 'A UTC datetime or an Eastern timestamp -> Eastern text YYYY-MM-DD HH:MM:SS (owner: every derived value is shown in Eastern time)';

DEFINE FUNCTION OVERWRITE fn::date_et($t: datetime) { RETURN time::format(fn::local($t), '%Y-%m-%d'); } COMMENT 'UTC datetime -> Eastern date YYYY-MM-DD';

DEFINE FUNCTION OVERWRITE fn::hm($s: int) {
    LET $a = math::abs($s); LET $h = math::floor($a / 3600); LET $m = math::floor($a % 3600 / 60);
    LET $sign = IF $s < 0 THEN '-' ELSE '' END;
    RETURN IF $h > 0 THEN string::concat($sign, $h, 'h ', $m, 'm') ELSE string::concat($sign, $m, 'm') END;
} COMMENT 'Seconds -> "3h 20m" / "45m" / "-2m"';

DEFINE FUNCTION OVERWRITE fn::num_text($x: number) { RETURN string::replace(<string> $x, /f$/, ''); } COMMENT 'Number -> plain text (4.0 writes floats as 43.01f; the suffix is dropped)';
DEFINE FUNCTION OVERWRITE fn::map_link($p: option<geometry<point>>) {
    RETURN IF $p = NONE THEN NONE ELSE string::concat('https://www.google.com/maps/search/?api=1&query=', fn::num_text($p.coordinates[1]), ',', fn::num_text($p.coordinates[0])) END;
} COMMENT 'Point -> Google Maps search link';
-- Claude Code · Opus 5.5 · 2026-11-11: owner rule, every coordinate shown to people is "lat, lng" text (Google order) he
-- can paste into Google; storage geometry stays [lng, lat].
DEFINE FUNCTION OVERWRITE fn::latlng($p: option<geometry<point>>) -> option<string> {
    RETURN IF $p = NONE THEN NONE ELSE string::concat(fn::num_text($p.coordinates[1]), ', ', fn::num_text($p.coordinates[0])) END;
} COMMENT 'Point -> "lat, lng" text at full precision, latitude first, e.g. "43.1649522, -83.7318491" (Google order, for copying into Google); NONE stays NONE';
-- Owner 2026-11-11 21:49: beside every coordinate shown to people, the address and business/place name when known. The
-- spot is looked up by its key (location id = fn::key4, 4-decimal "lat,lng"), never by a spatial search; a spot with no
-- location row (most raw GPS fixes) gets address and place NONE. Labels come from fn::build_location_labels.
DEFINE FUNCTION OVERWRITE fn::spot_text($p: option<geometry<point>>) -> option<object> {
    IF $p = NONE { RETURN NONE; };
    LET $l = type::record('location', fn::key4($p)).labels;
    RETURN { latlng: fn::latlng($p), address: $l.address ?? $l.google_address, place: $l.place_name ?? $l.google_place_name };
} COMMENT 'Point -> { latlng: "lat, lng" text, address, place } for people: the label cache of the location at the same 4-decimal key (Radar address, else Google address; Radar place label, else Google place name), NONE when unknown';
DEFINE FUNCTION OVERWRITE fn::bucket($t: any, $bucket: string) {
    RETURN IF $bucket = 'day' THEN time::format($t, '%Y-%m-%d') ELSE IF $bucket = 'week' THEN time::format($t, '%G-W%V') ELSE IF $bucket = 'quarter' THEN time::format($t, '%Y') + '-Q' + <string> ((time::month($t) + 2) / 3) ELSE IF $bucket = 'year' THEN time::format($t, '%Y') ELSE time::format($t, '%Y-%m') END;
} COMMENT 'Eastern timestamp -> bucket label: day, week (ISO), month, quarter (YYYY-Qn), year';
DEFINE FUNCTION OVERWRITE fn::pct($n: number, $of: number) { RETURN IF $of = 0 THEN 0f ELSE math::fixed(<float> $n * 100 / $of, 1) END; } COMMENT 'Percentage to one decimal; 0 when the base is 0';
DEFINE FUNCTION OVERWRITE fn::mph($a: geometry<point>, $b: geometry<point>, $dt_s: number) {
    RETURN geo::distance($a, $b) / 1609.344f / (math::max([60, $dt_s]) / 3600f);
} COMMENT 'Miles per hour between two fixes; a step under a minute counts as one minute (minute-resolution export)';
DEFINE FUNCTION OVERWRITE fn::line_m($line: option<geometry<line>>) {
    RETURN IF $line = NONE THEN NONE ELSE math::sum(array::map(array::windows($line.coordinates, 2), |$w: any| geo::distance(<geometry<point>> $w[0], <geometry<point>> $w[1]))) ?? 0 END;
} COMMENT 'Length of a LineString in metres: the sum of geo::distance over consecutive points (geo:: has no length function; functions/database-functions/geo)';
DEFINE FUNCTION OVERWRITE fn::num4($v: number) {
    LET $n = <int> math::round($v * 10000); LET $a = math::abs($n); LET $f = <string> ($a % 10000);
    RETURN string::concat(IF $n < 0 THEN '-' ELSE '' END, <string> (<int> math::floor($a / 10000)), '.', string::repeat('0', 4 - string::len($f)), $f);
} COMMENT 'A number as text with exactly four decimals: -83.114 -> "-83.1140"';
DEFINE FUNCTION OVERWRITE fn::key4($p: geometry<point>) {
    RETURN string::concat(fn::num4($p.coordinates[1]), ',', fn::num4($p.coordinates[0]));
} COMMENT 'A point -> its location key "lat,lng" at four decimals (the id of location and address records)';

-- ---------------------------------------------------------------- settings
DEFINE FUNCTION OVERWRITE fn::rule($name: string) { RETURN (SELECT VALUE `value` FROM ONLY type::record('rule', $name)); } COMMENT 'Value of one rule by name';
DEFINE FUNCTION OVERWRITE fn::place_radius_m() { RETURN fn::rule('noise_stay_radius_m'); } COMMENT 'Metres within which two points count as the same place (rule:noise_stay_radius_m)';
DEFINE FUNCTION OVERWRITE fn::same_place($a: option<geometry<point>>, $b: option<geometry<point>>) {
    RETURN $a != NONE AND $b != NONE AND geo::distance($a, $b) <= fn::place_radius_m();
} COMMENT 'True when two points are within the place radius';
DEFINE FUNCTION OVERWRITE fn::rules($over: option<object>) {
    LET $core = fn::rule('overnight_core_window'); LET $late = fn::rule('late_night_window'); LET $ls = fn::rule('late_start_window'); LET $w = fn::rule('overnight_window');
    LET $saved = { present_hour: fn::rule('overnight_present_hour'), overnight_from: $core.from, overnight_to: $core.to, overnight_min_h: fn::rule('overnight_core_min_h'),
                   late_night_from: $late.from, late_night_to: $late.to, late_night_min_min: fn::rule('late_night_min_min'),
                   late_start_from: $ls.from, late_start_to: $ls.to,
                   night_from: <int> string::slice($w.start, 0, 2) + <int> string::slice($w.start, 3, 5) / 60f,
                   night_to: <int> string::slice($w.end, 0, 2) + <int> string::slice($w.end, 3, 5) / 60f };
    RETURN object::extend($saved, $over ?? {});
} COMMENT 'The night-label rules as one object: the saved rules with any overrides laid on top (present_hour, overnight_from/_to/_min_h, late_night_from/_to/_min_min, late_start_from/_to, night_from/_to; Eastern hours)';

-- ---------------------------------------------------------------- night labels (pure)
DEFINE FUNCTION OVERWRITE fn::lsec($t: any) { RETURN time::unix(<datetime> string::concat(time::format($t, '%Y-%m-%dT%H:%M:%S'), 'Z')); } COMMENT 'Eastern wall-clock timestamp -> seconds on the same wall clock (overlap arithmetic only)';
DEFINE FUNCTION OVERWRITE fn::overlap_s($a: number, $b: number, $from_h: number, $to_h: number) {
    LET $d0 = math::floor($a / 86400) - 1; LET $d1 = math::floor($b / 86400);
    RETURN math::sum(array::map(array::range($d0, $d1 + 1), |$d: any| {
        LET $ws = $d * 86400 + $from_h * 3600;
        LET $we = $d * 86400 + (IF $to_h > $from_h THEN $to_h ELSE $to_h + 24 END) * 3600;
        RETURN math::max([0, math::min([$b, $we]) - math::max([$a, $ws])]);
    })) ?? 0;
} COMMENT 'Seconds of [a, b] (wall-clock seconds) inside a daily window from_h-to_h (wraps past midnight when to_h <= from_h)';
DEFINE FUNCTION OVERWRITE fn::labels($s: any, $e: any, $at_home: option<bool>, $r: object) {
    LET $a = fn::lsec($s); LET $b = fn::lsec($e); LET $h = time::hour($s);
    LET $present = $r.present_hour >= 0 AND array::any(array::range(math::floor($a / 86400) - 1, math::floor($b / 86400) + 1), |$d: any| $a <= $d * 86400 + $r.present_hour * 3600 AND $d * 86400 + $r.present_hour * 3600 <= $b);
    LET $night = $present OR fn::overlap_s($a, $b, $r.overnight_from, $r.overnight_to) >= $r.overnight_min_h * 3600;
    RETURN { night_event: fn::overlap_s($a, $b, $r.night_from, $r.night_to) > 0 OR time::format($e, '%Y-%m-%d') > time::format($s, '%Y-%m-%d'),
             late_start: IF $r.late_start_from <= $r.late_start_to THEN $h >= $r.late_start_from AND $h < $r.late_start_to ELSE $h >= $r.late_start_from OR $h < $r.late_start_to END,
             late_night: fn::overlap_s($a, $b, $r.late_night_from, $r.late_night_to) >= $r.late_night_min_min * 60,
             overnight: $night AND $at_home != true, overnight_home: $night AND $at_home = true };
} COMMENT 'Pure: the five night labels for one Eastern stay (s to e) given whether it was at home and a rules object. overnight = the night rule away from home; overnight_home = the same rule at home';

-- ---------------------------------------------------------------- the home in effect
DEFINE FUNCTION OVERWRITE fn::home_on($t: datetime) {
    LET $d = fn::date_et($t);
    RETURN (SELECT id, out, address FROM lived_at WHERE in = $subject AND time::format(from, '%Y-%m-%d') <= $d AND time::format(to, '%Y-%m-%d') > $d ORDER BY from DESC LIMIT 1)[0];
} COMMENT 'The lived_at edge (home) in effect on the Eastern date of a UTC instant, or NONE (home unknown)';

-- ---------------------------------------------------------------- builders: derived values on visited, the trips, the tracks
DEFINE FUNCTION OVERWRITE fn::build_visited($from: datetime, $to: datetime) {
    LET $r = fn::rules(NONE);
    UPDATE visited SET derived = {
            home_edge: fn::home_on(start).id, home: fn::home_on(start).out, home_address: fn::home_on(start).address, home_unknown: fn::home_on(start) = NONE }
        WHERE in = $subject AND start >= $from AND start < $to RETURN NONE;
    UPDATE visited SET derived.home_distance_m = IF derived.home != NONE THEN math::fixed(geo::distance(out.point, derived.home.point), 1) ELSE NONE END,
                       derived.home_distance_mi = IF derived.home != NONE THEN math::fixed(geo::distance(out.point, derived.home.point) / 1609.344f, 1) ELSE NONE END,
                       derived.at_home = IF derived.home != NONE THEN fn::same_place(out.point, derived.home.point) ELSE NONE END
        WHERE in = $subject AND start >= $from AND start < $to RETURN NONE;
    UPDATE visited SET derived = object::extend(derived, fn::labels(fn::local(start), fn::local(end), derived.at_home, $r))
        WHERE in = $subject AND start >= $from AND start < $to RETURN NONE;
    RETURN (SELECT count() AS visits, count(derived.at_home = true) AS at_home, count(derived.home_unknown = true) AS home_unknown,
                   count(derived.overnight = true) AS overnights_away, count(derived.overnight_home = true) AS overnights_home, count(derived.late_night = true) AS late_nights
            FROM visited WHERE in = $subject AND start >= $from AND start < $to AND level = 0 GROUP ALL)[0];
} COMMENT 'Rebuild derived{} on every visited edge starting in [from, to): home in effect, distance to it, at_home, and the five night labels at the saved rules. Eastern times are COMPUTED fields, not stored';

DEFINE FUNCTION OVERWRITE fn::build_trips($table: string, $from: datetime, $to: datetime) {
    LET $r = fn::rules(NONE);
    UPDATE type::table($table) SET derived = object::remove(fn::labels(fn::local(start), fn::local(end), NONE, $r), 'overnight_home')
        WHERE in = $subject AND start >= $from AND start < $to RETURN NONE;
    RETURN (SELECT count() AS trips, count(derived.night_event = true) AS night_events, count(derived.late_night = true) AS late_nights FROM type::table($table)
            WHERE in = $subject AND start >= $from AND start < $to GROUP ALL)[0];
} COMMENT 'Rebuild derived{} on one trip table (driving_to | walking_to | cycling_to | travelled_to) for trips starting in [from, to)';

DEFINE FUNCTION OVERWRITE fn::build_tracks($from: datetime, $to: datetime) {
    LET $r = fn::rules(NONE);
    UPDATE track SET derived = {
            first_fix: (SELECT VALUE time FROM track_point WHERE track = $parent.id ORDER BY seq LIMIT 1)[0],
            last_fix: (SELECT VALUE time FROM track_point WHERE track = $parent.id ORDER BY seq DESC LIMIT 1)[0] }
        WHERE start >= $from AND start < $to RETURN NONE;
    UPDATE track SET derived = object::extend(derived, object::extend({
            duration_s: time::unix(derived.last_fix) - time::unix(derived.first_fix),
            distance_m: IF line != NONE THEN math::round(fn::line_m(line)) ELSE NONE END },
            object::remove(fn::labels(fn::local(derived.first_fix), fn::local(derived.last_fix), NONE, $r), 'overnight_home')))
        WHERE start >= $from AND start < $to AND derived.first_fix != NONE RETURN NONE;
    RETURN (SELECT count() AS tracks, count(derived.first_fix = NONE) AS without_fixes FROM track WHERE start >= $from AND start < $to GROUP ALL)[0];
} COMMENT 'Rebuild derived{} on every track starting in [from, to): first and last fix, Eastern times, duration, length, night labels';

DEFINE FUNCTION OVERWRITE fn::build_track_points($from: datetime, $to: datetime) {
    UPDATE track_point SET derived = {
            prev: type::record('track_point', [record::id(id)[0], record::id(id)[1], record::id(id)[2] - 1]) }
        WHERE time >= $from AND time < $to RETURN NONE;
    UPDATE track_point SET derived.gap_prev_s = IF derived.prev.time != NONE THEN time::unix(time) - time::unix(derived.prev.time) ELSE NONE END,
                           derived.step_m = IF derived.prev.point != NONE THEN math::fixed(geo::distance(derived.prev.point, point), 1) ELSE NONE END
        WHERE time >= $from AND time < $to RETURN NONE;
    RETURN (SELECT count() AS points FROM track_point WHERE time >= $from AND time < $to GROUP ALL)[0];
} COMMENT 'Rebuild derived{} on every fix in [from, to): Eastern time, the previous fix on the track, seconds and metres since it. Noise, twin and flip verdicts are a later pass';

DEFINE FUNCTION OVERWRITE fn::build_location_labels() {
    UPDATE location SET labels = {
            hit: (SELECT VALUE out.radar.hits[0] FROM resolved_to WHERE in = $parent.id AND provider = 'radar' AND hit_id != NONE LIMIT 1)[0],
            place: (SELECT VALUE out FROM listed_as WHERE in = $parent.id ORDER BY visits DESC LIMIT 1)[0],
            visits: (SELECT VALUE visits FROM listed_as WHERE in = $parent.id ORDER BY visits DESC LIMIT 1)[0] } RETURN NONE;
    UPDATE location SET labels = {
            address: labels.hit.formattedAddress, place_name: labels.hit.placeLabel ?? labels.hit.addressLabel, layer: labels.hit.layer,
            google_place: labels.place, google_place_name: labels.place.name, google_address: labels.place.address, google_place_url: labels.place.url,
            visits: labels.visits, hit_point: labels.hit.point, hit_id: labels.hit.id, spot_visits: count(<-visited) } RETURN NONE;
    RETURN (SELECT count() AS locations, count(labels.address != NONE) AS with_address, count(labels.google_place_name != NONE) AS with_google_place FROM location GROUP ALL)[0];
} COMMENT 'Rebuild the label cache on every location from its resolved_to and listed_as edges (run after new calls or a Google cache load)';

-- ---------------------------------------------------------------- the chain of visits and the trip graph
DEFINE FUNCTION OVERWRITE fn::build_followed_by() {
    DELETE followed_by RETURN NONE;
    LET $v = SELECT id, start, end, out.point AS p FROM visited WHERE in = $subject AND level = 0 ORDER BY start;
    -- id = the earlier visit's own id parts [export, start, segment]: stable across rebuilds (record-id best practices)
    INSERT RELATION INTO followed_by array::map(array::windows($v, 2), |$w: any| {
        id: type::record('followed_by', record::id($w[0].id)), in: $w[0].id, out: $w[1].id,
        gap_s: time::unix($w[1].start) - time::unix($w[0].end), distance_m: math::fixed(geo::distance($w[0].p, $w[1].p), 1), same_place: fn::same_place($w[0].p, $w[1].p) }) RETURN NONE;
    RETURN (SELECT count() AS legs, count(same_place = false) AS to_another_place, count(same_place = true) AS same_place, math::max(gap_s) AS longest_gap_s FROM followed_by GROUP ALL)[0];
} COMMENT 'Rebuild visited->followed_by->visited over the top-level visits in time order: seconds between, metres between the spots, same_place. The one step that orders the whole record';

DEFINE FUNCTION OVERWRITE fn::build_trips_to() {
    DELETE trips_to RETURN NONE;
    LET $e = SELECT in.out AS a, out.out AS b, count() AS trips, time::min(in.end) AS first, time::max(in.end) AS last,
                    math::round(math::mean(gap_s)) AS mean_s, math::round(math::median(gap_s)) AS median_s, math::round(math::mean(distance_m)) AS mean_m
             FROM followed_by WHERE in.out != out.out GROUP BY a, b;
    INSERT RELATION INTO trips_to (SELECT type::record('trips_to', [record::id(a), record::id(b)]) AS id, a AS in, b AS out, trips, first, last, mean_s, median_s, mean_m FROM $e) RETURN NONE;
    RETURN (SELECT count() AS edges, math::sum(trips) AS trips, math::max(trips) AS most_trips FROM trips_to GROUP ALL)[0];
} COMMENT 'Rebuild location->trips_to->location from the followed_by legs: trips between each pair of spots, first and last, mean and median time between, mean metres';

DEFINE FUNCTION OVERWRITE fn::build_all($years: array<int>) {
    LET $out = array::map($years, |$y: any| {
        LET $f = <datetime> string::concat($y, '-01-01T00:00:00Z'); LET $t = <datetime> string::concat($y + 1, '-01-01T00:00:00Z');
        RETURN { year: $y, visited: fn::build_visited($f, $t), local_times: fn::build_local_times($f, $t), driving: fn::build_trips('driving_to', $f, $t), walking: fn::build_trips('walking_to', $f, $t),
                 cycling: fn::build_trips('cycling_to', $f, $t), other: fn::build_trips('travelled_to', $f, $t), tracks: fn::build_tracks($f, $t), points: fn::build_track_points($f, $t) };
    });
    RETURN { years: $out, followed_by: fn::build_followed_by(), trips_to: fn::build_trips_to() };
} COMMENT 'Run every builder, one calendar year per statement window, then the chain and the trip graph';
