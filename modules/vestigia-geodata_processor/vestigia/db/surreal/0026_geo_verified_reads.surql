-- Geo Verified-location compatibility projection for the current geo read routes.
-- Canonical assignments live in analysis/geo2; the Platform API passes a validated revision snapshot.
-- Read-only: no raw records, provider caches, home anchors or derived materializations are changed.
USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_basis_assignment($src: record<geo_source>, $id: record, $role: string, $o: object) {
    IF $o.location_basis = 'recorded' { RETURN NONE; };
    LET $parts = record::id($id);
    LET $kind = IF record::tb($id) = 'geo_visit' THEN 'visit' ELSE IF record::tb($id) = 'geo_activity' THEN 'activity' ELSE IF record::tb($id) = 'geo_point' THEN 'point' ELSE '' END;
    IF $kind = '' OR $parts[0] != record::id($src) { RETURN NONE; };
    LET $key = $kind + ':' + <string> $parts[1] + (IF $kind = 'point' THEN ':' + <string> $parts[2] ELSE '' END);
    RETURN $o.verified_assignments[record::id($src)][$key][$role] ?? NONE;
} COMMENT 'Read one server-validated assignment for a real source occurrence and role; Recorded ignores assignments, absence falls back to source location. No writes';

DEFINE FUNCTION OVERWRITE fn::geo_basis_visit($v: record<geo_visit>, $o: object) {
    LET $d = (SELECT *, of.location AS source_point, of.semantic_type AS source_semantic_type,
        of.start_utc AS source_start_utc, of.end_utc AS source_end_utc, home.address AS source_home_address,
        place.location AS source_group_point FROM ONLY type::record('geo_visit_d', record::id($v)));
    LET $a = fn::geo_basis_assignment($d.source, $v, 'location', $o);
    LET $origin = IF $o.location_basis = 'recorded' THEN NONE ELSE $o.verified_place_origins[record::id($d.source)].loc_keys[$d.loc_key] ?? NONE END;
    RETURN fn::geo_basis_visit_entry($v, $d, $a, $origin, {
        location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0, rules: $o.rules
    });
} COMMENT 'Effective visit wrapper for individual callers. Resolves exact validated assignment/origin and passes only one entry plus small basis metadata to the pure projector';

DEFINE FUNCTION OVERWRITE fn::geo_basis_visit_entry($v: record<geo_visit>, $d: object, $a: option<object>, $origin: option<object>, $o: object) {
    LET $recorded = { point: ($d.source_point ?? $v.location).coordinates, loc_key: $d.loc_key, address: $d.address,
        place_name: $d.place_name, google_place_name: $d.google_place_name, place: $d.place };
    IF $a = NONE {
        RETURN object::extend($d, { effective_point: $d.source_point ?? $v.location, effective_place: $origin,
            effective_group_point: IF $origin = NONE THEN $d.source_group_point ?? $d.place.location ?? $d.source_point ?? $v.location ELSE <geometry<point>> $origin.point END,
            loc_key: IF $origin = NONE THEN $d.loc_key ELSE <string> $origin.place_id END,
            verified_location: NONE,
            recorded_location: $recorded, location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
    };
    LET $point = <geometry<point>> $a.point;
    LET $home_point = $d.source_home_point ?? $d.home.address_location ?? $d.home.location;
    LET $at_home = IF $home_point = NONE THEN NONE ELSE fn::geo_same_place($point, $home_point) END;
    LET $distance = IF $home_point = NONE THEN NONE ELSE geo::distance($point, $home_point) END;
    LET $labels = fn::geo_labels($d.start_local, $d.end_local, $at_home, $o.resolved_rules ?? fn::geo_rules($o.rules));
    RETURN object::extend(object::extend($d, $labels), {
        effective_point: $point, effective_group_point: $point, effective_place: $a, loc_key: <string> $a.place_id,
        address: $a.address ?? $a.label, place_name: $a.label, map_link: fn::geo_map_link($point),
        at_home: $at_home, home_distance_m: $distance,
        home_distance_mi: IF $distance = NONE THEN NONE ELSE math::fixed($distance / 1609.344, 2) END,
        verified_location: $a, recorded_location: $recorded,
        location_basis: 'verified', verification_revision: $o.verification_revision ?? 0
    });
} COMMENT 'Effective visit projection: preserve raw/provider associations, overlay an explicit verified place and recalculate home/night labels without changing a source occurrence or its duration';

DEFINE FUNCTION OVERWRITE fn::geo_basis_spatial_row($src: record<geo_source>, $row: object, $kind: string, $o: object) {
    LET $a = fn::geo_basis_assignment($src, $row.id, 'location', $o);
    IF $kind = 'visit' {
        LET $d = fn::geo_basis_visit($row.id, $o);
        RETURN object::extend($row, { lat: $d.effective_point.coordinates[1], lng: $d.effective_point.coordinates[0],
            loc_key: $d.loc_key, address: $d.address, place_name: $d.place_name, map_link: $d.map_link,
            at_home: $d.at_home, home_distance_mi: $d.home_distance_mi, overnight: $d.overnight,
            overnight_home: $d.overnight_home, night_event: $d.night_event, late_night: $d.late_night, late_start: $d.late_start, home_unknown: $d.home_unknown, effective_place: $d.effective_place, verified_location: $d.verified_location, recorded_location: $d.recorded_location,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
    };
    IF $kind = 'point' {
        RETURN object::extend($row, { recorded_location: { point: [$row.lng, $row.lat], address: $row.address, place_name: $row.place_name },
            verified_location: $a, effective_place: $a, location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0,
            lng: IF $a = NONE THEN $row.lng ELSE $a.point[0] END, lat: IF $a = NONE THEN $row.lat ELSE $a.point[1] END,
            address: $a.address ?? $a.label ?? $row.address, place_name: $a.label ?? $row.place_name,
            map_link: IF $a = NONE THEN $row.map_link ELSE fn::geo_map_link(<geometry<point>> $a.point) END });
    };
    IF $kind = 'activity' {
        LET $start = fn::geo_basis_assignment($src, $row.id, 'start', $o);
        LET $end = fn::geo_basis_assignment($src, $row.id, 'end', $o);
        RETURN object::extend($row, { recorded_location: { start: $row.start, end: $row.end, start_address: $row.start_address, end_address: $row.end_address },
            verified_location: { start: $start, end: $end }, effective_place: $end, from_effective_place: $start, effective_start_place: $start, location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0,
            start: $start.point ?? $row.start, end: $end.point ?? $row.end,
            start_address: $start.address ?? $start.label ?? $row.start_address, start_place_name: $start.label ?? $row.start_place_name,
            end_address: $end.address ?? $end.label ?? $row.end_address, end_place_name: $end.label ?? $row.end_place_name,
            start_map_link: IF $start = NONE THEN $row.start_map_link ELSE fn::geo_map_link(<geometry<point>> $start.point) END,
            end_map_link: IF $end = NONE THEN $row.end_map_link ELSE fn::geo_map_link(<geometry<point>> $end.point) END });
    };
    RETURN $row;
} COMMENT 'Effective visit, point or activity endpoint labels and coordinates for map/table rows; original coordinates remain in recorded_location and originals/providers are not mutated';

DEFINE FUNCTION OVERWRITE fn::geo_basis_query_row($src: record<geo_source>, $raw_d: object, $a: option<object>, $origin: option<object>, $meta: object) {
    LET $v = $raw_d.of;
    LET $d = fn::geo_basis_visit_entry($v, $raw_d, $a, $origin, $meta);
    RETURN { id: $v, start_local: $d.start_local, end_local: $d.end_local, start_et: fn::geo_et($d.start_local),
                 end_et: fn::geo_et($d.end_local), duration_s: $d.duration_s, duration_hm: $d.duration_hm,
                 type: $d.source_semantic_type ?? 'UNKNOWN', weekday: $d.weekday, hour: $d.hour_local,
                 arrive_h: $d.hour_local + time::minute($d.start_local) / 60.0,
                 leave_h: time::hour($d.end_local) + time::minute($d.end_local) / 60.0,
                 overnight: $d.overnight, overnight_home: $d.overnight_home = true, home_unknown: $d.home_unknown = true, late: $d.late_night = true, night_event: $d.night_event = true,
                 late_start: $d.late_start = true, at_home: $d.at_home,
                 loc_key: $d.loc_key, address: $d.address, place_name: $d.place_name, google_place_name: $d.google_place_name,
                 google_place_url: $d.google_place_url, google_address: $d.google_address,
                 google_place_id: $d.source_google_place_id, visit_probability: $d.source_visit_probability, place_probability: $d.source_place_probability,
                 radar: $d.radar, radar_exact: $d.radar_exact, radar_match: $d.radar_match,
                 radar_request_m: $d.radar_request_m, radar_answer_m: $d.radar_answer_m,
                 map_link: $d.map_link, home_address: $d.source_home_address,
                 home_distance_mi: $d.home_distance_mi, lat: $d.effective_point.coordinates[1], lng: $d.effective_point.coordinates[0],
                 effective_place: $d.effective_place, verified_location: $d.verified_location, recorded_location: $d.recorded_location, location_basis: $d.location_basis, verification_revision: $d.verification_revision,
                 location: $d.effective_point, basis_record: $d, bucket: fn::geo_bucket($d.start_local, $meta.bucket ?? 'month') };
} COMMENT 'Format one explicitly affected or exact-origin visit using its already loaded source object and tiny assignment/origin metadata; no source queries or registry-map copies';

DEFINE FUNCTION OVERWRITE fn::geo_effective_query($src: record<geo_source>, $scope: object) {
    LET $sha = record::id($src);
    LET $from = <datetime> ($scope.from ?? $src.first_start ?? d'2000-01-01T00:00:00Z');
    LET $to = <datetime> ($scope.to ?? (($src.last_end ?? time::now()) + 1d));
    LET $bucket = $scope.bucket ?? 'month';
    LET $limit = $scope.limit ?? 2000;
    LET $near_m = IF $scope.near != NONE THEN $scope.near.miles * 1609.344 ELSE NONE END;
    LET $near_pt = IF $scope.near != NONE THEN <geometry<point>> [<float> $scope.near.lng, <float> $scope.near.lat] ELSE NONE END;
    LET $hf = $scope.hour_from;
    LET $ht = $scope.hour_to;
    -- Fetch the source and derived fields once, not one SELECT/dereference per field per occurrence.
    LET $raw = SELECT *, of.location AS source_point, of.semantic_type AS source_semantic_type,
        of.place_id AS source_google_place_id, of.visit_probability AS source_visit_probability, of.place_probability AS source_place_probability,
        of.start_utc AS source_start_utc, of.end_utc AS source_end_utc,
        home.address AS source_home_address, (home.address_location ?? home.location) AS source_home_point,
        place.location AS source_group_point
        FROM geo_visit_d WHERE source = $src AND level0 = true AND of.start_utc >= $from AND of.start_utc < $to;
    LET $window_n = array::len($raw);
    LET $stable = SELECT * FROM $raw WHERE
        ($scope.weekdays = NONE OR array::len($scope.weekdays) = 0 OR weekday IN $scope.weekdays)
        AND ($scope.types = NONE OR array::len($scope.types) = 0 OR (source_semantic_type ?? 'UNKNOWN') IN $scope.types)
        AND ($scope.min_s = NONE OR duration_s >= $scope.min_s)
        AND ($scope.max_s = NONE OR duration_s <= $scope.max_s)
        AND ($hf = NONE OR $ht = NONE OR (IF $hf <= $ht THEN hour_local + time::minute(start_local) / 60.0 >= $hf AND hour_local + time::minute(start_local) / 60.0 < $ht ELSE hour_local + time::minute(start_local) / 60.0 >= $hf OR hour_local + time::minute(start_local) / 60.0 < $ht END));
    LET $assignments = $scope.verified_assignments[$sha] ?? {};
    LET $origins = $scope.verified_place_origins[$sha].loc_keys ?? {};
    LET $meta = { location_basis: $scope.location_basis ?? 'verified', verification_revision: $scope.verification_revision ?? 0,
        bucket: $bucket, rules: $scope.rules, resolved_rules: fn::geo_rules($scope.rules) };
    LET $affected = SELECT VALUE fn::geo_basis_query_row($src, $this,
        $assignments['visit:' + <string> record::id(of)[1]].location ?? NONE,
        $origins[loc_key] ?? NONE, $meta) FROM $stable WHERE ($meta.location_basis != 'recorded' AND ($assignments['visit:' + <string> record::id(of)[1]].location != NONE OR $origins[loc_key] != NONE));
    LET $native = SELECT *, source_point AS effective_point, (source_group_point ?? source_point) AS effective_group_point,
        NONE AS effective_place, NONE AS verified_location,
        { point: source_point.coordinates, loc_key: loc_key, address: address, place_name: place_name, google_place_name: google_place_name, place: place } AS recorded_location,
        $meta.location_basis AS location_basis, $meta.verification_revision AS verification_revision
        FROM $stable WHERE !($meta.location_basis != 'recorded' AND ($assignments['visit:' + <string> record::id(of)[1]].location != NONE OR $origins[loc_key] != NONE))
        AND ($scope.loc_keys = NONE OR array::len($scope.loc_keys) = 0 OR loc_key IN $scope.loc_keys)
        AND ($near_pt = NONE OR geo::distance(source_point, $near_pt) <= $near_m)
        AND ($scope.home = NONE OR $scope.home = 'any' OR ($scope.home = 'only' AND at_home = true) OR ($scope.home = 'exclude' AND at_home = false AND home_unknown != true) OR ($scope.home = 'unknown' AND home_unknown = true))
        AND ($scope.overnight_only != true OR overnight = true)
        AND ($scope.late_only != true OR late_night = true)
        AND ($scope.night_event_only != true OR night_event = true)
        AND ($scope.overnight_home_only != true OR overnight_home = true)
        AND ($scope.home_unknown_only != true OR home_unknown = true)
        AND ($scope.late_start_only != true OR late_start = true);
    LET $unchanged = SELECT VALUE { id: $this.of, start_local: $this.start_local, end_local: $this.end_local, start_et: time::format($this.start_local, '%Y-%m-%d %H:%M:%S'),
                 end_et: time::format($this.end_local, '%Y-%m-%d %H:%M:%S'), duration_s: $this.duration_s, duration_hm: $this.duration_hm,
                 type: $this.source_semantic_type ?? 'UNKNOWN', weekday: $this.weekday, hour: $this.hour_local,
                 arrive_h: $this.hour_local + time::minute($this.start_local) / 60.0,
                 leave_h: time::hour($this.end_local) + time::minute($this.end_local) / 60.0,
                 overnight: $this.overnight, overnight_home: $this.overnight_home = true, home_unknown: $this.home_unknown = true, late: $this.late_night = true, night_event: $this.night_event = true,
                 late_start: $this.late_start = true, at_home: $this.at_home,
                 loc_key: $this.loc_key, address: $this.address, place_name: $this.place_name, google_place_name: $this.google_place_name,
                 google_place_url: $this.google_place_url, google_address: $this.google_address,
                 google_place_id: $this.source_google_place_id, visit_probability: $this.source_visit_probability, place_probability: $this.source_place_probability,
                 radar: $this.radar, radar_exact: $this.radar_exact, radar_match: $this.radar_match,
                 radar_request_m: $this.radar_request_m, radar_answer_m: $this.radar_answer_m,
                 map_link: $this.map_link, home_address: $this.source_home_address,
                 home_distance_mi: $this.home_distance_mi, lat: $this.effective_point.coordinates[1], lng: $this.effective_point.coordinates[0],
                 effective_place: $this.effective_place, verified_location: $this.verified_location, recorded_location: $this.recorded_location, location_basis: $this.location_basis, verification_revision: $this.verification_revision,
                 location: $this.effective_point, basis_record: $this, bucket: IF $bucket = 'day' THEN time::format($this.start_local, '%Y-%m-%d')
                    ELSE IF $bucket = 'week' THEN time::format($this.start_local, '%G-W%V')
                    ELSE IF $bucket = 'quarter' THEN time::format($this.start_local, '%Y') + '-Q' + <string> ((time::month($this.start_local) + 2) / 3)
                    ELSE IF $bucket = 'year' THEN time::format($this.start_local, '%Y')
                    ELSE time::format($this.start_local, '%Y-%m') END } FROM $native;
    LET $all = array::concat($unchanged, $affected);
    LET $rows = SELECT * FROM $all WHERE
        ($scope.loc_keys = NONE OR array::len($scope.loc_keys) = 0 OR $this.loc_key IN $scope.loc_keys)
        AND ($scope.weekdays = NONE OR array::len($scope.weekdays) = 0 OR $this.weekday IN $scope.weekdays)
        AND ($scope.types = NONE OR array::len($scope.types) = 0 OR $this.type IN $scope.types)
        AND ($near_pt = NONE OR geo::distance($this.location, $near_pt) <= $near_m)
        AND ($scope.home = NONE OR $scope.home = 'any' OR ($scope.home = 'only' AND $this.at_home = true) OR ($scope.home = 'exclude' AND $this.at_home = false AND !$this.home_unknown) OR ($scope.home = 'unknown' AND $this.home_unknown))
        AND ($scope.min_s = NONE OR $this.duration_s >= $scope.min_s)
        AND ($scope.max_s = NONE OR $this.duration_s <= $scope.max_s)
        AND ($scope.overnight_only != true OR $this.overnight)
        AND ($scope.late_only != true OR $this.late)
        AND ($scope.night_event_only != true OR $this.night_event)
        AND ($scope.overnight_home_only != true OR $this.overnight_home)
        AND ($scope.home_unknown_only != true OR $this.home_unknown)
        AND ($scope.late_start_only != true OR $this.late_start)
        AND ($hf = NONE OR $ht = NONE OR (IF $hf <= $ht THEN $this.arrive_h >= $hf AND $this.arrive_h < $ht ELSE $this.arrive_h >= $hf OR $this.arrive_h < $ht END))
    ;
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
    LET $duration_values = $rows.duration_s;
    LET $places = SELECT loc_key, count() AS visits, math::sum(duration_s) AS total_s, count(overnight = true) AS overnights,
                         count(late = true) AS late_nights, array::group(address) AS addrs, array::group(google_place_name) AS gnames,
                         array::group(map_link) AS links, array::group(effective_place.label ?? place_name) AS pnames, array::group(effective_place) AS effective_places
                  FROM $rows GROUP BY loc_key;
    RETURN {
        scope: object::remove($scope, ['verified_assignments', 'verified_place_origins']), from_et: fn::geo_et($from), to_et: fn::geo_et($to), bucket: $bucket,
        total_visits: $n, total_in_window: $window_n,
        home_counts: {
            home: (SELECT count() AS n FROM $rows WHERE at_home = true GROUP ALL)[0].n ?? 0,
            away: (SELECT count() AS n FROM $rows WHERE at_home = false AND home_unknown != true GROUP ALL)[0].n ?? 0,
            unknown: (SELECT count() AS n FROM $rows WHERE home_unknown = true GROUP ALL)[0].n ?? 0
        },
        location_stats: IF $scope.include_locations = true THEN fn::geo_effective_location_metrics($src, $rows.basis_record, $scope) ELSE NONE END,
        total_time_hm: fn::geo_hm(math::sum($rows.duration_s) ?? 0),
        overnights: (SELECT count() AS n FROM $rows WHERE overnight = true GROUP ALL)[0].n ?? 0,
        late_nights: (SELECT count() AS n FROM $rows WHERE late = true GROUP ALL)[0].n ?? 0,
        night_events: (SELECT count() AS n FROM $rows WHERE night_event = true GROUP ALL)[0].n ?? 0,
        late_starts: (SELECT count() AS n FROM $rows WHERE late_start = true GROUP ALL)[0].n ?? 0,
        days_with_visits: array::len($days), places: array::len($places),
        rows: (SELECT * OMIT location, start_local, end_local, basis_record FROM $rows ORDER BY start_et LIMIT $limit),
        truncated: $n > $limit,
        series: (SELECT *, fn::geo_hm(total_s) AS total_hm FROM $series),
        days: $days, grid: $grid,
        durations: array::map($bins, |$b| { bin: $b[2], n: array::len(array::filter($duration_values, |$s| $s >= $b[0] AND $s < $b[1])) }),
        arrivals: (SELECT start_et, arrive_h, leave_h, duration_hm, address, place_name, effective_place, google_place_name FROM $rows ORDER BY start_et LIMIT 5000),
        top_places: (SELECT loc_key, visits, fn::geo_hm(total_s) AS total_hm, total_s, overnights, late_nights,
                            array::first(array::filter(addrs, |$x| $x != NONE)) AS address,
                            array::first(array::filter(gnames, |$x| $x != NONE)) AS google_place_name,
                            array::first(array::filter(links, |$x| $x != NONE)) AS map_link,
                            array::first(array::filter(pnames, |$x| $x != NONE)) AS place_name, array::first(array::filter(effective_places, |$x| $x != NONE)) AS effective_place
                     FROM $places ORDER BY visits DESC)
    };
} COMMENT 'Scoped visits: filters (time, hours, weekdays, places, radius, home, types, stay length, overnight, late) and the series, calendar, grid, durations, arrivals and top places for the charts';


DEFINE FUNCTION OVERWRITE fn::geo_effective_location_rows($src: record<geo_source>, $visits: array<record<geo_visit>>, $o: object) {
    LET $basis = array::map($visits, |$v| fn::geo_basis_visit($v, $o));
    RETURN fn::geo_effective_location_metrics($src, $basis, $o);
} COMMENT 'Full location metrics for explicit actual visit references; projects each occurrence once, preserves source times and recorded fallbacks, and never rewrites stats';

DEFINE FUNCTION OVERWRITE fn::geo_effective_location_metrics($src: record<geo_source>, $basis: array<object>, $o: object) {
    LET $n = array::len($basis);
    LET $source_n = (SELECT count() AS n FROM geo_visit_d WHERE source = $src AND level0 = true GROUP ALL)[0].n ?? 0;
    LET $cached = SELECT * FROM geo_location_stats WHERE source = $src;
    LET $whole = $n = $source_n AND math::sum($cached.visits) = $n
        AND math::sum($cached.total_s) = (math::sum($basis.duration_s) ?? 0)
        AND ($o.from = NONE OR <datetime> $o.from <= $src.first_start)
        AND ($o.to = NONE OR <datetime> $o.to > $src.last_end)
        AND ($o.home = NONE OR $o.home = 'any') AND $o.near = NONE
        AND array::len($o.loc_keys ?? []) = 0 AND array::len($o.weekdays ?? []) = 0 AND array::len($o.types ?? []) = 0
        AND $o.hour_from = NONE AND $o.hour_to = NONE AND $o.min_s = NONE AND $o.max_s = NONE
        AND $o.overnight_only != true AND $o.late_only != true AND $o.night_event_only != true
        AND $o.overnight_home_only != true AND $o.home_unknown_only != true AND $o.late_start_only != true;
    IF !$whole { RETURN fn::geo_effective_location_metrics_full($src, $basis, $o); };
    LET $touched = array::distinct((SELECT VALUE recorded_location.loc_key FROM $basis WHERE effective_place != NONE));
    LET $keep = SELECT *, NONE AS effective_place, NONE AS verified_location, 0 AS verified_visits,
        'recorded' AS source_signal_basis, ($o.location_basis ?? 'verified') AS location_basis,
        ($o.verification_revision ?? 0) AS verification_revision
        FROM $cached WHERE loc_key NOT IN $touched;
    LET $touched_rows = SELECT * FROM $basis WHERE recorded_location.loc_key IN $touched;
    IF array::len($touched_rows) = 0 { RETURN $keep; };
    RETURN array::concat($keep, fn::geo_effective_location_metrics_full($src, $touched_rows, $o));
} COMMENT 'Exact full-scope sparse overlay: only when source counts and durations validate the whole-source cache, reuse untouched Recorded groups and rebuild all members of touched source/destination groups. Date/home/place filters always use complete filtered-cohort metrics';

DEFINE FUNCTION OVERWRITE fn::geo_effective_location_group($src: record<geo_source>, $g: object, $dd_counts: object, $o: object) {
        LET $ordered = SELECT *, (source_start_utc ?? of.start_utc) AS start_utc, (source_end_utc ?? of.end_utc) AS end_utc FROM $g.items ORDER BY start_utc, of;
        LET $ids = $ordered.of;
        LET $derived = $ordered;
        -- Keep one value per visit. array::group deduplicates and cannot aggregate measures or frequency bins.
        LET $durs = $derived.duration_s;
        LET $dates = $derived.date_local;
        LET $home_mi = $derived.home_distance_mi;
        LET $arrival_hours = $derived.hour_local;
        LET $weekdays = $derived.weekday;
        LET $types = $derived.source_semantic_type;
        LET $arrivals = (SELECT VALUE time::format(start_local, '%H:%M') FROM $derived);
        LET $departures = (SELECT VALUE time::format(end_local, '%H:%M') FROM $derived);
        LET $rep = $derived[0];
        LET $starts = array::sort((SELECT VALUE time::unix(start_utc) FROM $ordered));
        LET $gaps = IF array::len($starts) > 1 THEN array::map(array::range(1, array::len($starts)), |$i| $starts[$i] - $starts[$i - 1]) ELSE [] END;
        LET $vd = SELECT duration_s, time::format(start_local, '%Y-%m-%d %H:%M:%S') AS s FROM $derived ORDER BY duration_s;
        LET $hour_counts = object::from_entries((SELECT VALUE [<string> h, n] FROM (SELECT hour_local AS h, count() AS n FROM $derived GROUP BY h)));
        LET $counts = (SELECT count(verified_location != NONE) AS verified, count(overnight = true) AS overnight, count(late_night = true) AS late, count(night_event = true) AS night, count(late_start = true) AS late_start, count(weekday IN ['Saturday', 'Sunday']) AS weekend, count(at_home = true) AS home FROM $derived GROUP ALL)[0];
        LET $hours = (SELECT VALUE $hour_counts[<string> $this] ?? 0 FROM array::range(0, 24));
        LET $wd = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
        LET $weekday_counts = object::from_entries((SELECT VALUE [weekday, n] FROM (SELECT weekday, count() AS n FROM $derived GROUP BY weekday)));
        LET $wdc = (SELECT VALUE [$this, $weekday_counts[$this] ?? 0] FROM $wd);
        LET $years = array::distinct((SELECT VALUE string::slice($this, 0, 4) FROM $dates));
        LET $tcount = (SELECT source_semantic_type AS t, count() AS n FROM $derived GROUP BY t);
        LET $home = (SELECT VALUE $this FROM $home_mi WHERE $this != NONE);
        LET $first = $ids[0];
        LET $arr = array::sort($arrivals);
        LET $dep = array::sort($departures);
        LET $last_row = (SELECT * FROM $ordered ORDER BY end_utc DESC, of DESC LIMIT 1)[0];
        LET $last = $last_row.of;
        RETURN {
            source: $src, loc_key: $g.loc_key, kind: IF $rep.place != NONE THEN 'google_place' ELSE 'address' END,
            place: $rep.place, google_place_name: $rep.google_place_name, google_address: $rep.google_address,
            google_place_url: $rep.google_place_url, address: $rep.effective_place.address ?? $rep.effective_place.label ?? $rep.address, place_name: $rep.effective_place.label ?? $rep.place_name,
            lat: ($rep.effective_group_point ?? $rep.effective_point).coordinates[1],
            lng: ($rep.effective_group_point ?? $rep.effective_point).coordinates[0],
            effective_place: $rep.effective_place, verified_location: $rep.verified_location,
            verified_visits: $counts.verified,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0,
            map_link: fn::geo_map_link($rep.effective_group_point ?? $rep.effective_point),
            top_type: (SELECT VALUE t FROM $tcount ORDER BY n DESC LIMIT 1)[0],
            visits: $g.visits, days: array::len(array::distinct($dates)),
            months_active: array::len(array::distinct((SELECT VALUE string::slice($this, 0, 7) FROM $dates))),
            first_visit: time::format($derived[0].start_local, '%Y-%m-%d %H:%M:%S'),
            last_visit: time::format($last_row.end_local, '%Y-%m-%d %H:%M:%S'),
            span_days: <int> math::floor((time::unix($last_row.end_utc) - time::unix($ordered[0].start_utc)) / 86400),
            longest_gap_days: IF array::len($gaps) > 0 THEN math::fixed(math::max($gaps) / 86400.0, 1) ELSE NONE END,
            total_s: math::sum($durs), avg_s: math::round(math::mean($durs)),
            total_hm: fn::geo_hm(math::sum($durs)), avg_hm: fn::geo_hm(math::round(math::mean($durs))),
            median_hm: fn::geo_hm(math::round(math::median($durs))),
            longest_hm: fn::geo_hm(math::max($durs)), longest_on: $vd[array::len($vd) - 1].s,
            shortest_hm: fn::geo_hm(math::min($durs)), shortest_on: $vd[0].s,
            overnights: $counts.overnight, overnight_pct: fn::geo_pct($counts.overnight, $g.visits),
            late_nights: $counts.late, late_night_pct: fn::geo_pct($counts.late, $g.visits),
            night_events: $counts.night, night_event_pct: fn::geo_pct($counts.night, $g.visits),
            late_starts: $counts.late_start, late_start_pct: fn::geo_pct($counts.late_start, $g.visits),
            weekend_pct: fn::geo_pct($counts.weekend, $g.visits), at_home_pct: fn::geo_pct($counts.home, $g.visits),
            avg_home_mi: IF array::len($home) > 0 THEN math::fixed(math::mean($home), 1) ELSE NONE END,
            earliest_arrival: $arr[0], latest_arrival: $arr[array::len($arr) - 1],
            earliest_departure: $dep[0], latest_departure: $dep[array::len($dep) - 1],
            peak_hour: array::find_index($hours, math::max($hours)),
            top_weekday: (SELECT VALUE w FROM (SELECT VALUE {w: $this[0], n: $this[1]} FROM $wdc) ORDER BY n DESC LIMIT 1)[0],
            by_weekday: object::from_entries($wdc), by_hour: $hours,
            by_year: object::from_entries((SELECT VALUE [y, n] FROM (SELECT string::slice(date_local, 0, 4) AS y, count() AS n FROM $derived GROUP BY y))),
            source_signal_basis: 'recorded', dd_off_visit_points: math::sum(SELECT VALUE $dd_counts[<string> of] ?? 0 FROM $ordered),
            first_record: $first, last_record: $last
        };
} COMMENT 'Pure exact metrics for one group of unique actual source-bearing objects, using a compact Recorded DD count index; no whole-source closure capture or data writes';

DEFINE FUNCTION OVERWRITE fn::geo_effective_location_metrics_full($src: record<geo_source>, $basis: array<object>, $o: object) {
    LET $dd = SELECT visit, count() AS n FROM fn::geo_dd_off_visit($src) GROUP BY visit;
    -- Every object retains its unique actual of record: grouping objects never collapses equal durations/coordinates.
    LET $wrapped = SELECT loc_key, $this AS item FROM $basis;
    LET $groups = SELECT loc_key, count() AS visits, array::group(item) AS items FROM $wrapped GROUP BY loc_key;
    LET $dd_counts = object::from_entries((SELECT VALUE [<string> visit, n] FROM $dd));
    RETURN SELECT VALUE fn::geo_effective_location_group($src, $this, $dd_counts, {
        location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
    }) FROM $groups;
} COMMENT 'Read-only location metrics over explicit top-level visit references from one source; returns full location rows without writing. Preserves repeated durations, home distances, types and arrival bins. Pick for scoped locations or the derived stats refresh';



-- Read-only compatibility helpers: every effective coordinate comes from a real occurrence or an explicit assignment.
DEFINE FUNCTION OVERWRITE fn::geo_basis_point($src: record<geo_source>, $point: record<geo_point>, $o: object) {
    LET $a = fn::geo_basis_assignment($src, $point, 'location', $o);
    RETURN IF $a = NONE THEN $point.location ELSE <geometry<point>> $a.point END;
} COMMENT 'Effective coordinate of one actual point record; Recorded and unassigned fixes preserve the original GPS coordinate. No writes or invented point identities';

DEFINE FUNCTION OVERWRITE fn::geo_basis_path($src: record<geo_source>, $row: object, $o: object) {
    LET $sha = record::id($src);
    LET $seg = record::id($row.id)[1];
    LET $ids = SELECT VALUE id FROM geo_point:[$sha, $seg]..=[$sha, $seg, 999999];
    LET $point_keys = array::filter(object::keys($o.verified_assignments[$sha] ?? {}), |$key| string::starts_with($key, 'point:'));
    IF $o.location_basis = 'recorded' OR array::len($point_keys) = 0 {
        RETURN object::extend($row, { point_record_ids: $ids, recorded_points: $row.points, recorded_distance_mi: $row.distance_mi,
            verified_point_count: 0, location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
    };
    LET $points = array::map($ids, |$p| {
        coordinate: fn::geo_basis_point($src, $p, $o),
        assigned: fn::geo_basis_assignment($src, $p, 'location', $o) != NONE,
        time: time::unix($p.time_utc)
    });
    LET $assigned = array::len(array::filter($points, |$p| $p.assigned));
    LET $meters = math::sum(array::map(array::windows($points, 2), |$pair|
        math::fixed(geo::distance($pair[0].coordinate, $pair[1].coordinate), 1))) ?? 0;
    RETURN object::extend($row, {
        point_record_ids: $ids,
        recorded_points: $row.points, recorded_distance_mi: $row.distance_mi,
        points: array::map($points, |$p| [$p.coordinate.coordinates[0], $p.coordinate.coordinates[1], $p.time]),
        distance_mi: IF $assigned = 0 THEN $row.distance_mi ELSE math::fixed($meters / 1609.344, 1) END,
        verified_point_count: $assigned,
        location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
    });
} COMMENT 'Read-only path projection over its ordered actual point records. Keeps every point ID/time/noise-array occurrence, original coordinates and source count; only explicit point assignments change geometry and calculated path distance';

DEFINE FUNCTION OVERWRITE fn::geo_effective_window($src: record<geo_source>, $part: string, $from: datetime, $to: datetime, $limit: int, $o: object) {
    LET $window = IF $part = 'visits' THEN fn::geo_window_visits($src, $from, $to, $limit)
        ELSE IF $part = 'activities' THEN fn::geo_window_activities($src, $from, $to, $limit)
        ELSE IF $part = 'paths' THEN fn::geo_window_paths($src, $from, $to, $limit)
        ELSE IF $part = 'points' THEN fn::geo_window_points($src, $from, $to, $limit)
        ELSE { THROW 'Unknown effective window part; expected visits, activities, paths or points'; } END;
    LET $keys = object::keys($o.verified_assignments[record::id($src)] ?? {});
    LET $point_keys = array::filter($keys, |$key| string::starts_with($key, 'point:'));
    LET $activity_keys = array::filter($keys, |$key| string::starts_with($key, 'activity:'));
    IF ($part = 'points' AND array::len($point_keys) = 0) OR ($part = 'activities' AND array::len($activity_keys) = 0) {
        RETURN object::extend($window, { location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
    };
    LET $path_context = IF array::len($point_keys) = 0 THEN {
        location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0, verified_assignments: {}
    } ELSE $o END;
    LET $kind = IF $part = 'visits' THEN 'visit' ELSE IF $part = 'activities' THEN 'activity' ELSE 'point' END;
    LET $rows = array::map($window.rows, |$r| {
        IF $part = 'paths' { RETURN fn::geo_basis_path($src, $r, $path_context); };
        LET $row = fn::geo_basis_spatial_row($src, $r, $kind, $o);
        IF $part != 'points' { RETURN $row; };
        LET $parts = record::id($r.id);
        LET $prev = IF $parts[2] > 1 THEN type::record('geo_point', [$parts[0], $parts[1], $parts[2] - 1]) ELSE NONE END;
        LET $a = fn::geo_basis_assignment($src, $r.id, 'location', $o);
        LET $pa = IF $prev = NONE THEN NONE ELSE fn::geo_basis_assignment($src, $prev, 'location', $o) END;
        LET $step = IF $prev = NONE OR ($a = NONE AND $pa = NONE) THEN $r.step_mi
            ELSE math::fixed(math::fixed(geo::distance(fn::geo_basis_point($src, $prev, $o), fn::geo_basis_point($src, $r.id, $o)), 1) / 1609.344, 1) END;
        RETURN object::extend($row, { recorded_step_mi: $r.step_mi, step_mi: $step });
    });
    RETURN object::extend($window, { rows: $rows, location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
} COMMENT 'Basis-aware compatibility window with the original true count, limits and timestamps. Pick for visits, activities, paths or points maps/tables; no location verification filter or source writes';

DEFINE FUNCTION OVERWRITE fn::geo_effective_locations($src: record<geo_source>, $order: string, $limit: int, $o: object) {
    LET $sha = record::id($src);
    LET $cached = SELECT * FROM geo_location_stats WHERE source = $src;
    LET $oracle = (SELECT count() AS n, math::sum(duration_s) AS total_s FROM geo_visit_d WHERE source = $src AND level0 = true GROUP ALL)[0];
    LET $valid = math::sum($cached.visits) = $oracle.n AND math::sum($cached.total_s) = $oracle.total_s;
    LET $assignments = IF $o.location_basis = 'recorded' THEN {} ELSE $o.verified_assignments[$sha] ?? {} END;
    LET $origins = IF $o.location_basis = 'recorded' THEN {} ELSE $o.verified_place_origins[$sha].loc_keys ?? {} END;
    LET $touched = SELECT VALUE loc_key FROM geo_visit_d WHERE source = $src AND level0 = true
        AND ($assignments['visit:' + <string> record::id(of)[1]].location != NONE OR $origins[loc_key] != NONE);
    LET $raw = SELECT *, of.location AS source_point, of.semantic_type AS source_semantic_type,
        of.place_id AS source_google_place_id, of.visit_probability AS source_visit_probability, of.place_probability AS source_place_probability,
        of.start_utc AS source_start_utc, of.end_utc AS source_end_utc,
        home.address AS source_home_address, (home.address_location ?? home.location) AS source_home_point,
        place.location AS source_group_point
        FROM geo_visit_d WHERE source = $src AND level0 = true AND (!$valid OR loc_key IN $touched);
    LET $meta = {location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0,
        rules: $o.rules, resolved_rules: fn::geo_rules($o.rules)};
    LET $basis = SELECT VALUE fn::geo_basis_visit_entry(of, $this,
        $assignments['visit:' + <string> record::id(of)[1]].location ?? NONE, $origins[loc_key] ?? NONE, $meta) FROM $raw;
    LET $keep = SELECT *, NONE AS effective_place, NONE AS verified_location, 0 AS verified_visits,
        'recorded' AS source_signal_basis, $meta.location_basis AS location_basis, $meta.verification_revision AS verification_revision
        FROM $cached WHERE $valid AND loc_key NOT IN $touched;
    LET $rows = IF array::len($basis) = 0 THEN $keep ELSE array::concat($keep, fn::geo_effective_location_metrics_full($src, $basis, $meta)) END;
    RETURN IF $order = 'overnights' THEN (SELECT * OMIT source FROM $rows ORDER BY overnights DESC, visits DESC LIMIT $limit)
        ELSE IF $order = 'late_nights' THEN (SELECT * OMIT source FROM $rows ORDER BY late_nights DESC, visits DESC LIMIT $limit)
        ELSE IF $order = 'time' THEN (SELECT * OMIT source FROM $rows ORDER BY total_s DESC LIMIT $limit)
        ELSE IF $order = 'recent' THEN (SELECT * OMIT source FROM $rows ORDER BY last_visit DESC LIMIT $limit)
        ELSE (SELECT * OMIT source FROM $rows ORDER BY visits DESC LIMIT $limit) END;
} COMMENT 'Read-only whole-source catalog: validate cached counts/time, retain untouched groups, and project only all members of touched original/destination groups before exact metrics. Falls back to full computation when cache conservation fails; preserves actual first_record references';
DEFINE FUNCTION OVERWRITE fn::geo_effective_choices($src: record<geo_source>, $o: object) {
    -- The picker needs labels/counts/reference identities, not every location statistic or dual-device analysis.
    LET $raw = SELECT of, loc_key, address, place_name, google_place_name, google_address,
        place.location AS provider_point, of.location AS recorded_point, of.start_utc AS started, of.end_utc AS finished
        FROM geo_visit_d WHERE source = $src AND level0 = true;
    LET $assignments = $o.verified_assignments[record::id($src)] ?? {};
    LET $origins = $o.verified_place_origins[record::id($src)].loc_keys ?? {};
    LET $rows = array::map($raw, |$v| {
        LET $a = IF $o.location_basis = 'recorded' THEN NONE ELSE $assignments['visit:' + <string> record::id($v.of)[1]].location ?? NONE END;
        LET $origin = IF $o.location_basis = 'recorded' THEN NONE ELSE $origins[$v.loc_key] ?? NONE END;
        LET $place = $a ?? $origin;
        RETURN object::extend($v, {
            loc_key: IF $place = NONE THEN $v.loc_key ELSE <string> $place.place_id END,
            address: $place.address ?? $place.label ?? $v.address,
            place_name: $place.label ?? $v.place_name, effective_place: $place, verified_location: $a,
            group_point: IF $place = NONE THEN $v.provider_point ?? $v.recorded_point ELSE <geometry<point>> $place.point END
        });
    });
    LET $groups = SELECT loc_key, count() AS visits, count(verified_location != NONE) AS verified_visits FROM $rows GROUP BY loc_key;
    LET $choices = array::map($groups, |$g| {
        LET $rep = (SELECT * FROM $rows WHERE loc_key = $g.loc_key ORDER BY started, of LIMIT 1)[0];
        LET $last = (SELECT VALUE of FROM $rows WHERE loc_key = $g.loc_key ORDER BY finished DESC, of DESC LIMIT 1)[0];
        RETURN { loc_key: $g.loc_key, visits: $g.visits, verified_visits: $g.verified_visits,
            address: $rep.address, place_name: $rep.place_name, google_place_name: $rep.google_place_name, google_address: $rep.google_address,
            lat: $rep.group_point.coordinates[1], lng: $rep.group_point.coordinates[0], map_link: fn::geo_map_link($rep.group_point),
            effective_place: $rep.effective_place, verified_location: $rep.verified_location,
            first_record: $rep.of, last_record: $last,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 };
    });
    RETURN SELECT * FROM $choices ORDER BY visits DESC;
} COMMENT 'Complete basis-aware picker over actual top-level visits, without recomputing detailed metrics or noise findings. Includes actual first_record for an explicitly chosen recorded destination; preserves all groups and original Google claims';

DEFINE FUNCTION OVERWRITE fn::geo_basis_event_ends($src: record<geo_source>, $e: record, $o: object) {
    LET $kind = record::tb($e);
    IF $kind = 'geo_visit' {
        LET $d = fn::geo_basis_visit($e, $o);
        RETURN { kind: 'visit', s: $d.effective_point, f: $d.effective_point,
            address: $d.address, place: $d.effective_place.label ?? $d.google_place_name ?? $d.place_name,
            map_link: $d.map_link, effective_place: $d.effective_place, start_assigned: $d.verified_location != NONE, end_assigned: $d.verified_location != NONE, labels: { night_event: $d.night_event, overnight: $d.overnight, late_night: $d.late_night } };
    };
    IF $kind = 'geo_activity' {
        LET $d = type::record('geo_activity_d', record::id($e));
        LET $start = fn::geo_basis_assignment($src, $e, 'start', $o);
        LET $end = fn::geo_basis_assignment($src, $e, 'end', $o);
        RETURN { kind: 'activity', s: IF $start = NONE THEN $e.start_location ELSE <geometry<point>> $start.point END,
            f: IF $end = NONE THEN $e.end_location ELSE <geometry<point>> $end.point END,
            address: $end.address ?? $end.label ?? $d.end_address, place: $end.label ?? $d.end_place_name,
            map_link: IF $end = NONE THEN $d.end_map_link ELSE fn::geo_map_link(<geometry<point>> $end.point) END,
            from_address: $start.address ?? $start.label ?? $d.start_address, from_place: $start.label ?? $d.start_place_name,
            from_map_link: IF $start = NONE THEN $d.start_map_link ELSE fn::geo_map_link(<geometry<point>> $start.point) END,
            effective_place: $end, start_assigned: $start != NONE, end_assigned: $end != NONE,
            labels: { night_event: $d.night_event, overnight: $d.overnight, late_night: $d.late_night } };
    };
    IF $kind = 'geo_path' {
        LET $parts = record::id($e);
        LET $pts = SELECT VALUE id FROM geo_point:[$parts[0], $parts[1]]..=[$parts[0], $parts[1], 999999];
        LET $d = type::record('geo_path_d', $parts);
        RETURN { kind: 'path', s: IF array::len($pts) = 0 THEN NONE ELSE fn::geo_basis_point($src, $pts[0], $o) END,
            f: IF array::len($pts) = 0 THEN NONE ELSE fn::geo_basis_point($src, $pts[array::len($pts) - 1], $o) END,
            address: NONE, place: NONE, map_link: NONE,
            start_assigned: IF array::len($pts) = 0 THEN false ELSE fn::geo_basis_assignment($src, $pts[0], 'location', $o) != NONE END,
            end_assigned: IF array::len($pts) = 0 THEN false ELSE fn::geo_basis_assignment($src, $pts[array::len($pts) - 1], 'location', $o) != NONE END,
            labels: { night_event: $d.night_event, overnight: $d.overnight, late_night: $d.late_night } };
    };
    RETURN { s: NONE, f: NONE, address: NONE, place: NONE, map_link: NONE, labels: {} };
} COMMENT 'Effective endpoints and existing labels for an actual visit, activity or path, used by gap/event reads. Path endpoints remain actual first/last point identities; a path never receives a fabricated single-place assignment';

DEFINE FUNCTION OVERWRITE fn::geo_basis_event_row($src: record<geo_source>, $r: object, $o: object) {
    IF $r.kind = 'visit' {
        LET $d = fn::geo_basis_visit($r.ref, $o);
        -- Preserve materialized source/provider claims when this occurrence is unassigned.
        IF $d.verified_location = NONE {
            RETURN object::extend($r, { effective_place: $d.effective_place, verified_location: NONE,
                recorded_location: { point: [$r.lng, $r.lat], address: $r.address, place_name: $r.place_name },
                loc_key: IF $d.effective_place = NONE THEN $r.loc_key ELSE $d.loc_key END,
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
        };
        LET $row = fn::geo_basis_spatial_row($src, object::extend($r, { id: $r.ref }), 'visit', $o);
        RETURN object::extend($row, { id: $r.id, google_place: $r.google_place,
            home_unknown: $d.home_unknown, night_event: $d.night_event, late_night: $d.late_night, late_start: $d.late_start });
    };
    IF $r.kind = 'activity' {
        LET $ends = fn::geo_basis_event_ends($src, $r.ref, $o);
        LET $start = fn::geo_basis_assignment($src, $r.ref, 'start', $o);
        LET $end = fn::geo_basis_assignment($src, $r.ref, 'end', $o);
        IF $start = NONE AND $end = NONE {
            RETURN object::extend($r, { verified_location: { start: NONE, end: NONE }, effective_place: NONE,
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
        };
        RETURN object::extend($r, {
            recorded_location: { lat: $r.lat, lng: $r.lng, address: $r.address, place_name: $r.place_name, from_address: $r.from_address, from_place: $r.from_place },
            from_address: IF $start = NONE THEN $r.from_address ELSE $ends.from_address END,
            from_place: IF $start = NONE THEN $r.from_place ELSE $ends.from_place END,
            from_map_link: IF $start = NONE THEN $r.from_map_link ELSE $ends.from_map_link END,
            address: IF $end = NONE THEN $r.address ELSE $ends.address END,
            place_name: IF $end = NONE THEN $r.place_name ELSE $ends.place END,
            map_link: IF $end = NONE THEN $r.map_link ELSE $ends.map_link END,
            lat: IF $end = NONE THEN $r.lat ELSE $ends.f.coordinates[1] END,
            lng: IF $end = NONE THEN $r.lng ELSE $ends.f.coordinates[0] END,
            effective_place: $end, from_effective_place: $start, effective_start_place: $start, verified_location: { start: $start, end: $end },
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
        });
    };
    IF $r.kind = 'path' {
        LET $parts = record::id($r.ref);
        LET $ids = SELECT VALUE id FROM geo_point:[$parts[0], $parts[1]]..=[$parts[0], $parts[1], 999999];
        LET $point_keys = array::filter(object::keys($o.verified_assignments[record::id($src)] ?? {}), |$key| string::starts_with($key, 'point:'));
        IF $o.location_basis = 'recorded' OR array::len($point_keys) = 0 {
            RETURN object::extend($r, { recorded_distance_mi: $r.distance_mi, verified_point_count: 0, point_record_ids: $ids,
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
        };
        LET $pts = array::map($ids, |$p| { p: fn::geo_basis_point($src, $p, $o), a: fn::geo_basis_assignment($src, $p, 'location', $o) });
        LET $n = array::len(array::filter($pts, |$p| $p.a != NONE));
        LET $meters = math::sum(array::map(array::windows($pts, 2), |$pair| math::fixed(geo::distance($pair[0].p, $pair[1].p), 1))) ?? 0;
        RETURN object::extend($r, { recorded_distance_mi: $r.distance_mi,
            distance_mi: IF $n = 0 THEN $r.distance_mi ELSE math::fixed($meters / 1609.344, 1) END,
            verified_point_count: $n, point_record_ids: $ids,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
    };
    IF $r.kind = 'gap' {
        LET $gap = $r.ref;
        LET $before_event = fn::geo_basis_event_ends($src, $gap.before, $o);
        LET $after_event = fn::geo_basis_event_ends($src, $gap.after, $o);
        LET $mi = IF $before_event.f = NONE OR $after_event.s = NONE THEN NONE ELSE math::fixed(geo::distance($before_event.f, $after_event.s) / 1609.344, 2) END;
        LET $same = (SELECT VALUE value FROM ONLY geo_parameter:gap_same_place_mi) ?? 0.25;
        LET $moved = IF $mi = NONE THEN NONE ELSE $mi > $same END;
        LET $changed = ($before_event.end_assigned ?? false) OR ($after_event.start_assigned ?? false);
        IF !$changed {
            RETURN object::extend($r, { effective_place: $after_event.effective_place,
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
        };
        RETURN object::extend($r, {
            recorded_location: { lat: $r.lat, lng: $r.lng, address: $r.address, from_address: $r.from_address },
            from_address: IF $before_event.end_assigned THEN $before_event.address ELSE $r.from_address END,
            from_place: IF $before_event.end_assigned THEN $before_event.place ELSE $r.from_place END,
            from_map_link: IF $before_event.end_assigned THEN $before_event.map_link ELSE $r.from_map_link END,
            address: IF $after_event.start_assigned THEN $after_event.address ELSE $r.address END,
            place_name: IF $after_event.start_assigned THEN $after_event.place ELSE $r.place_name END,
            map_link: IF $after_event.start_assigned THEN $after_event.map_link ELSE $r.map_link END,
            effective_place: $after_event.effective_place,
            lat: $after_event.s.coordinates[1], lng: $after_event.s.coordinates[0],
            recorded_distance_mi: $r.distance_mi, distance_mi: $mi, gap_moved: $moved,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
        });
    };
    RETURN object::extend($r, { location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
} COMMENT 'Basis-aware event labels, endpoint coordinates and calculated path/gap distances without changing event IDs, times, source/provider claims or materialized tables';

DEFINE FUNCTION OVERWRITE fn::geo_effective_events($src: record<geo_source>, $scope: object) {
    LET $from = <datetime> ($scope.from ?? $src.first_start ?? d'2000-01-01T00:00:00Z');
    LET $to = <datetime> ($scope.to ?? (($src.last_end ?? time::now()) + 1d));
    LET $limit = $scope.limit ?? 2000;
    LET $filtered = ($scope.home != NONE AND $scope.home != 'any')
        OR array::len($scope.loc_keys ?? []) > 0 OR $scope.near != NONE
        OR array::len($scope.weekdays ?? []) > 0 OR array::len($scope.types ?? []) > 0
        OR $scope.hour_from != NONE OR $scope.hour_to != NONE
        OR $scope.min_s != NONE OR $scope.max_s != NONE
        OR $scope.overnight_only = true OR $scope.late_only = true OR $scope.night_event_only = true
        OR $scope.late_start_only = true OR $scope.overnight_home_only = true OR $scope.home_unknown_only = true;
    LET $selected = IF $filtered THEN fn::geo_effective_query($src, object::extend($scope, { limit: 50000, include_locations: false })) ELSE NONE END;
    IF $filtered AND $selected.truncated = true { THROW 'Scoped effective event matching exceeded 50000 visits; narrow the date window'; };
    LET $ids = $selected.rows.id ?? [];
    LET $days = array::distinct(array::map($selected.rows ?? [], |$v| string::slice($v.start_et, 0, 10)));
    LET $rows = SELECT * OMIT source FROM geo_event
        WHERE source = $src AND start_utc >= $from AND start_utc < $to
          AND (array::len($scope.kinds ?? []) = 0 OR kind IN $scope.kinds)
          AND (!$filtered OR (IF kind = 'visit' AND (level ?? 0) = 0 THEN ref IN $ids ELSE date_local IN $days END))
        ORDER BY id;
    RETURN {
        rows: array::map(array::slice($rows, 0, $limit), |$e| object::extend(fn::geo_basis_event_row($src, $e, $scope), {
            scope_match: IF !$filtered THEN 'time_window'
                ELSE IF $e.kind = 'visit' AND ($e.level ?? 0) = 0 THEN 'matching_visit' ELSE 'same_day_context' END
        })),
        total: array::len($rows), truncated: array::len($rows) > $limit,
        location_basis: $scope.location_basis ?? 'verified', verification_revision: $scope.verification_revision ?? 0,
        effective_scope: {
            requested: object::remove($scope, ['verified_assignments', 'verified_place_origins']),
            matching: IF $filtered THEN 'top_level_visits_exact_other_events_same_eastern_day_context' ELSE 'event_time_window' END,
            exact_top_level_visits: IF $filtered THEN $selected.total_visits ELSE NONE END,
            context_days: IF $filtered THEN array::len($days) ELSE NONE END
        }
    };
} COMMENT 'Read-only effective multi-kind events: exact top-level visits and disclosed same-day context preserve every matching source event. Uses the global basis for filtering and labels, never a verification-status exclusion';

DEFINE FUNCTION OVERWRITE fn::geo_effective_leg_rows($src: record<geo_source>, $o: object) {
    LET $raw = SELECT * FROM geo_leg WHERE source = $src
        AND ($o.from = NONE OR depart_utc >= <datetime> $o.from) AND ($o.to = NONE OR depart_utc < <datetime> $o.to)
        AND ($o.max_hours = NONE OR between_s <= $o.max_hours * 3600);
    LET $rows = array::map($raw, |$leg| {
        LET $from = fn::geo_basis_visit($leg.in, $o);
        LET $to = fn::geo_basis_visit($leg.out, $o);
        LET $old_from = type::record('geo_location_stats', [record::id($src), $leg.from_key]);
        LET $old_to = type::record('geo_location_stats', [record::id($src), $leg.to_key]);
        LET $mi = IF $from.effective_point = NONE OR $to.effective_point = NONE THEN NONE
            ELSE math::fixed(geo::distance($from.effective_point, $to.effective_point) / 1609.344, 2) END;
        RETURN object::extend($leg, {
            recorded_from_key: $leg.from_key, recorded_to_key: $leg.to_key, recorded_miles: $leg.miles,
            from_key: IF $from.effective_place = NONE THEN $leg.from_key ELSE $from.loc_key END,
            to_key: IF $to.effective_place = NONE THEN $leg.to_key ELSE $to.loc_key END,
            from_address: IF $from.effective_place = NONE THEN $old_from.address ELSE $from.effective_place.address ?? $from.effective_place.label END,
            from_place: IF $from.effective_place = NONE THEN $old_from.google_place_name ELSE $from.effective_place.label END,
            to_address: IF $to.effective_place = NONE THEN $old_to.address ELSE $to.effective_place.address ?? $to.effective_place.label END,
            to_place: IF $to.effective_place = NONE THEN $old_to.google_place_name ELSE $to.effective_place.label END,
            to_map_link: IF $to.effective_place = NONE THEN $old_to.map_link ELSE fn::geo_map_link($to.effective_group_point ?? $to.effective_point) END,
            miles: IF $from.verified_location = NONE AND $to.verified_location = NONE THEN $leg.miles ELSE $mi END,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
        });
    });
    RETURN array::filter($rows, |$leg| $leg.from_key != NONE AND $leg.to_key != NONE
        AND ($o.from_key = NONE OR $leg.from_key = $o.from_key) AND ($o.to_key = NONE OR $leg.to_key = $o.to_key)
        AND ($o.include_same = true OR $leg.from_key != $leg.to_key));
} COMMENT 'Project the existing real visit-to-next-visit legs onto effective place keys/coordinates before filtering. Keeps original visits, timestamps and between_s; Recorded preserves source miles and no graph relation is rewritten';

DEFINE FUNCTION OVERWRITE fn::geo_effective_read($src: record<geo_source>, $requested: string, $o: object) {
    LET $name = string::replace($requested, '-', '_');

    IF $name = 'summary' {
        RETURN object::extend(fn::geo_summary($src), { location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 });
    };
    IF $name = 'location_stats' OR $name = 'locations' { RETURN fn::geo_effective_locations($src, $o.order ?? 'visits', $o.limit ?? 2000, $o); };
    IF $name = 'location_choices' OR $name = 'choices' { RETURN fn::geo_effective_choices($src, $o); };
    IF $name = 'query' { RETURN fn::geo_effective_query($src, $o); };
    IF $name = 'events' OR $name = 'scoped_events' { RETURN fn::geo_effective_events($src, $o); };
    IF $name IN ['window_visits', 'window_activities', 'window_paths', 'window_points'] {
        LET $part = string::replace($name, 'window_', '');
        RETURN fn::geo_effective_window($src, $part, <datetime> $o.from, <datetime> $o.to, $o.limit ?? 2000, $o);
    };
    IF $name = 'hour_grid' {
        RETURN array::map(fn::geo_hour_grid($src), |$r| object::extend($r, {
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
        }));
    };
    IF $name = 'review_open' {
        RETURN array::map(fn::geo_review_open($src, $o.rule), |$r| object::extend($r, {
            location_basis: 'recorded', requested_location_basis: $o.location_basis ?? 'verified',
            basis_note: 'Stored original-source finding; verification does not rewrite its claim or provider payload'
        }));
    };
    IF $name = 'dd_summary' {
        RETURN object::extend(fn::geo_dd_summary($src), {
            location_basis: 'recorded', requested_location_basis: $o.location_basis ?? 'verified',
            basis_note: 'Original GPS candidate-signal counts; these source-signal claims are not recomputed as verified findings'
        });
    };
    IF $name = 'noise_summary' {
        RETURN object::extend(fn::geo_noise_summary($src), {
            location_basis: 'recorded', requested_location_basis: $o.location_basis ?? 'verified',
            basis_note: 'Original GPS noise/twin/flip annotations are preserved; verification does not rewrite source signals'
        });
    };
    IF $name = 'twins' {
        RETURN array::map(fn::geo_twins($src, $o.limit ?? 2000), |$r| object::extend($r, {
            location_basis: 'recorded', requested_location_basis: $o.location_basis ?? 'verified',
            basis_note: 'Original GPS twin signal with its original provider labels and distance'
        }));
    };
    IF $name = 'unique_cells' {
        LET $raw = SELECT of AS id, time_local, of.location.coordinates[1] AS lat, of.location.coordinates[0] AS lng,
            address, place_name, map_link FROM geo_point_d WHERE source = $src;
        LET $rows = array::map($raw, |$p| {
            LET $e = fn::geo_basis_spatial_row($src, $p, 'point', $o);
            RETURN object::extend($e, { cell4: fn::geo_cell4(<geometry<point>> [$e.lng, $e.lat]) });
        });
        LET $groups = SELECT cell4, count() AS points, time::min(time_local) AS first_seen, time::max(time_local) AS last_seen,
            array::group(address) AS addresses, array::group(place_name) AS names, array::group(map_link) AS links,
            array::group(effective_place) AS places FROM $rows GROUP BY cell4;
        RETURN SELECT cell4, points, fn::geo_et(first_seen) AS first_et, fn::geo_et(last_seen) AS last_et,
            array::first(array::filter(addresses, |$x| $x != NONE)) AS address,
            array::first(array::filter(names, |$x| $x != NONE)) AS place_name,
            array::first(array::filter(links, |$x| $x != NONE)) AS map_link,
            array::first(array::filter(places, |$x| $x != NONE)) AS effective_place,
            $o.location_basis ?? 'verified' AS location_basis, $o.verification_revision ?? 0 AS verification_revision
            FROM $groups WHERE points >= ($o.min_points ?? $o.min ?? 6) ORDER BY points DESC;
    };
    IF $name = 'overnights' {
        LET $ids = SELECT VALUE of FROM geo_visit_d WHERE source = $src AND level0 = true;
        LET $all = array::map($ids, |$v| fn::geo_basis_visit($v, $o));
        RETURN SELECT fn::geo_et(start_local) AS start_et, fn::geo_et(end_local) AS end_et, duration_hm, of.semantic_type AS type,
            address, place_name, google_place_name, google_address, google_place_url, map_link,
            home.address AS home_address, home_distance_mi, at_home, of,
            effective_place, verified_location, recorded_location, location_basis, verification_revision
            FROM $all WHERE overnight = true AND (($o.away_only ?? $o.away ?? false) = false OR at_home != true) ORDER BY start_local;
    };
    IF $name = 'late_night' {
        LET $ids = SELECT VALUE of FROM geo_visit_d WHERE source = $src AND level0 = true;
        LET $visits = array::map($ids, |$v| fn::geo_basis_visit($v, $o));
        LET $vrows = SELECT VALUE { start_et: fn::geo_et(start_local), end_et: fn::geo_et(end_local), kind: 'visit', duration: duration_hm,
            type: of.semantic_type, address: address, place_name: place_name, google_place_name: google_place_name,
            google_address: google_address, google_place_url: google_place_url, map_link: map_link,
            home_mi: home_distance_mi, at_home: at_home, record: of, effective_place: effective_place,
            verified_location: verified_location, recorded_location: recorded_location,
            location_basis: location_basis, verification_revision: verification_revision
        } FROM $visits WHERE late_night = true;
        LET $activities = SELECT * FROM geo_activity_d WHERE source = $src AND late_night = true;
        LET $arows = array::map($activities, |$d| {
            LET $start = fn::geo_basis_assignment($src, $d.of, 'start', $o);
            LET $end = fn::geo_basis_assignment($src, $d.of, 'end', $o);
            RETURN { start_et: fn::geo_et($d.start_local), end_et: fn::geo_et($d.end_local), kind: 'activity', duration: $d.duration_hm,
                type: $d.of.activity_type, miles: $d.distance_mi,
                address: $start.address ?? $start.label ?? $d.start_address, place_name: $start.label ?? $d.start_place_name,
                map_link: IF $start = NONE THEN $d.start_map_link ELSE fn::geo_map_link(<geometry<point>> $start.point) END,
                end_address: $end.address ?? $end.label ?? $d.end_address, end_place_name: $end.label ?? $d.end_place_name,
                end_map_link: IF $end = NONE THEN $d.end_map_link ELSE fn::geo_map_link(<geometry<point>> $end.point) END,
                record: $d.of, effective_place: $start, effective_end_place: $end, verified_location: { start: $start, end: $end },
                recorded_location: { start: $d.of.start_location.coordinates, end: $d.of.end_location.coordinates,
                    start_address: $d.start_address, end_address: $d.end_address },
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 };
        });
        RETURN array::sort::asc(array::concat($vrows, $arows));
    };
    IF $name = 'monthly' {
        LET $ids = SELECT VALUE of FROM geo_visit_d WHERE source = $src AND level0 = true;
        LET $all = array::map($ids, |$v| fn::geo_basis_visit($v, $o));
        LET $v = SELECT time::format(start_local, '%Y-%m') AS month, of.semantic_type AS type, overnight, overnight_home, late_night AS late FROM $all;
        RETURN {
            visits_by_type: (SELECT month, type, count() AS n FROM $v GROUP BY month, type ORDER BY month),
            overnights: (SELECT month, count(overnight_home = true) AS at_home, count(overnight = true) AS away FROM $v
                WHERE overnight = true OR overnight_home = true GROUP BY month ORDER BY month),
            late_night: (SELECT month, count() AS n FROM $v WHERE late = true GROUP BY month ORDER BY month),
            points: (SELECT time::format(time_local, '%Y-%m') AS month, count() AS n FROM geo_point_d WHERE source = $src GROUP BY month ORDER BY month),
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
        };
    };
    IF $name = 'gaps' {
        LET $raw = fn::geo_gaps($src, 'all', 50000);
        LET $rows = array::map($raw, |$g| {
            LET $before_event = fn::geo_basis_event_ends($src, $g.before, $o);
            LET $after_event = fn::geo_basis_event_ends($src, $g.after, $o);
            LET $mi = IF $before_event.f = NONE OR $after_event.s = NONE THEN NONE ELSE math::fixed(geo::distance($before_event.f, $after_event.s) / 1609.344, 2) END;
            LET $same = (SELECT VALUE value FROM ONLY geo_parameter:gap_same_place_mi) ?? 0.25;
            LET $moved = IF $mi = NONE THEN NONE ELSE $mi > $same END;
            -- The gap start and elapsed time are source facts; only endpoint-dependent labels/distance are projected.
            LET $hour = <int> string::slice($g.gap_start_et, 11, 13);
            LET $night = ($before_event.labels.night_event ?? false) OR ($before_event.labels.overnight ?? false) OR ($before_event.labels.late_night ?? false) OR $hour >= 22 OR $hour < 7;
            RETURN object::extend($g, {
                recorded_location: { before_address: $g.before_address, before_place: $g.before_place, after_address: $g.after_address, after_place: $g.after_place },
                recorded_distance_mi: $g.distance_mi,
                distance_mi: IF $before_event.end_assigned OR $after_event.start_assigned THEN $mi ELSE $g.distance_mi END,
                moved: IF $before_event.end_assigned OR $after_event.start_assigned THEN $moved ELSE $g.moved END,
                after_night: IF $before_event.end_assigned THEN $night ELSE $g.after_night END,
                before_address: IF $before_event.end_assigned THEN $before_event.address ELSE $g.before_address END,
                before_place: IF $before_event.end_assigned THEN $before_event.place ELSE $g.before_place END,
                before_map_link: IF $before_event.end_assigned THEN $before_event.map_link ELSE $g.before_map_link END,
                before_night_event: IF $before_event.end_assigned THEN $before_event.labels.night_event ELSE $g.before_night_event END,
                before_overnight: IF $before_event.end_assigned THEN $before_event.labels.overnight ELSE $g.before_overnight END,
                before_late_night: IF $before_event.end_assigned THEN $before_event.labels.late_night ELSE $g.before_late_night END,
                after_address: IF $after_event.start_assigned THEN $after_event.address ELSE $g.after_address END,
                after_place: IF $after_event.start_assigned THEN $after_event.place ELSE $g.after_place END,
                after_map_link: IF $after_event.start_assigned THEN $after_event.map_link ELSE $g.after_map_link END,
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0
            });
        });
        LET $which = $o.which ?? 'all';
        LET $kept = IF $which = 'after_night_moved' THEN array::filter($rows, |$r| $r.after_night AND $r.moved = true)
            ELSE IF $which = 'after_night_same' THEN array::filter($rows, |$r| $r.after_night AND $r.moved = false)
            ELSE IF $which = 'moved' THEN array::filter($rows, |$r| $r.moved = true)
            ELSE IF $which = 'same' THEN array::filter($rows, |$r| $r.moved = false) ELSE $rows END;
        RETURN array::slice($kept, 0, $o.limit ?? 2000);
    };

    IF $name = 'visits_where' {
        LET $rules = fn::geo_rules($o.rules);
        LET $where = $o.where ?? 'any';
        LET $ids = SELECT VALUE of FROM geo_visit_d WHERE source = $src AND level0 = true
            AND ($o.from = NONE OR of.start_utc >= <datetime> $o.from) AND ($o.to = NONE OR of.start_utc < <datetime> $o.to);
        LET $projected = array::map($ids, |$v| {
            LET $d = fn::geo_basis_visit($v, $o);
            RETURN { visit: $v, start_local: $d.start_local, start_et: fn::geo_et($d.start_local), end_et: fn::geo_et($d.end_local),
                date_local: $d.date_local, weekday: $d.weekday, duration_s: $d.duration_s, duration_hm: $d.duration_hm,
                type: $v.semantic_type, address: $d.address, place_name: $d.place_name, google_place_name: $d.google_place_name,
                map_link: $d.map_link, loc_key: $d.loc_key, at_home: $d.at_home, home_unknown: $d.home_unknown,
                home_address: $d.home.address, home_distance_mi: $d.home_distance_mi,
                labels: fn::geo_labels($d.start_local, $d.end_local, $d.at_home, $rules),
                effective_place: $d.effective_place, verified_location: $d.verified_location, recorded_location: $d.recorded_location,
                location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 };
        });
        LET $rows = SELECT * OMIT start_local FROM $projected WHERE $where = 'any'
            OR ($where = 'away' AND at_home != true) OR ($where = 'away_known' AND at_home = false)
            OR ($where = 'home' AND at_home = true) OR ($where = 'unknown' AND home_unknown = true) ORDER BY start_local;
        LET $kept = IF $o.label = NONE THEN $rows ELSE array::filter($rows, |$v| $v.labels[$o.label] = true) END;
        RETURN { rules: $rules, where: $where, label: $o.label, visits: array::len($kept),
            counts: { night_event: array::len(array::filter($rows, |$v| $v.labels.night_event)), overnight: array::len(array::filter($rows, |$v| $v.labels.overnight)),
                overnight_home: array::len(array::filter($rows, |$v| $v.labels.overnight_home)), late_night: array::len(array::filter($rows, |$v| $v.labels.late_night)),
                late_start: array::len(array::filter($rows, |$v| $v.labels.late_start)) }, rows: $kept };
    };
    IF $name = 'trip_legs' {
        LET $legs = fn::geo_effective_leg_rows($src, $o);
        RETURN SELECT seq, from_key, to_key, in AS from_visit, out AS to_visit, depart_utc, arrive_utc, between_s, miles,
            fn::geo_et(fn::geo_local(depart_utc)) AS depart_et, fn::geo_et(fn::geo_local(arrive_utc)) AS arrive_et, fn::geo_hm(between_s) AS between_hm,
            from_address, from_place, to_address, to_place, to_map_link,
            recorded_from_key, recorded_to_key, recorded_miles, location_basis, verification_revision
            FROM $legs ORDER BY depart_utc LIMIT ($o.limit ?? 2000);
    };
    IF $name = 'trips' {
        LET $legs = fn::geo_effective_leg_rows($src, object::extend($o, { from_key: NONE, to_key: NONE }));
        LET $edges = SELECT from_key, to_key, count() AS trips, <int> math::round(math::mean(between_s)) AS avg_s,
            <int> math::round(math::median(between_s)) AS median_s, math::fixed(math::mean(miles), 2) AS avg_mi,
            time::min(depart_utc) AS first_utc, time::max(depart_utc) AS last_utc,
            array::group(from_address) AS from_addresses, array::group(from_place) AS from_places,
            array::group(to_address) AS to_addresses, array::group(to_place) AS to_places, array::group(to_map_link) AS to_links
            FROM $legs GROUP BY from_key, to_key;
        LET $left = object::from_entries((SELECT VALUE [from_key, n] FROM (SELECT from_key, math::sum(trips) AS n FROM $edges GROUP BY from_key)));
        LET $rows = SELECT from_key, to_key, trips, math::fixed(trips * 100.0 / $left[from_key], 1) AS share_pct,
            avg_s, fn::geo_hm(avg_s) AS avg_hm, median_s, fn::geo_hm(median_s) AS median_hm, avg_mi,
            fn::geo_et(fn::geo_local(first_utc)) AS first_et, fn::geo_et(fn::geo_local(last_utc)) AS last_et,
            array::first(array::filter(from_addresses, |$x| $x != NONE)) AS from_address,
            array::first(array::filter(from_places, |$x| $x != NONE)) AS from_place,
            array::first(array::filter(to_addresses, |$x| $x != NONE)) AS to_address,
            array::first(array::filter(to_places, |$x| $x != NONE)) AS to_place,
            array::first(array::filter(to_links, |$x| $x != NONE)) AS to_map_link
            FROM $edges WHERE trips >= ($o.min_trips ?? 1) ORDER BY trips DESC, from_key, to_key;
        RETURN { legs: math::sum($edges.trips), places_left: array::len(object::keys($left)), edges: array::len($rows),
            rows: IF $o.limit = 0 THEN $rows ELSE array::slice($rows, 0, $o.limit ?? 500) END,
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 };
    };
    IF $name = 'sequences' {
        LET $n = math::clamp($o.length ?? 3, 2, 5);
        LET $chains = SELECT in, out, depart_utc, arrive_utc,
            IF $n >= 3 THEN (out->geo_leg)[0] END AS l2,
            IF $n >= 4 THEN (out->geo_leg->geo_visit->geo_leg)[0] END AS l3,
            IF $n >= 5 THEN (out->geo_leg->geo_visit->geo_leg->geo_visit->geo_leg)[0] END AS l4
            FROM geo_leg WHERE source = $src AND ($o.from = NONE OR depart_utc >= <datetime> $o.from) AND ($o.to = NONE OR depart_utc < <datetime> $o.to);
        LET $runs = array::map($chains, |$chain| {
            seq: array::slice([
                (fn::geo_basis_visit($chain.in, $o)).loc_key, (fn::geo_basis_visit($chain.out, $o)).loc_key,
                IF $chain.l2.out = NONE THEN NONE ELSE (fn::geo_basis_visit($chain.l2.out, $o)).loc_key END,
                IF $chain.l3.out = NONE THEN NONE ELSE (fn::geo_basis_visit($chain.l3.out, $o)).loc_key END,
                IF $chain.l4.out = NONE THEN NONE ELSE (fn::geo_basis_visit($chain.l4.out, $o)).loc_key END
            ], 0, $n), first_utc: $chain.depart_utc,
            last_utc: [$chain.arrive_utc, $chain.l2.arrive_utc, $chain.l3.arrive_utc, $chain.l4.arrive_utc][$n - 2]
        });
        LET $kept = SELECT seq, first_utc, duration::secs(last_utc - first_utc) AS span_s FROM $runs
            WHERE last_utc != NONE AND NONE NOTINSIDE seq AND array::all(array::windows(seq, 2), |$p| $p[0] != $p[1])
                AND ($o.through = NONE OR $o.through INSIDE seq)
                AND ($o.max_hours = NONE OR duration::secs(last_utc - first_utc) <= $o.max_hours * 3600);
        LET $groups = SELECT seq, count() AS times, <int> math::round(math::median(span_s)) AS median_span_s,
            time::min(first_utc) AS first_utc, time::max(first_utc) AS last_utc FROM $kept GROUP BY seq;
        LET $locs = fn::geo_effective_locations($src, 'visits', 50000, $o);
        LET $names = object::from_entries(array::map($locs, |$p| [$p.loc_key, $p.effective_place.label ?? $p.address ?? $p.google_place_name ?? $p.loc_key]));
        LET $rows = SELECT seq, times, fn::geo_hm(median_span_s) AS median_span_hm,
            fn::geo_et(fn::geo_local(first_utc)) AS first_et, fn::geo_et(fn::geo_local(last_utc)) AS last_et,
            array::map(seq, |$k| $names[$k] ?? $k) AS places FROM $groups WHERE times >= ($o.min_times ?? 2) ORDER BY times DESC, seq;
        RETURN { length: $n, runs: array::len($kept), distinct: array::len($groups), rows: array::slice($rows, 0, $o.limit ?? 200),
            location_basis: $o.location_basis ?? 'verified', verification_revision: $o.verification_revision ?? 0 };
    };
    THROW 'Unknown effective geo read; use the API allowlisted query, window, location, event or scalar read name';
} COMMENT 'Source-bound compatibility dispatch for allowlisted location, event, window, trip, time-series and source-signal reads. Effective places are projected before edge grouping, sequences and home/night filters; source occurrences, graph topology and elapsed time remain unchanged';
