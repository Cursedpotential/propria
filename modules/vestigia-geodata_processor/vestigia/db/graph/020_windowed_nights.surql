-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): overnights, late nights and homes for a date window.
-- Byline: Claude Code · Fable 5.2 · 2026-11-12. Owner 2026-11-12 18:31: "Overnights, late nights, trips and homes ignore
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
-- the report's dates ... Fix". fn::overnights, fn::late_nights and fn::homes (004, 005) take no dates and stay as they
-- are for their other callers; a report section calls these instead. fn::trips already takes from and to.
-- Read-only. Options for each: from (inclusive), to (exclusive), UTC datetimes; whole record when missing.
-- Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope (options export / person / format; every
-- export when none): visits and trips by the export in their id, homes by the people who recorded those exports.

DEFINE FUNCTION OVERWRITE fn::overnights_in($o: option<object>) {
    LET $w = fn::win($o); LET $xs = fn::scope($o).exports;
    RETURN fn::location_result(((SELECT start_et, end_et, duration_hm, semantic AS type, address, place_name, google_place_name, google_address, google_place_url, map_link,
                   derived.home_address AS home_address, derived.home_distance_mi AS home_distance_mi, derived.at_home AS at_home, id AS of
            FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND (derived.overnight = true OR derived.overnight_home = true)
                               AND ($o.away_only != true OR derived.overnight = true) AND end > $w.f AND start < $w.t ORDER BY start)), $o);
} COMMENT 'Visits that span the night, at home or away (away_only: true drops the home nights), that overlap the window [from, to), in time order. A night that begins before the window and ends inside it is included';

DEFINE FUNCTION OVERWRITE fn::late_nights_in($o: option<object>) {
    LET $w = fn::win($o); LET $xs = fn::scope($o).exports;
    LET $v = SELECT 'visit' AS kind, start, start_et, end_et, duration_hm AS duration, semantic AS type, address, place_name, google_place_name, map_link, id AS record
             FROM fn::location_rows((SELECT VALUE id FROM visited WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND derived.late_night = true AND end > $w.f AND start < $w.t;
    LET $t = SELECT 'activity' AS kind, start, start_et, end_et, duration_hm AS duration, mode AS type, end_address AS address, end_place_name AS place_name,
                    NONE AS google_place_name, end_map_link AS map_link, id AS record
             FROM fn::location_rows((SELECT VALUE id FROM trip WHERE record::id(id)[0] INSIDE $xs), $o) WHERE record::id(id)[0] INSIDE $xs AND derived.late_night = true AND end > $w.f AND start < $w.t;
    RETURN fn::location_result(((SELECT * OMIT start FROM array::concat($v, $t) ORDER BY start)), $o);
} COMMENT 'Visits and trips with late-night time (the late_night rule) that overlap the window [from, to), in time order';

DEFINE FUNCTION OVERWRITE fn::homes_in($o: option<object>) {
    LET $w = fn::win($o); LET $people = fn::scope($o).people;
    RETURN fn::location_result(((SELECT id, address, time::format(from, '%Y-%m-%d') AS start_date, IF time::year(to) >= 9999 THEN NONE ELSE time::format(to, '%Y-%m-%d') END AS end_date,
                   out.point AS location, 'lived_at' AS address_source, fn::map_link(out.point) AS map_link, confidence, note
            FROM lived_at WHERE in INSIDE $people AND to > $w.f AND from < $w.t ORDER BY from)), $o);
} COMMENT 'The home periods that overlap the window [from, to), with their date ranges, points and Maps links';
