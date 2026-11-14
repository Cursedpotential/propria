-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): pattern reads over the visit graph.
-- Byline: Claude Code · Fable 5.1 · 2026-11-11; Claude Code · Opus · 2026-11-13
-- Reads now take their scope from fn::scope (023): a trailing optional $o with export / person / format, never $subject.
-- Looked up: statements/select (GROUP BY with count(cond) aggregates, as fn::monthly uses), functions/time (time::format uses
-- chrono specifiers: %G-W%V = ISO week), functions/array (array::distinct, array::len). On 4.0.1 a parameter inside a
-- GROUP BY aggregate evaluates to nothing, so every scalar is computed in a first SELECT and grouped in a second.
-- Eastern date, week, weekday and hour come from derived.local_* (stored by fn::build_local_times, 009).

-- 1. Weekly rhythm per place: how regular each place is, which weekdays and hours carry it.
DEFINE FUNCTION OVERWRITE fn::place_rhythm($min_visits: option<int>, $from: option<datetime>, $to: option<datetime>, $o: option<object>) {
    LET $min = $min_visits ?? 3; LET $xs = fn::scope($o).exports;
    LET $f = $from ?? d'1970-01-01T00:00:00Z'; LET $t = $to ?? d'2100-01-01T00:00:00Z';
    LET $v = SELECT out AS loc, IF type::is_record(out) THEN out.labels.address ?? out.labels.place_name ?? out.key ELSE out.key END AS place, start,
                    derived.local_weekday AS weekday, derived.local_hour AS hour, derived.local_week AS week
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $f AND start < $t;
    LET $g = SELECT place, array::distinct(array::group([loc])) AS spots, count() AS visits, time::min(start) AS first, time::max(start) AS last,
                    array::len(array::distinct(week)) AS weeks_present,
                    count(weekday = 'Monday') AS mon, count(weekday = 'Tuesday') AS tue, count(weekday = 'Wednesday') AS wed,
                    count(weekday = 'Thursday') AS thu, count(weekday = 'Friday') AS fri, count(weekday = 'Saturday') AS sat, count(weekday = 'Sunday') AS sun,
                    count(hour >= 0 AND hour < 6) AS night, count(hour >= 6 AND hour < 12) AS morning,
                    count(hour >= 12 AND hour < 18) AS afternoon, count(hour >= 18) AS evening
             FROM $v GROUP BY place;
    -- Calendar weeks Monday to Sunday, Eastern: the Unix epoch was a Thursday, so shifting by 4 days puts week boundaries on Mondays.
    LET $r = SELECT *, math::floor((time::unix(fn::local(last)) - 345600) / 604800) - math::floor((time::unix(fn::local(first)) - 345600) / 604800) + 1 AS weeks_span FROM $g WHERE visits >= $min;
    RETURN fn::location_result((SELECT IF type::is_record(spots[0]) THEN place ELSE spots[0].labels.address ?? spots[0].labels.place_name END AS place, spots[0].key AS loc_key, array::len(spots) AS spots, spots[0].labels.place_name AS place_name,
                  visits, fn::et(first) AS first_et, fn::et(last) AS last_et, weeks_present, weeks_span,
                  fn::pct(weeks_present, weeks_span) AS weeks_pct,
                  { mon: mon, tue: tue, wed: wed, thu: thu, fri: fri, sat: sat, sun: sun } AS weekdays,
                  fn::pct(math::max([mon, tue, wed, thu, fri, sat, sun]), visits) AS top_weekday_pct,
                  { night: night, morning: morning, afternoon: afternoon, evening: evening } AS hours,
                  fn::map_link(spots[0].point) AS map_link
           FROM $r ORDER BY weeks_pct DESC, visits DESC), $o);
} COMMENT 'Per place (the resolved address; one address may cover several 4-decimal spots) over the visits of the exports in scope ($o: export / person / format; every export when none), >= min_visits (default 3): visits, first and last visit, weeks present out of weeks spanned (weeks_pct = how regular), visits per weekday and per time of day, top weekday share';

-- 2. When each place begins and ends, and which places are new in each month.
DEFINE FUNCTION OVERWRITE fn::place_timeline($min_visits: option<int>, $from: option<datetime>, $to: option<datetime>, $o: option<object>) {
    LET $min = $min_visits ?? 3; LET $xs = fn::scope($o).exports;
    LET $f = $from ?? d'1970-01-01T00:00:00Z'; LET $t = $to ?? d'2100-01-01T00:00:00Z';
    LET $v = SELECT out AS loc, IF type::is_record(out) THEN out.labels.address ?? out.labels.place_name ?? out.key ELSE out.key END AS place, start, derived.local_month AS month
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND start >= $f AND start < $t;
    LET $g = SELECT place, array::distinct(array::group([loc])) AS spots, count() AS visits, time::min(start) AS first, time::max(start) AS last,
                    array::len(array::distinct(month)) AS active_months
             FROM $v GROUP BY place;
    LET $p = SELECT IF type::is_record(spots[0]) THEN place ELSE spots[0].labels.address ?? spots[0].labels.place_name END AS place, spots[0].key AS loc_key, array::len(spots) AS spots, visits,
                    fn::et(first) AS first_et, fn::et(last) AS last_et, time::format(fn::local(first), '%Y-%m') AS first_month,
                    time::format(fn::local(last), '%Y-%m') AS last_month, active_months,
                    math::floor((time::unix(last) - time::unix(first)) / 2629800) + 1 AS months_span, fn::map_link(spots[0].point) AS map_link
             FROM $g WHERE visits >= $min;
    RETURN fn::location_result(({ places: (SELECT * FROM $p ORDER BY first_et),
             new_by_month: (SELECT first_month AS month, count() AS places, array::group([place]) AS addresses FROM $p GROUP BY month ORDER BY month),
             ended_by_month: (SELECT last_month AS month, count() AS places, array::group([place]) AS addresses FROM $p GROUP BY month ORDER BY month) }), $o);
} COMMENT 'Per place (the resolved address) over the visits of the exports in scope ($o: export / person / format), >= min_visits (default 3): first and last visit, active months out of months spanned; plus the places that first appear and last appear in each month';

DEFINE FUNCTION OVERWRITE fn::geo_place_rhythm($src: record, $o: option<object>) { RETURN fn::location_result((fn::place_rhythm($o.min_visits, $o.from, $o.to, object::extend($o ?? {}, { export: record::id($src) }))), $o); } COMMENT 'API wrapper: fn::place_rhythm for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_place_timeline($src: record, $o: option<object>) { RETURN fn::location_result((fn::place_timeline($o.min_visits, $o.from, $o.to, object::extend($o ?? {}, { export: record::id($src) }))), $o); } COMMENT 'API wrapper: fn::place_timeline for the export named by the source id';

-- 3. Gaps in the record: where she was before and after each silence of at least min_hours (default 12).
DEFINE FUNCTION OVERWRITE fn::gaps($min_hours: option<number>, $limit: option<int>, $from: option<datetime>, $to: option<datetime>, $o: option<object>) {
    LET $min_s = ($min_hours ?? 12) * 3600; LET $xs = fn::scope($o).exports;
    LET $f = $from ?? d'1970-01-01T00:00:00Z'; LET $t = $to ?? d'2100-01-01T00:00:00Z';
    LET $rows = SELECT in.end AS silent_from, out.start AS silent_to, gap_s, distance_m, same_place,
                       in.address AS before_address, in.place_name AS before_place, in.semantic AS before_type, in.map_link AS before_map_link,
                       out.address AS after_address, out.place_name AS after_place, out.semantic AS after_type, out.map_link AS after_map_link,
                       in.id AS before_id, out.id AS after_id
                FROM fn::location_rows((SELECT VALUE id FROM followed_by WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND gap_s >= $min_s AND in.end >= $f AND in.end < $t ORDER BY gap_s DESC LIMIT $limit ?? 200;
    RETURN fn::location_result(({ rows: (SELECT fn::et(silent_from) AS silent_from_et, fn::et(silent_to) AS silent_to_et, fn::hm(gap_s) AS gap_hm, gap_s,
                           math::fixed(distance_m / 1609.344f, 1) AS moved_mi, same_place,
                           before_address, before_place, before_type, before_map_link, after_address, after_place, after_type, after_map_link, before_id, after_id
                    FROM $rows),
             by_month: (SELECT time::format(fn::local(silent_from), '%Y-%m') AS month, count() AS gaps, math::max(gap_s) AS longest_s FROM $rows GROUP BY month ORDER BY month) }), $o);
} COMMENT 'Silences of at least min_hours (default 12) between one top-level visit and the next in the exports in scope ($o: export / person / format), longest first: the place before, the place after, how far apart they are, and gaps per month. Reads the followed_by chain';
DEFINE FUNCTION OVERWRITE fn::geo_gaps($src: record, $o: option<object>) { RETURN fn::location_result((fn::gaps($o.min_hours, $o.limit, $o.from, $o.to, object::extend($o ?? {}, { export: record::id($src) }))), $o); } COMMENT 'API wrapper: fn::gaps for the export named by the source id';
