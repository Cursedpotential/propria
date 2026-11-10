-- Vestigia geo: home-base corrections from the owner, and a default home for days with no home on file.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004, 0012, 0014.
--
-- Owner, 2026-11-10 12:39: "she supposedly was on Varna… default to Varna when missing. And Roger Thomas was 7416."
--   1. geo_home_base:1 was loaded as 7424 Roger Thomas Dr; the home is 7416. Its point becomes the mean of the 823 visits
--      Google places at 7416 Roger Thomas Dr (read 2026-11-10); the loaded address and point are kept in notes.
--   2. Owner 12:59, replacing the 12:39 "default to Varna": "remove the default and just flag all results for that
--      period". A day with no dated home base has no home: home and at_home are NONE and the visit carries
--      home_unknown = true, so every result from those periods can be told apart. Nothing is assumed about where home was.
-- Days with no dated home in this export: 2017-09-20 to 2018-08-17, 2020-03-16 to 2020-09-30, 2023-03-28 to 2023-03-31 and
-- 2024-02-19 to 2024-07-06.

USE NS analysis DB geo;

UPDATE geo_home_base:1 SET
    notes = string::concat(notes ?? '', ' | owner 2026-11-10: the home was 7416, not the loaded 7424 Roger Thomas Dr (loaded point -83.6206335, 43.1175425)'),
    address = '7416 Roger Thomas Dr, Mount Morris, MI 48458 US', address_location = (-83.620605, 43.11729), address_source = 'visits'
    WHERE address CONTAINS '7424';

DELETE geo_parameter:home_default;
DEFINE FIELD IF NOT EXISTS home_unknown ON geo_visit_d TYPE option<bool> COMMENT 'No dated home base on file that day: home and at_home are unknown';
DEFINE INDEX IF NOT EXISTS geo_visit_d_home_unknown ON geo_visit_d FIELDS source, home_unknown;

DEFINE FUNCTION OVERWRITE fn::geo_apply_home($src: record<geo_source>) {
    -- Set-based: one UPDATE to clear, one per dated home, one for the distances (a per-day loop in one transaction ran
    -- past five minutes on 2026-11-10).
    UPDATE geo_visit_d SET home = NONE, home_unknown = true, home_distance_m = NONE, at_home = NONE WHERE source = $src RETURN NONE;
    FOR $h IN (SELECT id, start_date, end_date FROM geo_home_base ORDER BY start_date) {
        UPDATE geo_visit_d SET home = $h.id, home_unknown = false
            WHERE source = $src AND date_local >= $h.start_date AND ($h.end_date = NONE OR date_local <= $h.end_date) RETURN NONE;
    };
    UPDATE geo_visit_d SET
        home_distance_m = math::fixed(geo::distance(of.location, home.address_location ?? home.location), 1),
        at_home = fn::geo_same_place(of.location, home.address_location ?? home.location)
        WHERE source = $src AND home != NONE RETURN NONE;
    RETURN (SELECT count(at_home = true) AS at_home, count(at_home = false) AS away, count(home_unknown = true) AS home_unknown,
                   count(home_unknown = true AND overnight = true) AS overnights_home_unknown
            FROM geo_visit_d WHERE source = $src AND level0 = true GROUP ALL)[0];
} COMMENT 'Recompute home, distance and at_home on every visit of a source; a day with no dated home is flagged home_unknown. Then run fn::geo_apply_night_rules';
