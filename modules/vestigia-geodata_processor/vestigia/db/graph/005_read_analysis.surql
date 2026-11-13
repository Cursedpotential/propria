-- Timeline graph, fresh build: the analysis reads (scope query, events, trips, overnights, late nights, monthly, hour grid, cells).
-- Byline: Claude Code · Fable 5.1 · 2026-11-11; Claude Code · Opus · 2026-11-13
-- Reads now take their scope from fn::scope (023): options export / person / format, never $subject or fn::export_sha().
-- NS analysis, DB geo2. Needs 001-004 and the builders (derived{}, followed_by, trips_to, location labels).
-- Ported from the old fn::geo_query, geo_events, geo_trips, geo_trip_legs, geo_overnights, geo_late_night, geo_monthly,
-- geo_hour_grid, geo_unique_cells (read 2026-11-10 23:20). Every read takes options; nothing is stored; distances and
-- times are formatted on the way out through one bound closure per call (learn/schema-management/computed-data/closures),
-- so the same function serves miles or km, h/m or clock time: options units ('mi' | 'km', default mi) and clock ('hm' | 'hhmm').

USE NS analysis DB geo2;

DEFINE FUNCTION OVERWRITE fn::fmt($o: option<object>) {
    LET $units = $o.units ?? 'mi';
    LET $clock = $o.clock ?? 'hm';
    RETURN {
        dist: IF $units = 'km' THEN |$m: any| IF $m = NONE THEN NONE ELSE math::fixed($m / 1000f, 2) END
                                 ELSE |$m: any| IF $m = NONE THEN NONE ELSE math::fixed($m / 1609.344f, 2) END END,
        dur:  IF $clock = 'hhmm' THEN |$s: any| IF $s = NONE THEN NONE ELSE string::concat(string::repeat('0', 2 - string::len(<string> math::floor($s / 3600))), <string> math::floor($s / 3600), ':', string::repeat('0', 2 - string::len(<string> math::floor($s % 3600 / 60))), <string> math::floor($s % 3600 / 60)) END
                                 ELSE |$s: any| IF $s = NONE THEN NONE ELSE fn::hm(<int> $s) END END,
        units: $units, clock: $clock };
} COMMENT 'The output formatters for one call as closures: dist(metres) -> miles or km, dur(seconds) -> "3h 20m" or "03:20". Options: units (mi | km), clock (hm | hhmm)';

-- ---------------------------------------------------------------- the scoped query behind the Visits, Places, Overnights, Late and Charts tabs
DEFINE FUNCTION OVERWRITE fn::query($scope: object, $o: option<object>) {
    -- $o carries the export / person / format (the wrapper passes the source here, so $scope is echoed back unchanged)
    LET $xs = fn::scope(object::extend($scope, $o ?? {})).exports;
    LET $src = (SELECT time::min(first_start) AS first_start, time::max(last_end) AS last_end FROM export WHERE record::id(id) INSIDE $xs GROUP ALL)[0];
    LET $from = <datetime> ($scope.from ?? $src.first_start ?? d'2000-01-01T00:00:00Z');
    LET $to = <datetime> ($scope.to ?? ($src.last_end ?? time::now()) + 1d);
    LET $bucket = $scope.bucket ?? 'month';
    LET $limit = $scope.limit ?? 2000;
    LET $f = fn::fmt($scope);
    LET $near_m = IF $scope.near != NONE THEN $scope.near.miles * 1609.344f ELSE NONE END;
    LET $near_pt = IF $scope.near != NONE THEN <geometry<point>> [<float> $scope.near.lng, <float> $scope.near.lat] ELSE NONE END;
    -- The radius picks spots through the SPATIAL index on location.point (geo::distance in WHERE), then keeps their visits.
    LET $near_spots = IF $near_pt != NONE THEN (SELECT VALUE id FROM location WHERE geo::distance(point, $near_pt) <= $near_m) ELSE NONE END;
    LET $all = array::flatten(array::map($xs, |$x: string| (SELECT id, start, end, start_et, end_et, derived.duration_s ?? duration_s AS duration_s, duration_hm, semantic AS type,
                      derived.local_weekday ?? weekday AS weekday, derived.local_hour ?? hour AS hour, out AS loc,
                      derived.local_arrive_h AS arrive_h, derived.local_leave_h AS leave_h, derived.local_date AS day,
                      derived.overnight = true AS overnight, derived.overnight_home = true AS overnight_home, derived.home_unknown = true AS home_unknown,
                      derived.late_night = true AS late, derived.night_event = true AS night_event, derived.late_start = true AS late_start, derived.at_home = true AS at_home,
                      out.key AS loc_key, address, place_name, google_place_name, google_place_url, map_link, derived.home_address AS home_address,
                      derived.home_distance_m AS home_distance_m, (point ?? out.point).coordinates[1] AS lat, (point ?? out.point).coordinates[0] AS lng, point ?? out.point AS location,
                      IF $bucket = 'day' THEN derived.local_date ELSE IF $bucket = 'week' THEN derived.local_week ELSE IF $bucket = 'month' THEN derived.local_month
                         ELSE fn::bucket(fn::local(start), $bucket) END AS bucket
               FROM visited:[$x, $from]..[$x, $to] WHERE level = 0)));
    LET $hf = $scope.hour_from; LET $ht = $scope.hour_to;
    LET $rows = array::filter($all, |$r: any| (
        ($scope.loc_keys = NONE OR array::len($scope.loc_keys) = 0 OR $r.loc_key INSIDE $scope.loc_keys)
        AND ($scope.weekdays = NONE OR array::len($scope.weekdays) = 0 OR $r.weekday INSIDE $scope.weekdays)
        AND ($scope.types = NONE OR array::len($scope.types) = 0 OR $r.type INSIDE $scope.types)
        AND ($near_spots = NONE OR $r.loc INSIDE $near_spots)
        AND ($scope.home = NONE OR $scope.home = 'any' OR $scope.home = 'only' AND $r.at_home OR $scope.home = 'exclude' AND !$r.at_home)
        AND ($scope.min_s = NONE OR $r.duration_s >= $scope.min_s) AND ($scope.max_s = NONE OR $r.duration_s <= $scope.max_s)
        AND ($scope.overnight_only != true OR $r.overnight) AND ($scope.late_only != true OR $r.late) AND ($scope.night_event_only != true OR $r.night_event)
        AND ($scope.overnight_home_only != true OR $r.overnight_home) AND ($scope.home_unknown_only != true OR $r.home_unknown) AND ($scope.late_start_only != true OR $r.late_start)
        AND ($hf = NONE OR $ht = NONE OR (IF $hf <= $ht THEN $r.arrive_h >= $hf AND $r.arrive_h < $ht ELSE $r.arrive_h >= $hf OR $r.arrive_h < $ht END))));
    LET $n = array::len($rows);
    LET $series = SELECT bucket, count() AS visits, math::sum(duration_s) AS total_s, count(overnight_home = true) AS overnight_home, count(overnight = true) AS overnight_away,
                         count(late = true) AS late_nights, count(night_event = true) AS night_events, count(late_start = true) AS late_starts, array::len(array::distinct(loc_key)) AS places
                  FROM $rows GROUP BY bucket ORDER BY bucket;
    LET $days = SELECT day, weekday, count() AS visits, math::sum(duration_s) AS total_s FROM $rows GROUP BY day, weekday ORDER BY day;
    LET $grid = SELECT weekday, hour, count() AS n FROM $rows GROUP BY weekday, hour;
    LET $durations = SELECT (IF duration_s < 900 THEN '<15m' ELSE IF duration_s < 3600 THEN '15m-1h' ELSE IF duration_s < 14400 THEN '1-4h' ELSE IF duration_s < 43200 THEN '4-12h' ELSE '12h+' END) AS bin, count() AS n FROM $rows GROUP BY bin;
    LET $top = SELECT loc_key, count() AS visits, math::sum(duration_s) AS total_s, count(overnight = true) AS overnights, count(late = true) AS late_nights,
                      array::first(address) AS address, array::first(google_place_name) AS google_place_name, array::first(map_link) AS map_link
               FROM $rows GROUP BY loc_key ORDER BY visits DESC LIMIT 50;
    RETURN { scope: $scope, from_et: fn::et($from), to_et: fn::et($to), bucket: $bucket, units: $f.units,
             total_visits: $n, total_in_window: array::len($all), total_time_hm: $f.dur(math::sum($rows.duration_s) ?? 0),
             overnights: array::len(array::filter($rows, |$r: any| $r.overnight)), late_nights: array::len(array::filter($rows, |$r: any| $r.late)),
             night_events: array::len(array::filter($rows, |$r: any| $r.night_event)), late_starts: array::len(array::filter($rows, |$r: any| $r.late_start)),
             days_with_visits: array::len($days), places: array::len(array::distinct($rows.loc_key)), truncated: $n > $limit,
             rows: (SELECT id, start_et, end_et, duration_s, duration_hm, type, weekday, hour, arrive_h, leave_h, overnight, overnight_home, home_unknown, late, night_event, late_start, at_home,
                           loc_key, address, place_name, google_place_name, google_place_url, map_link, home_address, $f.dist(home_distance_m) AS home_distance_mi, lat, lng, bucket
                    FROM array::slice($rows, 0, $limit)),
             series: (SELECT *, $f.dur(total_s) AS total_hm FROM $series),
             days: $days, grid: $grid, durations: $durations,
             arrivals: (SELECT start_et, arrive_h, leave_h, duration_hm, address, google_place_name FROM array::slice($rows, 0, $limit)),
             top_places: (SELECT *, $f.dur(total_s) AS total_hm FROM $top) };
} COMMENT 'The scoped visit query over the exports in scope (export / person / format in $o or $scope; every export when none): dates, bucket, hours, weekdays, places (loc_keys), near{lat, lng, miles}, home (any | only | exclude), types, min_s/max_s, the night flags, limit; options units and clock. Returns rows, series by bucket, days, weekday x hour grid, duration bins, arrivals, top places. Top-level visits only';

-- ---------------------------------------------------------------- events: the flat timeline under the map (visits, trips, tracks in time order)
DEFINE FUNCTION OVERWRITE fn::events_between($from: datetime, $to: datetime, $limit: int, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $v = array::flatten(array::map($xs, |$x: string| (SELECT id, string::concat(time::format(fn::local(start), '%Y%m%d_%H%M'), IF level = 0 THEN '_V' ELSE '_V1' END) AS code, 'visit' AS kind, level, start, end, start_et, end_et, date AS date_local, weekday,
                    duration_s, duration_hm, semantic AS type, place_name, address, map_link, google_place_name AS google_place, google_address, google_place_url,
                    (point ?? out.point).coordinates[1] AS lat, (point ?? out.point).coordinates[0] AS lng, NONE AS from_place, NONE AS from_address, NONE AS distance_m, NONE AS points,
                    derived.at_home AS at_home, derived.home_address AS home_address, derived.home_distance_m AS home_distance_m, derived.home_unknown AS home_unknown,
                    derived.night_event AS night_event, derived.overnight AS overnight, derived.late_night AS late_night, derived.late_start AS late_start
             FROM visited:[$x, $from]..[$x, $to])));
    -- Trips: one literal record-id range per trip table and export (4.0.1's type::range takes one argument, so the
    -- old type::range($t, a, b) form failed on every call), then one read of those ids.
    LET $trip_ids = array::flatten(array::map($xs, |$x: string| array::concat(
        array::concat((SELECT VALUE id FROM driving_to:[$x, $from]..[$x, $to]), (SELECT VALUE id FROM walking_to:[$x, $from]..[$x, $to])),
        array::concat((SELECT VALUE id FROM cycling_to:[$x, $from]..[$x, $to]), (SELECT VALUE id FROM travelled_to:[$x, $from]..[$x, $to])))));
    LET $trips = (SELECT id, string::concat(time::format(fn::local(start), '%Y%m%d_%H%M'), '_A') AS code, 'activity' AS kind, 0 AS level, start, end, start_et, end_et, date AS date_local, time::format(fn::local(start), '%A') AS weekday,
                    duration_s, duration_hm, mode AS type, end_place_name AS place_name, end_address AS address, end_map_link AS map_link, NONE AS google_place, NONE AS google_address, NONE AS google_place_url,
                    (to_point ?? out.point).coordinates[1] AS lat, (to_point ?? out.point).coordinates[0] AS lng, start_place_name AS from_place, start_address AS from_address, distance_m, NONE AS points,
                    NONE AS at_home, NONE AS home_address, NONE AS home_distance_m, NONE AS home_unknown,
                    derived.night_event AS night_event, derived.overnight AS overnight, derived.late_night AS late_night, derived.late_start AS late_start
             FROM $trip_ids);
    LET $p = array::flatten(array::map($xs, |$x: string| (SELECT id, string::concat(time::format(fn::local(derived.first_fix ?? start), '%Y%m%d_%H%M'), '_P') AS code, 'path' AS kind, 0 AS level, derived.first_fix ?? start AS start, derived.last_fix ?? end AS end,
                    start_et, end_et, date AS date_local, time::format(fn::local(derived.first_fix ?? start), '%A') AS weekday, derived.duration_s AS duration_s, fn::hm(derived.duration_s ?? 0) AS duration_hm,
                    'path' AS type, NONE AS place_name, NONE AS address, NONE AS map_link, NONE AS google_place, NONE AS google_address, NONE AS google_place_url, NONE AS lat, NONE AS lng,
                    NONE AS from_place, NONE AS from_address, derived.distance_m AS distance_m, point_count AS points,
                    NONE AS at_home, NONE AS home_address, NONE AS home_distance_m, NONE AS home_unknown,
                    derived.night_event AS night_event, derived.overnight AS overnight, derived.late_night AS late_night, derived.late_start AS late_start
             FROM track:[$x, $from]..[$x, $to])));
    LET $all = array::concat(array::concat($v, $p), $trips);
    LET $sorted = array::slice((SELECT * FROM $all ORDER BY start), 0, $limit);
    RETURN (SELECT *, IF distance_m != NONE THEN math::fixed(distance_m / 1609.344f, 2) ELSE NONE END AS distance_mi,
                   IF home_distance_m != NONE THEN math::fixed(home_distance_m / 1609.344f, 1) ELSE NONE END AS home_distance_mi OMIT distance_m, home_distance_m FROM $sorted);
} COMMENT 'Every visit, trip and track of the exports in scope ($o: export / person / format) starting in [from, to) as one flat list in time order, each with a readable code (YYYYMMDD_HHMM_V | _V1 | _A | _P), labels, night flags, home';

-- ---------------------------------------------------------------- the trip graph (Trips tab) and its legs
DEFINE FUNCTION OVERWRITE fn::trips($opts: option<object>) {
    LET $o = $opts ?? {};
    LET $f = fn::fmt($o);
    LET $xs = fn::scope($o).exports;
    LET $edges = SELECT in.out AS a, out.out AS b, count() AS trips, math::mean(gap_s) AS mean_s, math::median(gap_s) AS median_s, math::mean(distance_m) AS mean_m,
                        time::min(in.end) AS first, time::max(in.end) AS last
                 FROM followed_by WHERE record::id(id)[0] INSIDE $xs AND ($o.include_same = true OR same_place = false) AND ($o.from = NONE OR in.end >= $o.from) AND ($o.to = NONE OR in.end < $o.to)
                                        AND ($o.max_hours = NONE OR gap_s <= $o.max_hours * 3600) GROUP BY a, b;
    LET $left = object::from_entries((SELECT VALUE [<string> a, n] FROM (SELECT a, math::sum(trips) AS n FROM $edges GROUP BY a)));
    LET $rows = SELECT a.key AS from_key, b.key AS to_key, trips, math::fixed(trips * 100f / $left[<string> a], 1) AS share_pct,
                       <int> math::round(mean_s) AS avg_s, $f.dur(<int> math::round(mean_s)) AS avg_hm, <int> math::round(median_s) AS median_s, $f.dur(<int> math::round(median_s)) AS median_hm,
                       $f.dist(mean_m) AS avg_mi, fn::et(first) AS first_et, fn::et(last) AS last_et,
                       a.labels.address AS from_address, a.labels.google_place_name ?? a.labels.place_name AS from_place,
                       b.labels.address AS to_address, b.labels.google_place_name ?? b.labels.place_name AS to_place, fn::map_link(b.point) AS to_map_link
                FROM $edges WHERE trips >= ($o.min_trips ?? 1) ORDER BY trips DESC, from_key, to_key;
    RETURN { legs: math::sum($edges.trips) ?? 0, places_left: array::len(object::keys($left)), edges: array::len($rows),
             rows: IF $o.limit = 0 THEN $rows ELSE array::slice($rows, 0, $o.limit ?? 500) END };
} COMMENT 'The trip graph from the followed_by legs of the exports in scope in any dates: spot -> spot with trips, share of all departures from the start spot, average and median time between, average distance, first and last. Options: export / person / format (every export when none), from, to, max_hours, include_same, min_trips, limit (0 = all), units, clock. Read-only';

DEFINE FUNCTION OVERWRITE fn::trip_legs($opts: option<object>) {
    LET $o = $opts ?? {};
    LET $f = fn::fmt($o);
    LET $xs = fn::scope($o).exports;
    RETURN (SELECT record::id(id) AS seq, in.out.key AS from_key, out.out.key AS to_key, in AS from_visit, out AS to_visit, in.end AS depart_utc, out.start AS arrive_utc, gap_s AS between_s,
                   $f.dist(distance_m) AS miles, fn::et(in.end) AS depart_et, fn::et(out.start) AS arrive_et, $f.dur(gap_s) AS between_hm,
                   in.out.labels.address AS from_address, in.out.labels.google_place_name ?? in.out.labels.place_name AS from_place,
                   out.out.labels.address AS to_address, out.out.labels.google_place_name ?? out.out.labels.place_name AS to_place, fn::map_link(out.out.point) AS to_map_link
            FROM followed_by WHERE record::id(id)[0] INSIDE $xs AND ($o.from = NONE OR in.end >= $o.from) AND ($o.to = NONE OR in.end < $o.to)
                                   AND ($o.from_key = NONE OR in.out.key = $o.from_key) AND ($o.to_key = NONE OR out.out.key = $o.to_key)
                                   AND ($o.include_same = true OR same_place = false) AND ($o.max_hours = NONE OR gap_s <= $o.max_hours * 3600)
            ORDER BY depart_utc LIMIT $o.limit ?? 2000);
} COMMENT 'Legs (visit -> next visit) of the exports in scope in time order: both spots with labels, both visits, depart and arrive (UTC and Eastern), time between, distance. Options: export / person / format (every export when none), from, to, from_key, to_key (one edge), max_hours, include_same, limit, units, clock';

-- ---------------------------------------------------------------- overnights, late nights, monthly, hour grid, cells
DEFINE FUNCTION OVERWRITE fn::overnights($away_only: option<bool>, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    RETURN (SELECT start_et, end_et, duration_hm, semantic AS type, address, place_name, google_place_name, google_address, google_place_url, map_link,
                   derived.home_address AS home_address, derived.home_distance_mi AS home_distance_mi, derived.at_home AS at_home, id AS of
            FROM visited WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND (derived.overnight = true OR derived.overnight_home = true) AND ($away_only != true OR derived.overnight = true) ORDER BY start);
} COMMENT 'Visits of the exports in scope ($o: export / person / format; every export when none) that span the night, at home or away (away_only = true drops the home nights), in time order';

DEFINE FUNCTION OVERWRITE fn::late_nights($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $v = SELECT 'visit' AS kind, start, start_et, end_et, duration_hm AS duration, semantic AS type, address, place_name, google_place_name, map_link, id AS record FROM visited WHERE record::id(id)[0] INSIDE $xs AND level = 0 AND derived.late_night = true;
    LET $t = |$tb: string| (SELECT 'activity' AS kind, start, start_et, end_et, duration_hm AS duration, mode AS type, end_address AS address, end_place_name AS place_name, NONE AS google_place_name, end_map_link AS map_link, id AS record FROM type::table($tb) WHERE record::id(id)[0] INSIDE $xs AND derived.late_night = true);
    RETURN (SELECT * OMIT start FROM array::concat(array::concat($v, $t('driving_to')), array::concat($t('walking_to'), array::concat($t('cycling_to'), $t('travelled_to')))) ORDER BY start);
} COMMENT 'Visits and trips of the exports in scope ($o: export / person / format) with late-night time (the late_night rule), in time order';

-- fn::monthly moved to 009_review_fixes.surql (reads the stored visits_by_month view, fills empty months)

DEFINE FUNCTION OVERWRITE fn::hour_grid($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    RETURN (SELECT weekday, hour, count() AS n FROM visited WHERE record::id(id)[0] INSIDE $xs AND level = 0 GROUP BY weekday, hour);
} COMMENT 'Visits of the exports in scope ($o: export / person / format) by weekday and Eastern hour of arrival';

DEFINE FUNCTION OVERWRITE fn::cells($min_points: option<int>, $o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $g = SELECT fn::key4(point) AS cell4, count() AS points, time::min(time) AS first, time::max(time) AS last FROM track_point WHERE record::id(id)[0] INSIDE $xs GROUP BY cell4;
    RETURN (SELECT cell4, type::record('location', cell4).labels.address AS address, type::record('location', cell4).labels.place_name AS place_name,
                   fn::map_link(type::record('address', cell4).request) AS map_link, points, fn::et(first) AS first_et, fn::et(last) AS last_et
            FROM $g WHERE points >= ($min_points ?? 6) ORDER BY points DESC);
} COMMENT 'Unique 4-decimal cells of the GPS fixes of the exports in scope ($o: export / person / format) with at least min_points fixes (default 6): count, first and last seen, the address when the cell is a known spot';

-- ---------------------------------------------------------------- compatibility wrappers for the Platform API (the source id is the export sha256)
DEFINE FUNCTION OVERWRITE fn::geo_query($src: record, $scope: object) { RETURN fn::query($scope, { export: record::id($src) }); } COMMENT 'API wrapper: fn::query for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_events($src: record, $from: datetime, $to: datetime, $limit: int) { RETURN fn::events_between($from, $to, $limit, { export: record::id($src) }); } COMMENT 'API wrapper: fn::events_between for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_trips($src: record, $opts: option<object>) { RETURN fn::trips(object::extend($opts ?? {}, { export: record::id($src) })); } COMMENT 'API wrapper: fn::trips for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_trip_legs($src: record, $opts: option<object>) { RETURN fn::trip_legs(object::extend($opts ?? {}, { export: record::id($src) })); } COMMENT 'API wrapper: fn::trip_legs for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_overnights($src: record, $away_only: option<bool>) { RETURN fn::overnights($away_only, { export: record::id($src) }); } COMMENT 'API wrapper: fn::overnights for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_late_night($src: record) { RETURN fn::late_nights({ export: record::id($src) }); } COMMENT 'API wrapper: fn::late_nights for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_monthly($src: record) { RETURN fn::monthly({ export: record::id($src) }); } COMMENT 'API wrapper: fn::monthly for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_hour_grid($src: record) { RETURN fn::hour_grid({ export: record::id($src) }); } COMMENT 'API wrapper: fn::hour_grid for the export named by the source id';
DEFINE FUNCTION OVERWRITE fn::geo_unique_cells($src: record, $min_points: option<int>) { RETURN fn::cells($min_points, { export: record::id($src) }); } COMMENT 'API wrapper: fn::cells for the export named by the source id';
