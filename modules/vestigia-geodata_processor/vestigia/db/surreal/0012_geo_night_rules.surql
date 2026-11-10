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

-- ONE DEFINITION, CALLED FROM EVERYWHERE (owner 2026-11-10 15:39-15:41: nothing hard-coded into a single table or
-- report; "that would be the point of putting everything into a database"). The rules are a plain object; the labels
-- are a pure function of one stay and that object. The stored label columns are only a cache of this function at the
-- saved settings (fn::geo_apply_night_rules); any caller can ask the same question with other settings and nothing is
-- written (fn::geo_visits_where).
DEFINE FUNCTION OVERWRITE fn::geo_rules($over: option<object>) {
    LET $core = (SELECT VALUE value FROM ONLY geo_parameter:overnight_core_window);
    LET $late = (SELECT VALUE value FROM ONLY geo_parameter:late_night_window);
    LET $ls = (SELECT VALUE value FROM ONLY geo_parameter:late_start_window);
    LET $w = (SELECT VALUE value FROM ONLY geo_parameter:overnight_window);
    LET $saved = {
        present_hour: (SELECT VALUE value FROM ONLY geo_parameter:overnight_present_hour),
        overnight_from: $core.from, overnight_to: $core.to,
        overnight_min_h: (SELECT VALUE value FROM ONLY geo_parameter:overnight_core_min_h),
        late_night_from: $late.from, late_night_to: $late.to,
        late_night_min_min: (SELECT VALUE value FROM ONLY geo_parameter:late_night_min_min),
        late_start_from: $ls.from, late_start_to: $ls.to,
        night_from: <int> string::slice($w.start, 0, 2) + <int> string::slice($w.start, 3, 5) / 60.0,
        night_to: <int> string::slice($w.end, 0, 2) + <int> string::slice($w.end, 3, 5) / 60.0
    };
    RETURN object::extend($saved, $over ?? {});
} COMMENT 'The night-label rules as one object: the saved settings (geo_parameter) with any overrides laid on top. Keys: present_hour (-1 = skip the test), overnight_from/_to/_min_h, late_night_from/_to/_min_min, late_start_from/_to, night_from/_to (Eastern hours)';

DEFINE FUNCTION OVERWRITE fn::geo_labels($s: any, $e: any, $at_home: option<bool>, $r: object) {
    LET $a = fn::geo_lsec($s);
    LET $b = fn::geo_lsec($e);
    LET $h = time::hour($s);
    LET $present = $r.present_hour >= 0 AND array::any(array::range(math::floor($a / 86400) - 1, math::floor($b / 86400) + 1),
        |$d| $a <= $d * 86400 + $r.present_hour * 3600 AND $d * 86400 + $r.present_hour * 3600 <= $b);
    LET $night = $present OR fn::geo_overlap_s($a, $b, $r.overnight_from, $r.overnight_to) >= $r.overnight_min_h * 3600;
    RETURN {
        night_event: fn::geo_overlap_s($a, $b, $r.night_from, $r.night_to) > 0 OR time::format($e, '%Y-%m-%d') > time::format($s, '%Y-%m-%d'),
        late_start: IF $r.late_start_from <= $r.late_start_to THEN $h >= $r.late_start_from AND $h < $r.late_start_to ELSE $h >= $r.late_start_from OR $h < $r.late_start_to END,
        late_night: fn::geo_overlap_s($a, $b, $r.late_night_from, $r.late_night_to) >= $r.late_night_min_min * 60,
        overnight: $night AND $at_home != true,
        overnight_home: $night AND $at_home = true
    };
} COMMENT 'Pure: the five night labels for one Eastern stay ($s to $e), given whether it was at home and a rules object from fn::geo_rules. overnight = the night rule away from home; overnight_home = the same rule at home';

DEFINE FUNCTION OVERWRITE fn::geo_night_event($s: any, $e: any) {
    RETURN fn::geo_labels($s, $e, NONE, fn::geo_rules(NONE)).night_event;
} COMMENT 'Night event for one stay at the saved settings (wrapper over fn::geo_labels)';

DEFINE FUNCTION OVERWRITE fn::geo_night_flags($s: any, $e: any) {
    LET $l = fn::geo_labels($s, $e, NONE, fn::geo_rules(NONE));
    RETURN { night_event: $l.night_event, late_start: $l.late_start, overnight: $l.overnight, late_night: $l.late_night };
} COMMENT 'Night labels for a stay with no home (activities, paths, and visits before fn::geo_apply_night_rules), at the saved settings';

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
    LET $r = fn::geo_rules(NONE);
    UPDATE geo_visit_d MERGE fn::geo_labels(start_local, end_local, at_home, $r) WHERE source = $src RETURN NONE;
    UPDATE geo_activity_d MERGE object::remove(fn::geo_labels(start_local, end_local, NONE, $r), 'overnight_home') WHERE source = $src RETURN NONE;
    UPDATE geo_path_d MERGE object::remove(fn::geo_labels(start_local, end_local, NONE, $r), 'overnight_home') WHERE source = $src RETURN NONE;
    RETURN (SELECT count(night_event = true) AS night_events, count(overnight = true) AS overnights, count(overnight_home = true) AS overnights_at_home,
                   count(late_start = true) AS late_starts, count(late_night = true) AS late_nights
            FROM geo_visit_d WHERE source = $src AND level0 = true GROUP ALL)[0];
} COMMENT 'Refresh the cached label columns on every visit, activity and path from fn::geo_labels at the saved settings (run fn::geo_apply_home first when homes or the radius changed)';

-- Visits with their labels computed live from any rules. Options (all optional):
--   from, to   datetimes (UTC) bounding the visit start
--   rules      overrides for fn::geo_rules, e.g. { overnight_from: 22, overnight_to: 7, overnight_min_h: 5, present_hour: -1 }
--   where      'any' (default) | 'away' (not at home; includes days with no home on file) | 'away_known' (a home is on
--              file and she was not at it) | 'home' | 'unknown' (no home base on file that day)
--   label      keep only visits carrying this label: night_event | overnight | overnight_home | late_night | late_start
DEFINE FUNCTION OVERWRITE fn::geo_visits_where($src: record<geo_source>, $opts: object) {
    LET $r = fn::geo_rules($opts.rules);
    LET $where = $opts.where ?? 'any';
    LET $rows = SELECT of AS visit, fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et, date_local, weekday, duration_s, duration_hm,
                       of.semantic_type AS type, address, place_name, google_place_name, map_link, loc_key,
                       at_home, home_unknown, home.address AS home_address, home_distance_mi,
                       fn::geo_labels(start_local, end_local, at_home, $r) AS labels
                FROM geo_visit_d WHERE source = $src AND level0 = true
                  AND ($opts.from = NONE OR of.start_utc >= $opts.from) AND ($opts.to = NONE OR of.start_utc < $opts.to)
                  AND ($where = 'any' OR ($where = 'away' AND at_home != true) OR ($where = 'away_known' AND at_home = false) OR ($where = 'home' AND at_home = true) OR ($where = 'unknown' AND home_unknown = true))
                ORDER BY start_local;
    LET $kept = IF $opts.label = NONE THEN $rows ELSE array::filter($rows, |$v| $v.labels[$opts.label] = true) END;
    RETURN { rules: $r, where: $where, label: $opts.label, visits: array::len($kept),
             counts: { night_event: array::len(array::filter($rows, |$v| $v.labels.night_event)), overnight: array::len(array::filter($rows, |$v| $v.labels.overnight)),
                       overnight_home: array::len(array::filter($rows, |$v| $v.labels.overnight_home)), late_night: array::len(array::filter($rows, |$v| $v.labels.late_night)),
                       late_start: array::len(array::filter($rows, |$v| $v.labels.late_start)) },
             rows: $kept };
} COMMENT 'Top-level visits with the five night labels computed live from the rules you pass (saved settings where you pass none); filter by dates, home/away/unknown and one label. Read-only: the definition every table, chart, map and report shares';

-- Kept for callers of the first version: the overnight question alone, now answered by fn::geo_visits_where.
--   present_hour, from, to, min_hours   overrides of the overnight rule;  where: away (default) | away_known | home | unknown | any
DEFINE FUNCTION OVERWRITE fn::geo_overnights_where($src: record<geo_source>, $opts: object) {
    LET $over = object::from_entries(array::filter([['present_hour', $opts.present_hour], ['overnight_from', $opts.from], ['overnight_to', $opts.to], ['overnight_min_h', $opts.min_hours]], |$p| $p[1] != NONE));
    LET $where = $opts.where ?? 'away';
    LET $all = fn::geo_visits_where($src, { rules: $over, where: $where });
    LET $hit = array::filter($all.rows, |$v| $v.labels.overnight OR $v.labels.overnight_home);
    RETURN { rule: { present_hour: $all.rules.present_hour, from: $all.rules.overnight_from, to: $all.rules.overnight_to, min_hours: $all.rules.overnight_min_h, where: $where },
             visits: array::len($hit), rows: $hit };
} COMMENT 'Overnights by the rule you pass ({present_hour, from, to, min_hours, where}); a wrapper over fn::geo_visits_where. Read-only';

REMOVE FUNCTION IF EXISTS fn::geo_overnight;
