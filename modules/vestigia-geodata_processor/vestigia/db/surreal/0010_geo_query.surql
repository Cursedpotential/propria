-- Vestigia geo: one scoped query behind the Geo Data scope bar (map, tables and charts all answer in the same scope).
-- Byline: Claude Code · Opus 5.5 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0007-0009.
--
-- Owner, 2026-11-10 09:58: "these don't make a ton of sense without some configurable context… selecting addresses,
-- actually using real addresses and not just labels… adjusting time frames… it needs more configuration"; 10:04 "Yes,
-- build it" (the scope bar: time, place, visit filters, compare, charts within the scope).
--
-- $scope (every field optional):
--   from, to        UTC datetimes or ISO text, [from, to)                    bucket   'day' | 'week' | 'month' | 'year' (default month)
--   hour_from, hour_to   Eastern hours 0-24 for the arrival time window (wraps past midnight when from > to)
--   weekdays        ['Monday', …]                                 loc_keys visited locations (geo_location_stats.loc_key)
--   near            { lat, lng, miles }                           home     'any' | 'only' | 'exclude' (known-away) | 'unknown'
--   types           Google visit types                            min_s, max_s   stay length in seconds
--   overnight_only, late_only, night_event_only, late_start_only, overnight_home_only, home_unknown_only   booleans:
--       each isolates one label (0012 night rules; home_unknown from 0017)                          limit    rows returned (default 2000)
-- Top-level visits only. Every time returned is Eastern text.

USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_bucket($t: any, $bucket: string) {
    RETURN IF $bucket = 'day' THEN time::format($t, '%Y-%m-%d') ELSE IF $bucket = 'week' THEN time::format($t, '%G-W%V')
           ELSE IF $bucket = 'quarter' THEN time::format($t, '%Y') + '-Q' + <string> <int> math::ceil(time::month($t) / 3.0) ELSE IF $bucket = 'year' THEN time::format($t, '%Y') ELSE time::format($t, '%Y-%m') END;
} COMMENT 'Eastern timestamp -> bucket label: day YYYY-MM-DD, week ISO YYYY-Www, month YYYY-MM, quarter YYYY-Qn, year YYYY';

DEFINE FUNCTION OVERWRITE fn::geo_query($src: record<geo_source>, $scope: object) {
    LET $sha = record::id($src);
    LET $from = <datetime> ($scope.from ?? $src.first_start ?? d'2000-01-01T00:00:00Z');
    LET $to = <datetime> ($scope.to ?? (($src.last_end ?? time::now()) + 1d));
    LET $bucket = $scope.bucket ?? 'month';
    LET $limit = $scope.limit ?? 2000;
    LET $near_m = IF $scope.near != NONE THEN $scope.near.miles * 1609.344 ELSE NONE END;
    LET $near_pt = IF $scope.near != NONE THEN <geometry<point>> [<float> $scope.near.lng, <float> $scope.near.lat] ELSE NONE END;
    LET $ids = SELECT VALUE of FROM geo_visit_t:[$sha, $from]..[$sha, $to] WHERE level0 = true;
    LET $all = array::map($ids, |$v| {
        LET $d = type::record('geo_visit_d', record::id($v));
        RETURN { id: $v, start_local: $d.start_local, end_local: $d.end_local, start_et: fn::geo_et($d.start_local),
                 end_et: fn::geo_et($d.end_local), duration_s: $d.duration_s, duration_hm: $d.duration_hm,
                 type: $v.semantic_type ?? 'UNKNOWN', weekday: $d.weekday, hour: $d.hour_local,
                 arrive_h: $d.hour_local + time::minute($d.start_local) / 60.0,
                 leave_h: time::hour($d.end_local) + time::minute($d.end_local) / 60.0,
                 overnight: $d.overnight, overnight_home: $d.overnight_home = true, home_unknown: $d.home_unknown = true, late: $d.late_night = true, night_event: $d.night_event = true,
                 late_start: $d.late_start = true, at_home: $d.at_home,
                 loc_key: $d.loc_key, address: $d.address, place_name: $d.place_name, google_place_name: $d.google_place_name,
                 google_place_url: $d.google_place_url, google_address: $d.google_address,
                 google_place_id: $v.place_id, visit_probability: $v.visit_probability, place_probability: $v.place_probability,
                 radar: $d.radar, radar_exact: $d.radar_exact, radar_match: $d.radar_match,
                 radar_request_m: $d.radar_request_m, radar_answer_m: $d.radar_answer_m,
                 map_link: $d.map_link, home_address: $d.home.address,
                 home_distance_mi: $d.home_distance_mi, lat: $v.location.coordinates[1], lng: $v.location.coordinates[0],
                 location: $v.location, bucket: fn::geo_bucket($d.start_local, $bucket) };
    });
    LET $hf = $scope.hour_from;
    LET $ht = $scope.hour_to;
    LET $rows = array::filter($all, |$r|
        ($scope.loc_keys = NONE OR array::len($scope.loc_keys) = 0 OR $r.loc_key IN $scope.loc_keys)
        AND ($scope.weekdays = NONE OR array::len($scope.weekdays) = 0 OR $r.weekday IN $scope.weekdays)
        AND ($scope.types = NONE OR array::len($scope.types) = 0 OR $r.type IN $scope.types)
        AND ($near_pt = NONE OR geo::distance($r.location, $near_pt) <= $near_m)
        AND ($scope.home = NONE OR $scope.home = 'any' OR ($scope.home = 'only' AND $r.at_home = true) OR ($scope.home = 'exclude' AND $r.at_home = false AND !$r.home_unknown) OR ($scope.home = 'unknown' AND $r.home_unknown))
        AND ($scope.min_s = NONE OR $r.duration_s >= $scope.min_s)
        AND ($scope.max_s = NONE OR $r.duration_s <= $scope.max_s)
        AND ($scope.overnight_only != true OR $r.overnight)
        AND ($scope.late_only != true OR $r.late)
        AND ($scope.night_event_only != true OR $r.night_event)
        AND ($scope.overnight_home_only != true OR $r.overnight_home)
        AND ($scope.home_unknown_only != true OR $r.home_unknown)
        AND ($scope.late_start_only != true OR $r.late_start)
        AND ($hf = NONE OR $ht = NONE OR (IF $hf <= $ht THEN $r.arrive_h >= $hf AND $r.arrive_h < $ht ELSE $r.arrive_h >= $hf OR $r.arrive_h < $ht END))
    );
    LET $n = array::len($rows);
    LET $series = SELECT bucket, count() AS visits, math::sum(duration_s) AS total_s,
                         count(overnight_home = true) AS overnight_home, count(overnight = true) AS overnight_away,
                         count(late = true) AS late_nights, count(night_event = true) AS night_events,
                         count(late_start = true) AS late_starts, array::len(array::distinct(array::group(loc_key))) AS places
                  FROM $rows GROUP BY bucket ORDER BY bucket;
    LET $days = SELECT time::format(start_local, '%Y-%m-%d') AS day, weekday, count() AS visits, math::sum(duration_s) AS total_s
                FROM $rows GROUP BY day, weekday ORDER BY day;
    LET $grid = SELECT weekday, hour, count() AS n FROM $rows GROUP BY weekday, hour;
    LET $bins = [[0, 900, '<15m'], [900, 3600, '15m-1h'], [3600, 10800, '1-3h'], [10800, 28800, '3-8h'], [28800, 57600, '8-16h'], [57600, 99999999, '16h+']];
    LET $places = SELECT loc_key, count() AS visits, math::sum(duration_s) AS total_s, count(overnight = true) AS overnights,
                         count(late = true) AS late_nights, array::group(address) AS addrs, array::group(google_place_name) AS gnames,
                         array::group(map_link) AS links
                  FROM $rows GROUP BY loc_key;
    RETURN {
        scope: $scope, from_et: fn::geo_et($from), to_et: fn::geo_et($to), bucket: $bucket,
        total_visits: $n, total_in_window: array::len($all),
        home_counts: {
            home: array::len(array::filter($rows, |$r| $r.at_home = true)),
            away: array::len(array::filter($rows, |$r| $r.at_home = false AND !$r.home_unknown)),
            unknown: array::len(array::filter($rows, |$r| $r.home_unknown))
        },
        location_stats: IF $scope.include_locations = true THEN fn::geo_location_rows($src, $rows.id) ELSE NONE END,
        total_time_hm: fn::geo_hm(math::sum($rows.duration_s) ?? 0),
        overnights: array::len(array::filter($rows, |$r| $r.overnight)),
        late_nights: array::len(array::filter($rows, |$r| $r.late)),
        night_events: array::len(array::filter($rows, |$r| $r.night_event)),
        late_starts: array::len(array::filter($rows, |$r| $r.late_start)),
        days_with_visits: array::len($days), places: array::len($places),
        rows: (SELECT * OMIT location, start_local, end_local FROM $rows ORDER BY start_et LIMIT $limit),
        truncated: $n > $limit,
        series: (SELECT *, fn::geo_hm(total_s) AS total_hm FROM $series),
        days: $days, grid: $grid,
        durations: array::map($bins, |$b| { bin: $b[2], n: array::len(array::filter($rows, |$r| $r.duration_s >= $b[0] AND $r.duration_s < $b[1])) }),
        arrivals: (SELECT start_et, arrive_h, leave_h, duration_hm, address, google_place_name FROM $rows ORDER BY start_et LIMIT 5000),
        top_places: (SELECT loc_key, visits, fn::geo_hm(total_s) AS total_hm, total_s, overnights, late_nights,
                            array::first(array::filter(addrs, |$x| $x != NONE)) AS address,
                            array::first(array::filter(gnames, |$x| $x != NONE)) AS google_place_name,
                            array::first(array::filter(links, |$x| $x != NONE)) AS map_link
                     FROM $places ORDER BY visits DESC LIMIT 50)
    };
} COMMENT 'Scoped visits: filters (time, hours, weekdays, places, radius, home, types, stay length, overnight, late) and the series, calendar, grid, durations, arrivals and top places for the charts';

DEFINE FUNCTION OVERWRITE fn::geo_location_choices($src: record<geo_source>) {
    RETURN SELECT loc_key, address, google_place_name, place_name, google_address, visits, lat, lng, map_link
           FROM geo_location_stats WHERE source = $src ORDER BY visits DESC;
} COMMENT 'Every visited location for the scope bar picker: real address first, Google name beside it, visit count';
