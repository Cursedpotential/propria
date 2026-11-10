-- Vestigia geo: home-base corrections from the owner, and a default home for days with no home on file.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004, 0012, 0014.
--
-- Owner, 2026-11-10 12:39: "she supposedly was on Varna… default to Varna when missing. And Roger Thomas was 7416."
--   1. geo_home_base:1 was loaded as 7424 Roger Thomas Dr; the home is 7416. Its point becomes the mean of the 823 visits
--      Google places at 7416 Roger Thomas Dr (read 2026-11-10); the loaded address and point are kept in notes.
--   2. A day with no dated home base uses the default home (geo_parameter:home_default, the Varna St record). Such a
--      visit carries home_defaulted = true, so a defaulted home is never mistaken for a dated one.
-- Days with no dated home in this export: 2017-09-20 to 2018-08-17, 2020-03-16 to 2020-09-30, 2023-03-28 to 2023-03-31 and
-- 2024-02-19 to 2024-07-06.

USE NS analysis DB geo;

UPDATE geo_home_base:1 SET
    notes = string::concat(notes ?? '', ' | owner 2026-11-10: the home was 7416, not the loaded 7424 Roger Thomas Dr (loaded point -83.6206335, 43.1175425)'),
    address = '7416 Roger Thomas Dr, Mount Morris, MI 48458 US', address_location = (-83.620605, 43.11729), address_source = 'visits'
    WHERE address CONTAINS '7424';

INSERT IGNORE INTO geo_parameter [
    { id: 'home_default', value: geo_home_base:4, description: 'Home used on days with no dated home base (owner 2026-11-10: default to Varna when missing)', plausible_range: 'a geo_home_base record' }
];
DEFINE FIELD IF NOT EXISTS home_defaulted ON geo_visit_d TYPE option<bool> COMMENT 'No dated home base that day: the default home (geo_parameter:home_default) was used';

DEFINE FUNCTION OVERWRITE fn::geo_home_on($day: string) {
    LET $dated = (SELECT VALUE id FROM geo_home_base WHERE start_date <= $day AND (end_date = NONE OR end_date >= $day) ORDER BY start_date DESC LIMIT 1)[0];
    RETURN { home: $dated ?? (SELECT VALUE value FROM ONLY geo_parameter:home_default), defaulted: $dated = NONE };
} COMMENT 'The home base in effect on an Eastern day (YYYY-MM-DD): the dated one, else the default home, with defaulted = true';

DEFINE FUNCTION OVERWRITE fn::geo_apply_home($src: record<geo_source>) {
    FOR $day IN (SELECT VALUE date_local FROM geo_visit_d WHERE source = $src GROUP BY date_local) {
        LET $h = fn::geo_home_on($day);
        LET $p = $h.home.address_location ?? $h.home.location;
        UPDATE geo_visit_d SET home = $h.home, home_defaulted = $h.defaulted,
            home_distance_m = IF $p != NONE THEN math::fixed(geo::distance(of.location, $p), 1) ELSE NONE END,
            at_home = IF $p != NONE THEN fn::geo_same_place(of.location, $p) ELSE NONE END
            WHERE source = $src AND date_local = $day RETURN NONE;
    };
    UPDATE geo_visit_d SET home_distance_mi = IF home_distance_m != NONE THEN math::fixed(home_distance_m / 1609.344, 2) ELSE NONE END WHERE source = $src RETURN NONE;
    RETURN (SELECT count(at_home = true) AS at_home, count(at_home = false) AS away, count(home = NONE) AS no_home, count(home_defaulted = true) AS on_default_home
            FROM geo_visit_d WHERE source = $src AND level0 = true GROUP ALL)[0];
} COMMENT 'Recompute home, distance and at_home on every visit of a source (dated home, else the default); then run fn::geo_apply_night_rules';
