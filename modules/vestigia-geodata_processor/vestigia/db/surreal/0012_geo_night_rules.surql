-- Vestigia geo: night rules. The old loose "overnight" is kept and renamed night event; overnight and late night get
-- tighter versions; the old late-night rule is kept as late start. All four are fields side by side.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002 and 0011.
--
-- Owner, 2026-11-10 10:16: "call this a night event… then let's tighten a new version"; 10:17: overnight window "11 and 6".
--   night_event  (old overnight)  the stay touches 22:00-07:00 Eastern, or crosses local midnight
--   late_start   (old late night) the stay starts 23:00-04:59 Eastern
--   overnight    (new)            present at 03:00 Eastern, or at least 4 hours of the stay fall in 23:00-06:00
--   late_night   (new)            at least 20 minutes of the stay fall in 00:00-04:00 Eastern
-- Owner, 2026-11-10 12:28: the overnight flag also means the overnight location is not the home base. A visit that meets
-- the overnight rule at the home in effect that day is overnight_home instead (kept as its own field, not dropped).
-- at_home comes from fn::geo_link (0004), so fn::geo_apply_night_rules runs after it.
-- Every number is a geo_parameter row (Claude's proposal except the owner's 23:00-06:00 overnight window); INSERT IGNORE
-- keeps a value someone has changed.

USE NS analysis DB geo;

INSERT IGNORE INTO geo_parameter [
    { id: 'overnight_present_hour', value: 3, description: 'Overnight: present at this Eastern hour (whole hour)', plausible_range: '2-4' },
    { id: 'overnight_core_window', value: { from: 23, to: 6 }, description: 'Overnight: Eastern window the stay must cover for overnight_core_min_h hours (owner 2026-11-10: 11 and 6)', plausible_range: '22-00 to 05-07' },
    { id: 'overnight_core_min_h', value: 4, description: 'Overnight: hours of the stay inside overnight_core_window', plausible_range: '3-6' },
    { id: 'late_night_window', value: { from: 0, to: 4 }, description: 'Late night: Eastern window the stay must reach into', plausible_range: '23-01 to 03-05' },
    { id: 'late_night_min_min', value: 20, description: 'Late night: minutes of the stay inside late_night_window', plausible_range: '10-45' },
    { id: 'late_start_window', value: { from: 23, to: 5 }, description: 'Late start: Eastern start-hour window (the old late-night rule)', plausible_range: '22-00 to 04-06' }
];
UPDATE geo_parameter:overnight_window SET description = 'Night event (the old overnight rule): Eastern window a stay must touch, or cross midnight';

DEFINE FUNCTION OVERWRITE fn::geo_lsec($t: any) {
    RETURN time::unix(<datetime> string::concat(time::format($t, '%Y-%m-%dT%H:%M:%S'), 'Z'));
} COMMENT 'Eastern wall-clock timestamp -> seconds on the same wall clock (used only for overlap arithmetic)';

DEFINE FUNCTION OVERWRITE fn::geo_overlap_s($a: number, $b: number, $from_h: number, $to_h: number) {
    LET $d0 = math::floor($a / 86400) - 1;
    LET $d1 = math::floor($b / 86400);
    RETURN math::sum(array::map(array::range($d0, $d1 + 1), |$d| {
        LET $ws = $d * 86400 + $from_h * 3600;
        LET $we = $d * 86400 + (IF $to_h > $from_h THEN $to_h ELSE $to_h + 24 END) * 3600;
        RETURN math::max([0, math::min([$b, $we]) - math::max([$a, $ws])]);
    })) ?? 0;
} COMMENT 'Seconds of [a, b] (wall-clock seconds) inside a daily window from_h-to_h (wraps past midnight when to_h <= from_h)';

DEFINE FUNCTION OVERWRITE fn::geo_night_event($s: any, $e: any) {
    LET $w = (SELECT VALUE value FROM ONLY geo_parameter:overnight_window);
    LET $from = <int> string::slice($w.start, 0, 2) + <int> string::slice($w.start, 3, 5) / 60.0;
    LET $to = <int> string::slice($w.end, 0, 2) + <int> string::slice($w.end, 3, 5) / 60.0;
    RETURN fn::geo_overlap_s(fn::geo_lsec($s), fn::geo_lsec($e), $from, $to) > 0
        OR time::format($e, '%Y-%m-%d') > time::format($s, '%Y-%m-%d');
} COMMENT 'Night event: any part of the stay inside geo_parameter:overnight_window (22:00-07:00), or it crosses local midnight (2026-11-10: the first version only looked at the start and end times and missed stays starting after midnight)';

DEFINE FUNCTION OVERWRITE fn::geo_night_flags($s: any, $e: any) {
    LET $a = fn::geo_lsec($s);
    LET $b = fn::geo_lsec($e);
    LET $ph = (SELECT VALUE value FROM ONLY geo_parameter:overnight_present_hour);
    LET $core = (SELECT VALUE value FROM ONLY geo_parameter:overnight_core_window);
    LET $core_h = (SELECT VALUE value FROM ONLY geo_parameter:overnight_core_min_h);
    LET $late = (SELECT VALUE value FROM ONLY geo_parameter:late_night_window);
    LET $late_min = (SELECT VALUE value FROM ONLY geo_parameter:late_night_min_min);
    LET $ls = (SELECT VALUE value FROM ONLY geo_parameter:late_start_window);
    LET $present = array::any(array::range(math::floor($a / 86400) - 1, math::floor($b / 86400) + 1), |$d| $a <= $d * 86400 + $ph * 3600 AND $d * 86400 + $ph * 3600 <= $b);
    LET $h = time::hour($s);
    RETURN {
        night_event: fn::geo_night_event($s, $e),
        late_start: IF $ls.from <= $ls.to THEN $h >= $ls.from AND $h < $ls.to ELSE $h >= $ls.from OR $h < $ls.to END,
        overnight: $present OR fn::geo_overlap_s($a, $b, $core.from, $core.to) >= $core_h * 3600,
        late_night: fn::geo_overlap_s($a, $b, $late.from, $late.to) >= $late_min * 60
    };
} COMMENT 'The four night labels for one Eastern span: night_event, late_start, overnight, late_night (geo_parameter rows)';

-- Fields on the derived tables (overnight already exists; its meaning is now the tighter rule).
DEFINE FIELD IF NOT EXISTS night_event ON geo_visit_d TYPE option<bool> COMMENT 'Touches 22:00-07:00 Eastern or crosses midnight (the old overnight)';
DEFINE FIELD IF NOT EXISTS late_start  ON geo_visit_d TYPE option<bool> COMMENT 'Starts 23:00-04:59 Eastern (the old late night)';
DEFINE FIELD IF NOT EXISTS late_night  ON geo_visit_d TYPE option<bool> COMMENT 'At least 20 min inside 00:00-04:00 Eastern';
DEFINE FIELD OVERWRITE overnight ON geo_visit_d TYPE bool COMMENT 'Away from the home base, and present at 03:00 Eastern or 4 h+ inside 23:00-06:00';
DEFINE FIELD IF NOT EXISTS overnight_home ON geo_visit_d TYPE option<bool> COMMENT 'Meets the overnight rule at the home base in effect that day';
DEFINE FIELD IF NOT EXISTS night_event ON geo_activity_d TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS late_start  ON geo_activity_d TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS late_night  ON geo_activity_d TYPE option<bool>;
DEFINE FIELD OVERWRITE overnight ON geo_activity_d TYPE bool COMMENT 'Present at 03:00 Eastern, or 4 h+ inside 23:00-06:00';
DEFINE FIELD IF NOT EXISTS night_event ON geo_path_d TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS late_start  ON geo_path_d TYPE option<bool>;
DEFINE FIELD IF NOT EXISTS late_night  ON geo_path_d TYPE option<bool>;
DEFINE FIELD OVERWRITE overnight ON geo_path_d TYPE bool COMMENT 'Present at 03:00 Eastern, or 4 h+ inside 23:00-06:00';

DEFINE FUNCTION OVERWRITE fn::geo_apply_night_rules($src: record<geo_source>) {
    UPDATE geo_visit_d MERGE fn::geo_night_flags(start_local, end_local) WHERE source = $src RETURN NONE;
    UPDATE geo_visit_d SET overnight_home = overnight = true AND at_home = true, overnight = overnight = true AND at_home != true WHERE source = $src RETURN NONE;
    UPDATE geo_activity_d MERGE fn::geo_night_flags(start_local, end_local) WHERE source = $src RETURN NONE;
    UPDATE geo_path_d MERGE fn::geo_night_flags(start_local, end_local) WHERE source = $src RETURN NONE;
    RETURN (SELECT count(night_event = true) AS night_events, count(overnight = true) AS overnights, count(overnight_home = true) AS overnights_at_home,
                   count(late_start = true) AS late_starts, count(late_night = true) AS late_nights
            FROM geo_visit_d WHERE source = $src AND level0 = true GROUP ALL)[0];
} COMMENT 'Recompute the four night labels on every visit, activity and path of a source (after a parameter change)';

-- The overnight rule as a function with its parameters as arguments (owner 2026-11-10 13:33: adjustable without
-- re-flagging). Any option left out takes its geo_parameter value. Nothing is written.
--   present_hour  Eastern hour she must be there (NONE in the object = use the parameter; -1 = ignore this test)
--   from, to      the night window (Eastern hours);  min_hours  hours of the stay inside it
--   where         'away' (not at the home base; default), 'home', 'unknown' (no home on file) or 'any'
DEFINE FUNCTION OVERWRITE fn::geo_overnights_where($src: record<geo_source>, $opts: object) {
    LET $core = (SELECT VALUE value FROM ONLY geo_parameter:overnight_core_window);
    LET $ph = $opts.present_hour ?? (SELECT VALUE value FROM ONLY geo_parameter:overnight_present_hour);
    LET $from = $opts.from ?? $core.from;
    LET $to = $opts.to ?? $core.to;
    LET $min_h = $opts.min_hours ?? (SELECT VALUE value FROM ONLY geo_parameter:overnight_core_min_h);
    LET $where = $opts.where ?? 'away';
    LET $rows = SELECT fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et, duration_hm, address, place_name, google_place_name, map_link,
                       at_home, home_unknown, home.address AS home_address, home_distance_mi,
                       math::fixed(fn::geo_overlap_s(fn::geo_lsec(start_local), fn::geo_lsec(end_local), $from, $to) / 3600.0, 2) AS hours_in_window,
                       ($ph >= 0 AND fn::geo_overlap_s(fn::geo_lsec(start_local), fn::geo_lsec(end_local) + 1, $ph, $ph + 0.0003) > 0) AS present, of
                FROM geo_visit_d WHERE source = $src AND level0 = true
                  AND ($where = 'any' OR ($where = 'away' AND at_home != true) OR ($where = 'home' AND at_home = true) OR ($where = 'unknown' AND home_unknown = true))
                ORDER BY start_local;
    LET $hit = array::filter($rows, |$r| $r.present OR $r.hours_in_window >= $min_h);
    RETURN { rule: { present_hour: $ph, from: $from, to: $to, min_hours: $min_h, where: $where }, visits: array::len($hit), rows: $hit };
} COMMENT 'Overnights by the parameters you pass: {present_hour, from, to, min_hours, where: away|home|unknown|any}; anything left out uses geo_parameter. Read-only';

REMOVE FUNCTION IF EXISTS fn::geo_overnight;
