-- Vestigia geo graph (analysis/geo2): the owner's flagged records as one read, for the Workbench Geo Data "Review · Flagged" list.
-- Byline: Claude Code · Opus 5.5 · 2026-11-12; Claude Code · Opus · 2026-11-13 (reads now take their scope from fn::scope:
-- Claude Code · Opus · 2026-11-13 (step D): trips are read from the one trip relation (fn::mode_class for car, foot, bike).
-- fn::owner_flags takes an optional $o with export / person / format). Read-only. Needs 001-003 (review_flag, rule, fn::et/fn::hm/fn::key4/fn::local),
-- 010 (route_estimate, the Radar routed time) and 013 (the rule:owner_flag flags). Served by GET /api/geo/flags.
-- The Radar estimate is looked up, never called: the same route_estimate key fn::slow_trips uses (start spot, end spot, mode,
-- Eastern hour of the start); NONE when that route was never asked.

DEFINE FUNCTION OVERWRITE fn::owner_flags($o: option<object>) {
    LET $recs = array::map(fn::scope($o).exports, |$x: string| type::record('export', $x));
    LET $f = SELECT id, about, detail, note, reviewed, raised_at, meta::tb(about) AS tb, fn::mode_class(about.mode) AS mode, about.start AS start,
                    (about.from_point ?? about.from.point) AS a, (about.to_point ?? about.out.point) AS b
             FROM review_flag WHERE rule = rule:owner_flag AND (about.export = NONE OR about.export INSIDE $recs);
    LET $g = SELECT *, IF a != NONE AND b != NONE AND start != NONE
                    THEN type::record('route_estimate', [fn::key4(a), fn::key4(b), mode, time::hour(fn::local(start))]) END AS route
             FROM $f;
    RETURN SELECT id, about AS trip, tb AS kind, about.start_et AS start_et, about.end_et AS end_et,
                  about.duration_hm AS duration_hm, about.duration_s AS duration_s, about.distance_mi AS miles,
                  about.start_address AS from_address, about.end_address AS to_address,
                  about.start_map_link AS from_map_link, about.end_map_link AS to_map_link,
                  IF route.duration_s != NONE THEN fn::hm(math::round(route.duration_s)) END AS radar_estimate,
                  detail.days AS days, detail.route AS route_text, detail.found_by AS found_by, detail.verdict AS verdict,
                  detail, note, reviewed, fn::et(raised_at) AS raised_et
           FROM $g ORDER BY start_et;
} COMMENT "The owner's flagged records (review_flag with rule:owner_flag) about records of the exports in scope ($o: export / person / format; every export when none; a flag about a record with no export is always listed), oldest first: the trip they are about with Eastern start and end, duration, miles, start and end address and Maps links, the Radar routed time for the same route and hour when it was asked (radar_estimate), the flag's days, route text, verdict, note and whether it was reviewed. Read-only";
