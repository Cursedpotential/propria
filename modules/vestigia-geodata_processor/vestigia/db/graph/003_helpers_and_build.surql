-- Timeline graph, fresh build: helper functions and the derived-value builders. NS analysis, DB geo2. Needs 001, 002 and the loader.
-- Byline: Claude Code · Fable 5.1 · 2026-11-10; Claude Code · Opus · 2026-11-13 (step B: every builder takes the export and rebuilds only its rows; per-spot aggregates carry export and person)
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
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
-- Claude Code · Opus · 2026-11-13 (merge plan step B): builders take the export (sha256 text) and derive the person
-- from it (fn::export_people, 023); no builder reads $subject or fn::export_sha() any more, and each one deletes and
-- rebuilds only that export's rows, by record-id range [export sha, ...], never a whole table.
DEFINE FUNCTION OVERWRITE fn::home_on($t: datetime, $x: string) {
    LET $d = fn::date_et($t);
    LET $people = fn::export_people($x);
    RETURN (SELECT id, out, address FROM lived_at WHERE in INSIDE $people AND time::format(from, '%Y-%m-%d') <= $d AND time::format(to, '%Y-%m-%d') > $d ORDER BY from DESC LIMIT 1)[0];
} COMMENT 'The lived_at edge (home) of the person who recorded export x (sha256 text) in effect on the Eastern date of a UTC instant, or NONE (home unknown)';

-- ---------------------------------------------------------------- builders: derived values on visited, the trips, the tracks
DEFINE FUNCTION OVERWRITE fn::build_visited($x: string, $from: datetime, $to: datetime) {
    LET $r = fn::rules(NONE);
    UPDATE visited:[$x, $from]..[$x, $to] SET derived = {
            home_edge: fn::home_on(start, $x).id, home: fn::home_on(start, $x).out, home_address: fn::home_on(start, $x).address, home_unknown: fn::home_on(start, $x) = NONE }
        RETURN NONE;
    UPDATE visited:[$x, $from]..[$x, $to] SET derived.home_distance_m = IF derived.home != NONE THEN math::fixed(geo::distance(out.point, derived.home.point), 1) ELSE NONE END,
                       derived.home_distance_mi = IF derived.home != NONE THEN math::fixed(geo::distance(out.point, derived.home.point) / 1609.344f, 1) ELSE NONE END,
                       derived.at_home = IF derived.home != NONE THEN fn::same_place(out.point, derived.home.point) ELSE NONE END
        RETURN NONE;
    UPDATE visited:[$x, $from]..[$x, $to] SET derived = object::extend(derived, fn::labels(fn::local(start), fn::local(end), derived.at_home, $r)) RETURN NONE;
    RETURN (SELECT count() AS visits, count(derived.at_home = true) AS at_home, count(derived.home_unknown = true) AS home_unknown,
                   count(derived.overnight = true) AS overnights_away, count(derived.overnight_home = true) AS overnights_home, count(derived.late_night = true) AS late_nights
            FROM visited:[$x, $from]..[$x, $to] WHERE level = 0 GROUP ALL)[0];
} COMMENT 'Rebuild derived{} on every visit of export x (sha256 text) starting in [from, to), read as one id range: home in effect for the person who recorded it, distance to it, at_home, and the five night labels at the saved rules. Run fn::build_local_times after it (this replaces derived{} whole). Eastern times are COMPUTED fields, not stored';

DEFINE FUNCTION OVERWRITE fn::build_trips($x: string, $from: datetime, $to: datetime) {
    LET $r = fn::rules(NONE);
    UPDATE trip:[$x, $from]..[$x, $to] SET derived = object::remove(fn::labels(fn::local(start), fn::local(end), NONE, $r), 'overnight_home') RETURN NONE;
    RETURN (SELECT count() AS trips, count(derived.night_event = true) AS night_events, count(derived.late_night = true) AS late_nights FROM trip:[$x, $from]..[$x, $to] GROUP ALL)[0];
} COMMENT 'Rebuild derived{} (night labels) on every trip of export x (sha256 text) starting in [from, to), read as one id range';

-- Step D: the activity type decides the speed class where the four trip tables used to (driving and unknown -> car,
-- walking -> foot, cycling -> bike). An activity type her export does not hold is car, as the unknown type always was.
DEFINE FUNCTION OVERWRITE fn::mode_class($mode: option<string>) -> string {
    RETURN IF $mode = 'WALKING' THEN 'foot' ELSE IF $mode = 'CYCLING' THEN 'bike' ELSE 'car' END;
} COMMENT 'Google activity type -> speed class for the detectors: WALKING foot, CYCLING bike, anything else (IN_PASSENGER_VEHICLE, UNKNOWN_ACTIVITY_TYPE, a type not seen yet) car';
DEFINE FUNCTION OVERWRITE fn::mode_rank($mode: option<string>) -> int {
    RETURN IF $mode = 'IN_PASSENGER_VEHICLE' THEN 0 ELSE IF $mode = 'WALKING' THEN 1 ELSE IF $mode = 'CYCLING' THEN 2 ELSE 3 END;
} COMMENT 'The order the four trip tables were read in before step D (driving 0, walking 1, cycling 2, every other type 3): reads that keep the first of several matches sort by it so they pick what they picked before';

DEFINE FUNCTION OVERWRITE fn::build_tracks($x: string, $from: datetime, $to: datetime) {
    LET $r = fn::rules(NONE);
    UPDATE track:[$x, $from]..[$x, $to] SET derived = {
            first_fix: (SELECT VALUE time FROM track_point WHERE track = $parent.id ORDER BY seq LIMIT 1)[0],
            last_fix: (SELECT VALUE time FROM track_point WHERE track = $parent.id ORDER BY seq DESC LIMIT 1)[0] }
        RETURN NONE;
    UPDATE track:[$x, $from]..[$x, $to] SET derived = object::extend(derived, object::extend({
            duration_s: time::unix(derived.last_fix) - time::unix(derived.first_fix),
            distance_m: IF line != NONE THEN math::round(fn::line_m(line)) ELSE NONE END },
            object::remove(fn::labels(fn::local(derived.first_fix), fn::local(derived.last_fix), NONE, $r), 'overnight_home')))
        WHERE derived.first_fix != NONE RETURN NONE;
    RETURN (SELECT count() AS tracks, count(derived.first_fix = NONE) AS without_fixes FROM track:[$x, $from]..[$x, $to] GROUP ALL)[0];
} COMMENT 'Rebuild derived{} on every track of export x (sha256 text) whose first fix (the time in its id) falls in [from, to): first and last fix, duration, length, night labels';

-- Step B2 (Claude Code · Opus · 2026-11-13): the previous fix is found by seq inside its own track. The old builder made
-- its id from [sha, time, segment - 1], three parts where a fix id has four and the time is the fix's own, so it never
-- named a real fix and gap_prev_s and step_m stayed empty on all 39,974 fixes. No id arithmetic can reach the previous
-- fix (its time is in its id), so the track's fixes are read in seq order and paired, as fn::build_track_steps does.
DEFINE FUNCTION OVERWRITE fn::build_track_point_prev($tr: record<track>) {
    -- the track's fixes by id range from its first to its last fix (step C: never Google's block)
    LET $x = record::id($tr)[0]; LET $w0 = $tr.derived.first_fix ?? record::id($tr)[1]; LET $w1 = $tr.derived.last_fix ?? $tr.end;
    LET $p = SELECT id, time, point FROM track_point:[$x, $w0]..=[$x, $w1, 2147483647, 2147483647] WHERE track = $tr ORDER BY seq;
    IF array::len($p) = 0 { RETURN 0; };
    UPDATE $p[0].id SET derived = {} RETURN NONE;
    FOR $w IN array::windows($p, 2) {
        UPDATE $w[1].id SET derived = { prev: $w[0].id, gap_prev_s: time::unix($w[1].time) - time::unix($w[0].time),
                                        step_m: math::fixed(geo::distance($w[0].point, $w[1].point), 1) } RETURN NONE;
    };
    RETURN array::len($p) - 1;
} COMMENT 'Rebuild derived{} on every fix of one track in seq order: prev (the previous fix of the same track), gap_prev_s (whole seconds since it) and step_m (haversine metres, one decimal); the first fix gets an empty derived. Returns how many fixes have a previous fix';

DEFINE FUNCTION OVERWRITE fn::build_track_points($x: string, $from: datetime, $to: datetime) {
    LET $ids = SELECT VALUE id FROM track:[$x, $from]..[$x, $to];
    RETURN { tracks: array::len($ids), with_prev: math::sum(array::map($ids, |$t: record<track>| fn::build_track_point_prev($t))) };
} COMMENT 'Rebuild derived{} (prev, gap_prev_s, step_m) on the fixes of every track of export x (sha256 text) whose first fix falls in [from, to) (fn::build_track_point_prev per track). Noise, twin and flip verdicts are computed when read (015), not stored';

-- Per-spot aggregates. A location is a shared 4-decimal spot; what is counted at it belongs to one export (and so to one
-- person): listed_as, grouped_as and trips_to rows are keyed [export sha, ...] and carry export and person, and the label
-- cache keeps its visit counts per person beside the all-people spot_visits the Accuracy screen shows (shared by design).
DEFINE FUNCTION OVERWRITE fn::build_spot_tags($x: string) {
    LET $e = type::record('export', $x); LET $who = array::first(fn::export_people($x));
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    DELETE listed_as WHERE export = $e RETURN NONE;
    DELETE grouped_as WHERE export = $e RETURN NONE;
    LET $v = SELECT id, out AS loc, place_id AS pid, place_probability AS pp, semantic AS tag, start FROM visited:[$x, $a]..[$x, $z];
    LET $l = SELECT loc, pid, count() AS visits, array::group(IF pp != NONE THEN [[id, pp]] ELSE [] END) AS probs FROM $v WHERE pid != NONE GROUP BY loc, pid;
    INSERT RELATION INTO listed_as (SELECT type::record('listed_as', [$x, record::id(loc), pid]) AS id, loc AS in, type::record('place', pid) AS out, visits,
            IF array::len(probs) > 0 THEN math::mean(array::map(probs, |$q: any| $q[1])) ELSE NONE END AS probability, $e AS export, $who AS person
        FROM $l WHERE record::exists(type::record('place', pid))) RETURN NONE;
    LET $g = SELECT loc, tag, count() AS visits, time::min(start) AS first, time::max(start) AS last FROM $v GROUP BY loc, tag;
    INSERT RELATION INTO grouped_as (SELECT type::record('grouped_as', [$x, record::id(loc), <string> tag]) AS id, loc AS in, type::record('semantic_group', <string> tag) AS out,
            visits, first, last, $e AS export, $who AS person FROM $g) RETURN NONE;
    RETURN { listed_as: (SELECT count() AS n FROM listed_as WHERE export = $e GROUP ALL)[0].n ?? 0, grouped_as: (SELECT count() AS n FROM grouped_as WHERE export = $e GROUP ALL)[0].n ?? 0 };
} COMMENT 'Rebuild the listed_as (spot -> Google place: visits naming it, mean place probability) and grouped_as (spot -> Google semanticType: visits, first and last) edges of export x (sha256 text) from its visits; ids [export sha, spot key, place id | type], each row carrying export and person. Only places in the Google place cache get a listed_as edge';

DEFINE FUNCTION OVERWRITE fn::counts_by_id($a: option<array>) {
    LET $v = array::filter($a ?? [], |$r: any| $r != NONE);
    RETURN object::from_entries(array::map(array::distinct($v), |$p: any| [<string> record::id($p), array::len(array::filter($v, |$q: any| $q = $p))]));
} COMMENT 'An array of records -> { record id text: how many times it occurs }';

DEFINE FUNCTION OVERWRITE fn::build_location_labels($x: string) {
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    -- the spots this export reaches: its visits, both ends of its trips, and the homes of its person
    LET $locs = array::distinct(array::filter(array::flatten([
        (SELECT VALUE out FROM visited:[$x, $a]..[$x, $z]),
        (SELECT VALUE out FROM trip:[$x, $a]..[$x, $z]), (SELECT VALUE from FROM trip:[$x, $a]..[$x, $z]),
        (SELECT VALUE out FROM lived_at WHERE in INSIDE fn::export_people($x))]), |$l: any| $l != NONE));
    UPDATE $locs SET labels = {
            hit: (SELECT VALUE out.radar.hits[0] FROM resolved_to WHERE in = $parent.id AND provider = 'radar' AND hit_id != NONE LIMIT 1)[0],
            top: (SELECT out, math::sum(visits) AS visits FROM listed_as WHERE in = $parent.id GROUP BY out ORDER BY visits DESC LIMIT 1)[0] } RETURN NONE;
    UPDATE $locs SET labels = {
            address: labels.hit.formattedAddress, place_name: labels.hit.placeLabel ?? labels.hit.addressLabel, layer: labels.hit.layer,
            google_place: labels.top.out, google_place_name: labels.top.out.name, google_address: labels.top.out.address, google_place_url: labels.top.out.url,
            visits: labels.top.visits, hit_point: labels.hit.point, hit_id: labels.hit.id, spot_visits: count(<-visited),
            visits_by_person: fn::counts_by_id(<-visited.in) } RETURN NONE;
    RETURN (SELECT count() AS locations, count(labels.address != NONE) AS with_address, count(labels.google_place_name != NONE) AS with_google_place FROM $locs GROUP ALL)[0];
} COMMENT 'Rebuild the label cache of every spot export x (sha256 text) reaches (its visits, trip ends and homes) from the spot resolved_to and listed_as edges: Radar address and place label, the Google place most visits named (summed over every export), visits (those visits), spot_visits (every person) and visits_by_person { person id: visits }. Run after fn::build_spot_tags, new geocoder calls or a Google cache load';

-- ---------------------------------------------------------------- the chain of visits and the trip graph
DEFINE FUNCTION OVERWRITE fn::build_followed_by($x: string) {
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    DELETE followed_by:[$x, $a]..[$x, $z] RETURN NONE;
    LET $v = SELECT id, start, end, out.point AS p FROM visited:[$x, $a]..[$x, $z] WHERE level = 0 ORDER BY start;
    -- id = the earlier visit's own id parts [export, start, segment]: stable across rebuilds (record-id best practices)
    INSERT RELATION INTO followed_by array::map(array::windows($v, 2), |$w: any| {
        id: type::record('followed_by', record::id($w[0].id)), in: $w[0].id, out: $w[1].id,
        gap_s: time::unix($w[1].start) - time::unix($w[0].end), distance_m: math::fixed(geo::distance($w[0].p, $w[1].p), 1), same_place: fn::same_place($w[0].p, $w[1].p) }) RETURN NONE;
    RETURN (SELECT count() AS legs, count(same_place = false) AS to_another_place, count(same_place = true) AS same_place, math::max(gap_s) AS longest_gap_s FROM followed_by:[$x, $a]..[$x, $z] GROUP ALL)[0];
} COMMENT 'Rebuild visited->followed_by->visited over the top-level visits of export x (sha256 text) in time order: seconds between, metres between the spots, same_place. Each export is its own chain';

DEFINE FUNCTION OVERWRITE fn::build_trips_to($x: string) {
    LET $e = type::record('export', $x); LET $who = array::first(fn::export_people($x));
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    DELETE trips_to WHERE export = $e RETURN NONE;
    LET $g = SELECT in.out AS a, out.out AS b, count() AS trips, time::min(in.end) AS first, time::max(in.end) AS last,
                    math::round(math::mean(gap_s)) AS mean_s, math::round(math::median(gap_s)) AS median_s, math::round(math::mean(distance_m)) AS mean_m
             FROM followed_by:[$x, $a]..[$x, $z] WHERE in.out != out.out GROUP BY a, b;
    INSERT RELATION INTO trips_to (SELECT type::record('trips_to', [$x, record::id(a), record::id(b)]) AS id, a AS in, b AS out, trips, first, last, mean_s, median_s, mean_m,
            $e AS export, $who AS person FROM $g) RETURN NONE;
    RETURN (SELECT count() AS edges, math::sum(trips) AS trips, math::max(trips) AS most_trips FROM trips_to WHERE export = $e GROUP ALL)[0];
} COMMENT 'Rebuild location->trips_to->location from the followed_by legs of export x (sha256 text): trips between each pair of spots, first and last, mean and median time between, mean metres; ids [export sha, from key, to key], each row carrying export and person';

DEFINE FUNCTION OVERWRITE fn::build_all($x: string, $years: option<array<int>>) {
    LET $e = type::record('export', $x);
    LET $ys = $years ?? array::range(time::year($e.first_start), time::year($e.last_end) + 1);
    LET $out = array::map($ys, |$y: any| {
        LET $f = <datetime> string::concat($y, '-01-01T00:00:00Z'); LET $t = <datetime> string::concat($y + 1, '-01-01T00:00:00Z');
        RETURN { year: $y, visited: fn::build_visited($x, $f, $t), local_times: fn::build_local_times($x, $f, $t), trips: fn::build_trips($x, $f, $t),
                 tracks: fn::build_tracks($x, $f, $t), points: fn::build_track_points($x, $f, $t),
                 steps: fn::build_track_steps_range($x, $f, $t) };
    });
    RETURN { years: $out, step_modes: fn::build_step_modes($x), followed_by: fn::build_followed_by($x), trips_to: fn::build_trips_to($x),
             spot_tags: fn::build_spot_tags($x), labels: fn::build_location_labels($x) };
} COMMENT 'Run every builder for export x (sha256 text), one calendar year per window (years: default every year from its first to its last record), then the step modes, the chain, the trip graph, the spot tags and the spot labels. For a large export run the builders one by one instead (one HTTP call each)';
