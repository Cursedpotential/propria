-- Vestigia geo: an address and a place name on every enriched record and view; the Google place as its
-- own separate label.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004 and 0006.
--
-- Owner, 2026-11-10 08:47: "each enriched view needs an address and place name; if it's a visit with a
-- google place, that's a separate included place label".
--
-- Fields (stored, set by fn::geo_label, which fn::geo_link now runs after linking):
--   address           Radar's address for the exact coordinate if it has one, else the linked Radar answer's
--   place_name        Radar's place label (a business or point of interest) if it named one, else the
--                     short street address Radar gave (Claude's fallback so the column is never empty when
--                     an address exists)
--   google_place_name, google_address   visits only: the Google place the export named, kept separate
--   google_place_url  visits only: the Google place's own Maps link (maps.google.com/?cid=…)
--   map_link          a clickable Google Maps link for the coordinate itself (Maps URLs API); every visit and
--                     point, and both ends of an activity. The Radar responses carry no Maps link
--                     (checked 2026-11-10), so the coordinate link is how every row gets one.
-- Activities get the same labels for their start and end points.

USE NS analysis DB geo;

DEFINE FIELD IF NOT EXISTS address           ON geo_visit_d TYPE option<string> COMMENT 'Radar address (exact coordinate first)';
DEFINE FIELD IF NOT EXISTS place_name        ON geo_visit_d TYPE option<string> COMMENT 'Radar place label, else its short street address';
DEFINE FIELD IF NOT EXISTS google_place_name ON geo_visit_d TYPE option<string> COMMENT 'Google place named by the export (separate label)';
DEFINE FIELD IF NOT EXISTS google_address    ON geo_visit_d TYPE option<string> COMMENT 'Google place address (separate label)';
DEFINE FIELD IF NOT EXISTS google_place_url  ON geo_visit_d TYPE option<string> COMMENT 'Google place Maps link';
DEFINE FIELD IF NOT EXISTS map_link          ON geo_visit_d TYPE option<string> COMMENT 'Google Maps link for the visit coordinate';
DEFINE FIELD IF NOT EXISTS map_link          ON geo_point_d TYPE option<string> COMMENT 'Google Maps link for the point coordinate';
DEFINE FIELD IF NOT EXISTS start_map_link    ON geo_activity_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS end_map_link      ON geo_activity_d TYPE option<string>;

DEFINE FUNCTION OVERWRITE fn::geo_et($t: any) {
    RETURN IF $t = NONE THEN NONE ELSE IF type::is_datetime($t) THEN time::format(fn::geo_local($t), '%Y-%m-%d %H:%M:%S')
           ELSE time::format($t, '%Y-%m-%d %H:%M:%S') END;
} COMMENT 'A UTC datetime or an Eastern timestamp -> Eastern wall-clock text YYYY-MM-DD HH:MM:SS (owner 2026-11-10: every derived or enriched view is in Eastern time)';

DEFINE FUNCTION OVERWRITE fn::geo_num_text($x: number) {
    RETURN string::replace(<string> $x, /f$/, '');
} COMMENT 'Number -> plain text (4.0 writes floats as 43.01f; the suffix is dropped)';

DEFINE FUNCTION OVERWRITE fn::geo_map_link($p: option<geometry<point>>) {
    RETURN IF $p = NONE THEN NONE ELSE string::concat('https://www.google.com/maps/search/?api=1&query=',
        fn::geo_num_text($p.coordinates[1]), ',', fn::geo_num_text($p.coordinates[0])) END;
} COMMENT 'Point -> clickable Google Maps link (Maps URLs API, search by coordinate)';
DEFINE FIELD IF NOT EXISTS address           ON geo_point_d TYPE option<string> COMMENT 'Radar address (exact coordinate first)';
DEFINE FIELD IF NOT EXISTS place_name        ON geo_point_d TYPE option<string> COMMENT 'Radar place label, else its short street address';
DEFINE FIELD IF NOT EXISTS start_radar       ON geo_activity_d TYPE option<record<geo_radar>>;
DEFINE FIELD IF NOT EXISTS end_radar         ON geo_activity_d TYPE option<record<geo_radar>>;
DEFINE FIELD IF NOT EXISTS start_address     ON geo_activity_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS start_place_name  ON geo_activity_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS end_address       ON geo_activity_d TYPE option<string>;
DEFINE FIELD IF NOT EXISTS end_place_name    ON geo_activity_d TYPE option<string>;

DEFINE FUNCTION OVERWRITE fn::geo_place_name($r: option<record<geo_radar>>) {
    RETURN IF $r = NONE THEN NONE
           ELSE $r.place_label ?? $r.address_label ?? (IF $r.formatted_address != NONE
                THEN string::trim(string::split($r.formatted_address, ',')[0]) ELSE NONE END) END;
} COMMENT 'Place name from a Radar record: its place label, else its short street address';

DEFINE FUNCTION OVERWRITE fn::geo_label_visits($src: record<geo_source>) {
    UPDATE geo_visit_d SET
        address = radar_exact.formatted_address ?? radar.formatted_address,
        place_name = fn::geo_place_name(IF radar_exact.formatted_address != NONE THEN radar_exact ELSE radar END),
        google_place_name = place.name, google_address = place.address, google_place_url = place.url,
        map_link = fn::geo_map_link(of.location)
        WHERE source = $src RETURN NONE;
    RETURN {
        visits: (SELECT count() AS n FROM geo_visit_d WHERE source = $src GROUP ALL)[0].n,
        with_address: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND address != NONE GROUP ALL)[0].n ?? 0,
        with_place_name: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND place_name != NONE GROUP ALL)[0].n ?? 0,
        with_google_place: (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND google_place_name != NONE GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Address, place name and the separate Google place label on every visit of a source';

DEFINE FUNCTION OVERWRITE fn::geo_label_points($src: record<geo_source>) {
    UPDATE geo_point_d SET
        address = radar_exact.formatted_address ?? radar.formatted_address,
        place_name = fn::geo_place_name(IF radar_exact.formatted_address != NONE THEN radar_exact ELSE radar END),
        map_link = fn::geo_map_link(of.location)
        WHERE source = $src RETURN NONE;
    RETURN {
        points: (SELECT count() AS n FROM geo_point_d WHERE source = $src GROUP ALL)[0].n,
        with_address: (SELECT count() AS n FROM geo_point_d WHERE source = $src AND address != NONE GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Address and place name on every GPS point of a source';

-- One transaction per call: call it for one stretch of time at a time ($from inclusive, $to exclusive, by
-- start_utc). A single call over all 6,379 activities ran 25 minutes without committing (2026-11-10).
DEFINE FUNCTION OVERWRITE fn::geo_label_activities($src: record<geo_source>, $from: datetime, $to: datetime) {
    FOR $a IN (SELECT id, of.start_location AS s, of.end_location AS e FROM geo_activity_d
               WHERE source = $src AND of.start_utc >= $from AND of.start_utc < $to) {
        LET $rs = IF $a.s != NONE THEN fn::geo_radar_for($a.s) ELSE NONE END;
        LET $re = IF $a.e != NONE THEN fn::geo_radar_for($a.e) ELSE NONE END;
        LET $bs = $rs.exact ?? $rs.radar;
        LET $be = $re.exact ?? $re.radar;
        UPDATE $a.id SET start_radar = $rs.radar, end_radar = $re.radar,
            start_address = $bs.formatted_address ?? $rs.radar.formatted_address,
            start_place_name = fn::geo_place_name(IF $bs.formatted_address != NONE THEN $bs ELSE $rs.radar END),
            end_address = $be.formatted_address ?? $re.radar.formatted_address,
            end_place_name = fn::geo_place_name(IF $be.formatted_address != NONE THEN $be ELSE $re.radar END),
            start_map_link = fn::geo_map_link($a.s), end_map_link = fn::geo_map_link($a.e)
            RETURN NONE;
    };
    RETURN {
        window: [$from, $to],
        activities: (SELECT count() AS n FROM geo_activity_d WHERE source = $src GROUP ALL)[0].n,
        with_start_address: (SELECT count() AS n FROM geo_activity_d WHERE source = $src AND start_address != NONE GROUP ALL)[0].n ?? 0,
        with_end_address: (SELECT count() AS n FROM geo_activity_d WHERE source = $src AND end_address != NONE GROUP ALL)[0].n ?? 0
    };
} COMMENT 'Address and place name for the start and end of every activity of a source';

DEFINE FUNCTION OVERWRITE fn::geo_label($src: record<geo_source>) {
    RETURN { visits: fn::geo_label_visits($src), points: fn::geo_label_points($src),
             activities: 'run fn::geo_label_activities($src, $from, $to) one year at a time (ops/label_geo.sh)' };
} COMMENT 'Visit and point labels for one source (one transaction each); activities are labelled per time window';

-- ---------------------------------------------------------------- read functions, now with the labels
DEFINE FUNCTION OVERWRITE fn::geo_unique_places($src: record<geo_source>) {
    -- 4.0 GROUP BY returns non-grouped fields as arrays, so place fields are read in the outer SELECT.
    RETURN SELECT place, place.name AS google_place_name, place.address AS google_address, place.url AS google_place_url,
                  place.primary_type AS type, fn::geo_map_link(place.location) AS map_link,
                  array::first(array::filter(addresses, |$x| $x != NONE)) AS address,
                  array::first(array::filter(place_names, |$x| $x != NONE)) AS place_name,
                  visits, days, fn::geo_hm(total_s) AS total_time, fn::geo_hm(math::round(total_s / visits)) AS avg_time,
                  overnights, at_home_visits, fn::geo_et(first_seen) AS first_et, fn::geo_et(last_seen) AS last_et,
                  earliest_arrival, latest_arrival
           FROM (SELECT place, count() AS visits, array::len(array::distinct(array::group(date_local))) AS days,
                        math::sum(duration_s) AS total_s, array::group(address) AS addresses,
                        array::group(place_name) AS place_names,
                        count(overnight = true) AS overnights, count(at_home = true) AS at_home_visits,
                        math::min(start_local) AS first_seen, math::max(end_local) AS last_seen,
                        math::min(time::format(start_local, '%H:%M')) AS earliest_arrival,
                        math::max(time::format(start_local, '%H:%M')) AS latest_arrival
                 FROM geo_visit_d WHERE source = $src AND level0 = true GROUP BY place)
           ORDER BY visits DESC;
} COMMENT 'Every unique Google place visited (level-0 visits): Google label, Radar address and place name, visits, days, times';

DEFINE FUNCTION OVERWRITE fn::geo_unique_cells($src: record<geo_source>, $min_points: int) {
    LET $cells = SELECT cell4, points, first_seen, last_seen FROM geo_view_location_cell
                 WHERE source = $src AND points >= $min_points ORDER BY points DESC;
    RETURN array::map($cells, |$c| {
        LET $p = (SELECT address, place_name, map_link FROM geo_point_d WHERE cell4 = $c.cell4 AND address != NONE LIMIT 1)[0];
        RETURN { cell4: $c.cell4, address: $p.address, place_name: $p.place_name, map_link: $p.map_link, points: $c.points,
                 first_et: fn::geo_et($c.first_seen), last_et: fn::geo_et($c.last_seen) };
    });
} COMMENT 'Unique ~11 m GPS locations with at least $min_points points, with an address and place name';

DEFINE FUNCTION OVERWRITE fn::geo_overnights($src: record<geo_source>, $away_only: bool) {
    RETURN SELECT fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et, duration_hm, of.semantic_type AS type, address, place_name,
                  google_place_name, google_address, google_place_url, map_link,
                  home.address AS home_address, home_distance_mi, at_home, of
           FROM geo_visit_d WHERE source = $src AND level0 = true AND overnight = true
             AND ($away_only = false OR at_home != true)
           ORDER BY start_local;
} COMMENT 'Overnight visits in order: address, place name, Google place, home base in effect and distance; $away_only = not at home';

DEFINE FUNCTION OVERWRITE fn::geo_late_night($src: record<geo_source>) {
    RETURN array::sort::asc(array::concat(
        (SELECT VALUE { start_et: fn::geo_et(start_local), end_et: fn::geo_et(end_local), kind: 'visit', duration: duration_hm,
                        type: of.semantic_type, address: address, place_name: place_name,
                        google_place_name: google_place_name, google_address: google_address,
                        google_place_url: google_place_url, map_link: map_link,
                        home_mi: home_distance_mi, at_home: at_home, record: of }
         FROM geo_visit_d WHERE source = $src AND level0 = true AND (hour_local >= 23 OR hour_local < 5)),
        (SELECT VALUE { start_et: fn::geo_et(start_local), end_et: fn::geo_et(end_local), kind: 'activity', duration: duration_hm,
                        type: of.activity_type, miles: distance_mi,
                        address: start_address, place_name: start_place_name,
                        map_link: start_map_link, end_address: end_address, end_place_name: end_place_name,
                        end_map_link: end_map_link, record: of }
         FROM geo_activity_d WHERE source = $src AND (hour_local >= 23 OR hour_local < 5))
    ));
} COMMENT 'Late-night visits and activities (starting 23:00-04:59 Eastern) in time order, with addresses and place names';

DEFINE FUNCTION OVERWRITE fn::geo_link($src: record<geo_source>) {
    RETURN { visits: fn::geo_link_visits($src), points: fn::geo_link_points($src), labels: fn::geo_label($src) };
} COMMENT 'Run every enrichment link for one source, then the address and place-name labels; safe to re-run';
