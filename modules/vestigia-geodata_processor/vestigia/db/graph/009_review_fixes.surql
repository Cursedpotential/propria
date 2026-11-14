-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): fixes from the 2026-11-11 best-practices review (owner: "Yes, do them").
-- Byline: Claude Code · Opus 5.5 · 2026-11-11; Claude Code · Opus · 2026-11-13
-- Reads now take their scope from fn::scope (023): fn::monthly takes an optional $o (export / person / format).
-- Step B (Claude Code · Opus · 2026-11-13): $subject removed; fn::build_local_times takes the export; visits_by_month groups by
-- export and fn::monthly always reads it for the exports in scope.
-- Looked up: statements/define/param ("global (database-wide) parameters"), statements/define/table#pre-computed-table-views
-- ("event-based, incrementally updating, materialised views"; read-only; only the FROM table triggers updates),
-- learn/schema-management/computed-data/computed-fields (COMPUTED when cheap to evaluate on read, not for values you filter
-- and group on), learn/data-models/time-series/time-buckets-and-windowing (calendar buckets; fill empty buckets yourself).

-- 1. (Removed 2026-11-13, merge plan step B: the database-wide $subject param. Builders take the export and derive the
--    person from it (fn::export_people, 023); reads take their scope from fn::scope.)

-- 2. Eastern date, month, ISO week, weekday, hour and arrival hour stored at build time, so filters and groupings read
--    stored values instead of recomputing the daylight-saving rule on every row. The COMPUTED display fields stay.
DEFINE FUNCTION OVERWRITE fn::build_local_times($x: string, $from: datetime, $to: datetime) {
    UPDATE visited:[$x, $from]..[$x, $to] SET derived.local_date = time::format(fn::local(start), '%Y-%m-%d'), derived.local_month = time::format(fn::local(start), '%Y-%m'),
                       derived.local_week = time::format(fn::local(start), '%G-W%V'), derived.local_weekday = time::format(fn::local(start), '%A'),
                       derived.local_hour = time::hour(fn::local(start)),
                       derived.local_arrive_h = time::hour(fn::local(start)) + time::minute(fn::local(start)) / 60f,
                       derived.local_leave_h = time::hour(fn::local(end)) + time::minute(fn::local(end)) / 60f,
                       derived.duration_s = time::unix(end) - time::unix(start)
        RETURN NONE;
    RETURN (SELECT count() AS visits FROM visited:[$x, $from]..[$x, $to] WHERE derived.local_date != NONE GROUP ALL)[0];
} COMMENT 'Store the Eastern date, month, ISO week, weekday, hour, arrival and leaving hour, and stay seconds on each visit of export x (sha256 text) starting in [from, to), read as one id range. Run after fn::build_visited';

-- 3. Monthly totals kept by the database as visits change (a pre-computed table view; read-only).
DEFINE TABLE OVERWRITE visits_by_month AS
    SELECT export, derived.local_month AS month, semantic AS type, count() AS visits, math::sum(derived.duration_s) AS total_s,
           count(derived.overnight = true) AS overnights_away, count(derived.overnight_home = true) AS overnights_home,
           count(derived.late_night = true) AS late_nights, count(derived.night_event = true) AS night_events
    FROM visited WHERE level = 0 GROUP BY export, month, type;

-- 4. Every month between two dates, so charts show empty months instead of skipping them.
DEFINE FUNCTION OVERWRITE fn::month_list($from: datetime, $to: datetime) {
    LET $a = time::year($from) * 12 + time::month($from) - 1;
    LET $b = time::year($to) * 12 + time::month($to) - 1;
    RETURN array::map(array::range($a, $b + 1), |$m: int| string::concat(<string> math::floor($m / 12), '-', string::slice(string::concat('0', <string> ($m % 12 + 1)), -2)));
} COMMENT 'Every month label YYYY-MM from the month of from to the month of to, inclusive';

DEFINE FUNCTION OVERWRITE fn::monthly($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $src = (SELECT time::min(first_start) AS first_start, time::max(last_end) AS last_end FROM export WHERE record::id(id) INSIDE $xs GROUP ALL)[0];
    LET $months = IF array::len($xs) = 0 THEN [] ELSE fn::month_list(fn::local($src.first_start ?? d'2017-01-01T00:00:00Z'), fn::local($src.last_end ?? time::now())) END;
    -- The stored view keeps one row per export, month and type; the exports in scope are read and summed per month and type.
    LET $recs = array::map($xs, |$x: string| type::record('export', $x));
    LET $rows = SELECT month, type, visits, total_s, overnights_away, overnights_home, late_nights, night_events FROM visits_by_month WHERE export INSIDE $recs;
    LET $v = SELECT month, type, math::sum(visits) AS visits, math::sum(total_s) AS total_s, math::sum(overnights_away) AS overnights_away,
                    math::sum(overnights_home) AS overnights_home, math::sum(late_nights) AS late_nights, math::sum(night_events) AS night_events
             FROM $rows GROUP BY month, type;
    RETURN fn::location_result(({
        months: $months,
        visits_by_type: (SELECT month, type, visits AS n FROM $v ORDER BY month, type),
        overnights: array::map($months, |$m: string| { month: $m, at_home: math::sum((SELECT VALUE overnights_home FROM $v WHERE month = $m)), away: math::sum((SELECT VALUE overnights_away FROM $v WHERE month = $m)) }),
        late_night: array::map($months, |$m: string| { month: $m, n: math::sum((SELECT VALUE late_nights FROM $v WHERE month = $m)) }),
        visits: array::map($months, |$m: string| { month: $m, n: math::sum((SELECT VALUE visits FROM $v WHERE month = $m)), total_s: math::sum((SELECT VALUE total_s FROM $v WHERE month = $m)) })
    }), $o);
} COMMENT 'Monthly totals with every month of the record present (zeros where nothing was recorded), from the stored visits_by_month view (one row per export, month and type) summed over the exports in scope ($o: export / person / format; every export when none); an unknown export gives no months';
