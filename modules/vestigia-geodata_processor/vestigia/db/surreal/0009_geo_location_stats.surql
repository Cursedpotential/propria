-- Vestigia geo: visited-location analytics as a stored table, one row per visited location.
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0002-0008.
--
-- Owner, 2026-11-10 08:57-08:59: "need location analytics", "and a table not just gui", "visited location
-- analytics", "first and last visit, avg dur, longest, shortest, amount of late/overnights, % of overnights /
-- late nights, anything else you can think of".
--
-- A location is the Google place the export named for a visit; a visit without one is grouped by its Radar
-- address (case, punctuation and word order ignored). Top-level visits only (nested stays sit inside one).
-- Refreshed by fn::geo_build_location_stats($src): one row per location, UPSERT without deletion.
-- Metrics are shared by scoped reads through fn::geo_location_rows. No source or visit rows are changed.
-- Columns Claude added beyond the owner's list are marked (+) in the field comments.

USE NS analysis DB geo;

DEFINE FIELD IF NOT EXISTS loc_key ON geo_visit_d TYPE option<string>
    COMMENT 'Visited location key: place:<google place id>, else addr:<address key>';
DEFINE INDEX IF NOT EXISTS geo_visit_d_loc ON geo_visit_d FIELDS source, loc_key;

DEFINE TABLE IF NOT EXISTS geo_location_stats SCHEMAFULL
    COMMENT 'Visited-location analytics: one row per Google place (or Radar address when no place), per source';
DEFINE FIELD IF NOT EXISTS source              ON geo_location_stats TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS loc_key             ON geo_location_stats TYPE string;
DEFINE FIELD IF NOT EXISTS kind                ON geo_location_stats TYPE string COMMENT 'google_place | address';
DEFINE FIELD IF NOT EXISTS place               ON geo_location_stats TYPE option<record<geo_place>>;
DEFINE FIELD IF NOT EXISTS google_place_name   ON geo_location_stats TYPE option<string>;
DEFINE FIELD IF NOT EXISTS google_address      ON geo_location_stats TYPE option<string>;
DEFINE FIELD IF NOT EXISTS google_place_url    ON geo_location_stats TYPE option<string>;
DEFINE FIELD IF NOT EXISTS address             ON geo_location_stats TYPE option<string>;
DEFINE FIELD IF NOT EXISTS place_name          ON geo_location_stats TYPE option<string>;
DEFINE FIELD IF NOT EXISTS lat                 ON geo_location_stats TYPE option<float>;
DEFINE FIELD IF NOT EXISTS lng                 ON geo_location_stats TYPE option<float>;
DEFINE FIELD IF NOT EXISTS map_link            ON geo_location_stats TYPE option<string>;
DEFINE FIELD IF NOT EXISTS top_type            ON geo_location_stats TYPE option<string> COMMENT '(+) most common Google visit type (HOME, WORK, …)';
DEFINE FIELD IF NOT EXISTS visits              ON geo_location_stats TYPE int;
DEFINE FIELD IF NOT EXISTS days                ON geo_location_stats TYPE int COMMENT '(+) distinct Eastern days visited';
DEFINE FIELD IF NOT EXISTS months_active       ON geo_location_stats TYPE int COMMENT '(+) distinct months with a visit';
DEFINE FIELD IF NOT EXISTS first_visit         ON geo_location_stats TYPE string COMMENT 'Eastern start of the first visit';
DEFINE FIELD IF NOT EXISTS last_visit          ON geo_location_stats TYPE string COMMENT 'Eastern end of the last visit';
DEFINE FIELD IF NOT EXISTS span_days           ON geo_location_stats TYPE int COMMENT '(+) days from first to last visit';
DEFINE FIELD IF NOT EXISTS longest_gap_days    ON geo_location_stats TYPE option<float> COMMENT '(+) longest time between two visits';
DEFINE FIELD IF NOT EXISTS total_hm            ON geo_location_stats TYPE string;
DEFINE FIELD IF NOT EXISTS avg_hm              ON geo_location_stats TYPE string;
DEFINE FIELD IF NOT EXISTS median_hm           ON geo_location_stats TYPE string COMMENT '(+)';
DEFINE FIELD IF NOT EXISTS longest_hm          ON geo_location_stats TYPE string;
DEFINE FIELD IF NOT EXISTS longest_on          ON geo_location_stats TYPE option<string> COMMENT '(+) Eastern start of the longest visit';
DEFINE FIELD IF NOT EXISTS shortest_hm         ON geo_location_stats TYPE string;
DEFINE FIELD IF NOT EXISTS shortest_on         ON geo_location_stats TYPE option<string> COMMENT '(+) Eastern start of the shortest visit';
DEFINE FIELD IF NOT EXISTS total_s             ON geo_location_stats TYPE int;
DEFINE FIELD IF NOT EXISTS avg_s               ON geo_location_stats TYPE int;
DEFINE FIELD OVERWRITE overnights          ON geo_location_stats TYPE int COMMENT 'Overnight visits: present at 03:00 Eastern or 4 h+ inside 23:00-06:00';
DEFINE FIELD IF NOT EXISTS overnight_pct       ON geo_location_stats TYPE float;
DEFINE FIELD OVERWRITE late_nights         ON geo_location_stats TYPE int COMMENT 'Late-night visits: 20 min+ inside 00:00-04:00 Eastern';
DEFINE FIELD IF NOT EXISTS night_events        ON geo_location_stats TYPE option<int> COMMENT 'Night events: touch 22:00-07:00 or cross midnight (the old overnight)';
DEFINE FIELD IF NOT EXISTS night_event_pct     ON geo_location_stats TYPE option<float>;
DEFINE FIELD IF NOT EXISTS late_starts         ON geo_location_stats TYPE option<int> COMMENT 'Visits starting 23:00-04:59 (the old late night)';
DEFINE FIELD IF NOT EXISTS late_start_pct      ON geo_location_stats TYPE option<float>;
DEFINE FIELD IF NOT EXISTS late_night_pct      ON geo_location_stats TYPE float;
DEFINE FIELD IF NOT EXISTS weekend_pct         ON geo_location_stats TYPE float COMMENT '(+) visits starting Saturday or Sunday';
DEFINE FIELD IF NOT EXISTS at_home_pct         ON geo_location_stats TYPE float COMMENT '(+) visits within the at-home radius of the home in effect';
DEFINE FIELD IF NOT EXISTS avg_home_mi         ON geo_location_stats TYPE option<float> COMMENT '(+) mean miles from the home base in effect';
DEFINE FIELD IF NOT EXISTS earliest_arrival    ON geo_location_stats TYPE string COMMENT '(+) HH:MM Eastern';
DEFINE FIELD IF NOT EXISTS latest_arrival      ON geo_location_stats TYPE string COMMENT '(+)';
DEFINE FIELD IF NOT EXISTS earliest_departure  ON geo_location_stats TYPE string COMMENT '(+)';
DEFINE FIELD IF NOT EXISTS latest_departure    ON geo_location_stats TYPE string COMMENT '(+)';
DEFINE FIELD IF NOT EXISTS peak_hour           ON geo_location_stats TYPE int COMMENT '(+) most common arrival hour, Eastern';
DEFINE FIELD IF NOT EXISTS top_weekday         ON geo_location_stats TYPE string COMMENT '(+)';
DEFINE FIELD IF NOT EXISTS by_weekday          ON geo_location_stats TYPE object FLEXIBLE COMMENT '(+) visits per weekday';
DEFINE FIELD IF NOT EXISTS by_hour             ON geo_location_stats TYPE array<int> COMMENT '(+) arrivals per Eastern hour 0-23';
DEFINE FIELD IF NOT EXISTS by_year             ON geo_location_stats TYPE object FLEXIBLE COMMENT '(+) visits per year';
DEFINE FIELD IF NOT EXISTS dd_off_visit_points ON geo_location_stats TYPE int COMMENT '(+) DRAFT dual-device T1 points recorded >500 m away during visits here';
DEFINE FIELD IF NOT EXISTS first_record        ON geo_location_stats TYPE record<geo_visit>;
DEFINE FIELD IF NOT EXISTS last_record         ON geo_location_stats TYPE record<geo_visit>;
DEFINE FIELD IF NOT EXISTS built_at            ON geo_location_stats TYPE datetime VALUE time::now();
DEFINE INDEX IF NOT EXISTS geo_location_stats_src ON geo_location_stats FIELDS source, visits;

DEFINE FUNCTION OVERWRITE fn::geo_pct($n: number, $of: number) {
    RETURN IF $of = 0 THEN 0.0 ELSE math::fixed(<float> $n * 100 / $of, 1) END;
} COMMENT 'Percentage to one decimal, 0 when the base is 0';

DEFINE FUNCTION OVERWRITE fn::geo_location_rows($src: record<geo_source>, $visits: array<record<geo_visit>>) {
    LET $dd = SELECT visit, count() AS n FROM fn::geo_dd_off_visit($src) GROUP BY visit;
    LET $groups = SELECT loc_key, count() AS visits, array::group(of) AS ids
        FROM array::map($visits, |$v| type::record('geo_visit_d', record::id($v))) GROUP BY loc_key;
    RETURN array::map($groups, |$g| {
        LET $ordered = SELECT id, start_utc, end_utc FROM $g.ids ORDER BY start_utc, id;
        LET $ids = $ordered.id;
        LET $derived = array::map($ids, |$v| type::record('geo_visit_d', record::id($v)));
        -- Keep one value per visit. array::group deduplicates and cannot aggregate measures or frequency bins.
        LET $durs = $derived.duration_s;
        LET $dates = $derived.date_local;
        LET $home_mi = $derived.home_distance_mi;
        LET $arrival_hours = $derived.hour_local;
        LET $weekdays = $derived.weekday;
        LET $types = array::map($ids, |$v| $v.semantic_type);
        LET $arrivals = array::map($derived, |$d| time::format($d.start_local, '%H:%M'));
        LET $departures = array::map($derived, |$d| time::format($d.end_local, '%H:%M'));
        LET $rep = type::record('geo_visit_d', record::id($ids[0]));
        LET $starts = array::sort(array::map($ids, |$v| time::unix($v.start_utc)));
        LET $gaps = IF array::len($starts) > 1 THEN array::map(array::range(1, array::len($starts)), |$i| $starts[$i] - $starts[$i - 1]) ELSE [] END;
        LET $vd = SELECT duration_s, fn::geo_et(start_local) AS s FROM $derived ORDER BY duration_s;
        LET $hours = array::map(array::range(0, 24), |$h| array::len(array::filter($arrival_hours, |$x| $x = $h)));
        LET $wd = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
        LET $wdc = array::map($wd, |$w| [$w, array::len(array::filter($weekdays, |$x| $x = $w))]);
        LET $years = array::distinct(array::map($dates, |$d| string::slice($d, 0, 4)));
        LET $tcount = array::map(array::distinct($types), |$t| { t: $t, n: array::len(array::filter($types, |$x| $x = $t)) });
        LET $home = array::filter($home_mi, |$x| $x != NONE);
        LET $first = $ids[0];
        LET $arr = array::sort($arrivals);
        LET $dep = array::sort($departures);
        LET $last = (SELECT id, end_utc FROM $g.ids ORDER BY end_utc DESC, id DESC LIMIT 1)[0].id;
        RETURN {
            source: $src, loc_key: $g.loc_key, kind: IF $rep.place != NONE THEN 'google_place' ELSE 'address' END,
            place: $rep.place, google_place_name: $rep.google_place_name, google_address: $rep.google_address,
            google_place_url: $rep.google_place_url, address: $rep.address, place_name: $rep.place_name,
            lat: ($rep.place.location ?? $rep.of.location).coordinates[1],
            lng: ($rep.place.location ?? $rep.of.location).coordinates[0],
            map_link: fn::geo_map_link($rep.place.location ?? $rep.of.location),
            top_type: (SELECT VALUE t FROM $tcount ORDER BY n DESC LIMIT 1)[0],
            visits: $g.visits, days: array::len(array::distinct($dates)),
            months_active: array::len(array::distinct(array::map($dates, |$d| string::slice($d, 0, 7)))),
            first_visit: fn::geo_et(type::record('geo_visit_d', record::id($first)).start_local),
            last_visit: fn::geo_et(type::record('geo_visit_d', record::id($last)).end_local),
            span_days: <int> math::floor((time::unix($last.end_utc) - time::unix($first.start_utc)) / 86400),
            longest_gap_days: IF array::len($gaps) > 0 THEN math::fixed(math::max($gaps) / 86400.0, 1) ELSE NONE END,
            total_s: math::sum($durs), avg_s: math::round(math::mean($durs)),
            total_hm: fn::geo_hm(math::sum($durs)), avg_hm: fn::geo_hm(math::round(math::mean($durs))),
            median_hm: fn::geo_hm(math::round(math::median($durs))),
            longest_hm: fn::geo_hm(math::max($durs)), longest_on: $vd[array::len($vd) - 1].s,
            shortest_hm: fn::geo_hm(math::min($durs)), shortest_on: $vd[0].s,
            overnights: array::len(array::filter($derived, |$d| $d.overnight = true)), overnight_pct: fn::geo_pct(array::len(array::filter($derived, |$d| $d.overnight = true)), $g.visits),
            late_nights: array::len(array::filter($derived, |$d| $d.late_night = true)), late_night_pct: fn::geo_pct(array::len(array::filter($derived, |$d| $d.late_night = true)), $g.visits),
            night_events: array::len(array::filter($derived, |$d| $d.night_event = true)), night_event_pct: fn::geo_pct(array::len(array::filter($derived, |$d| $d.night_event = true)), $g.visits),
            late_starts: array::len(array::filter($derived, |$d| $d.late_start = true)), late_start_pct: fn::geo_pct(array::len(array::filter($derived, |$d| $d.late_start = true)), $g.visits),
            weekend_pct: fn::geo_pct(array::len(array::filter($derived, |$d| $d.weekday IN ['Saturday', 'Sunday'])), $g.visits), at_home_pct: fn::geo_pct(array::len(array::filter($derived, |$d| $d.at_home = true)), $g.visits),
            avg_home_mi: IF array::len($home) > 0 THEN math::fixed(math::mean($home), 1) ELSE NONE END,
            earliest_arrival: $arr[0], latest_arrival: $arr[array::len($arr) - 1],
            earliest_departure: $dep[0], latest_departure: $dep[array::len($dep) - 1],
            peak_hour: array::find_index($hours, math::max($hours)),
            top_weekday: (SELECT VALUE w FROM array::map($wdc, |$x| { w: $x[0], n: $x[1] }) ORDER BY n DESC LIMIT 1)[0],
            by_weekday: object::from_entries($wdc), by_hour: $hours,
            by_year: object::from_entries(array::map($years, |$y| [$y, array::len(array::filter($dates, |$d| string::slice($d, 0, 4) = $y))])),
            dd_off_visit_points: math::sum(array::map(array::filter($dd, |$r| $r.visit IN $ids), |$r| $r.n)),
            first_record: $first, last_record: $last
        };
    });
} COMMENT 'Read-only location metrics over explicit top-level visit references from one source; returns full location rows without writing. Preserves repeated durations, home distances, types and arrival bins. Pick for scoped locations or the derived stats refresh';

DEFINE FUNCTION OVERWRITE fn::geo_build_location_stats($src: record<geo_source>) {
    LET $sha = record::id($src);
    LET $visits = SELECT VALUE of FROM geo_visit_d WHERE source = $src AND level0 = true;
    LET $rows = fn::geo_location_rows($src, $visits);
    FOR $row IN $rows {
        UPSERT type::record('geo_location_stats', [$sha, $row.loc_key]) CONTENT $row RETURN NONE;
    };
    RETURN {
        locations: array::len($rows),
        google_places: array::len(array::filter($rows, |$r| $r.kind = 'google_place')),
        addresses: array::len(array::filter($rows, |$r| $r.kind = 'address'))
    };
} COMMENT 'Refresh only derived location-stat rows for one source with stable-id UPSERT; reads visits and leaves raw, derived visits and unmatched existing stats untouched. Returns counts from the refreshed rows. Pick after correcting metrics; no stale-row deletion';

DEFINE FUNCTION OVERWRITE fn::geo_location_stats($src: record<geo_source>, $order: string, $limit: int) {
    RETURN IF $order = 'overnights' THEN (SELECT * OMIT source FROM geo_location_stats WHERE source = $src ORDER BY overnights DESC, visits DESC LIMIT $limit)
           ELSE IF $order = 'late_nights' THEN (SELECT * OMIT source FROM geo_location_stats WHERE source = $src ORDER BY late_nights DESC, visits DESC LIMIT $limit)
           ELSE IF $order = 'time' THEN (SELECT * OMIT source FROM geo_location_stats WHERE source = $src ORDER BY total_s DESC LIMIT $limit)
           ELSE IF $order = 'recent' THEN (SELECT * OMIT source FROM geo_location_stats WHERE source = $src ORDER BY last_visit DESC LIMIT $limit)
           ELSE (SELECT * OMIT source FROM geo_location_stats WHERE source = $src ORDER BY visits DESC LIMIT $limit) END;
} COMMENT 'Visited-location analytics rows, ordered by visits (default), overnights, late_nights, time or recent';
