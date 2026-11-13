-- Basis-aware, read-only location interpretation for the one geo graph (currently analysis/geo2).
-- Draft only. No table, index, source, registry, assignment or derived record is changed by these functions.
-- Inputs are SERVER-LOADED registry snapshots: location_basis, verification_revision, verified_assignments and
-- verified_place_origins. Never accept these snapshots from an untrusted browser request.
-- Assignment keys: [export SHA][visit:segment | activity:segment | point:segment:seq][location | start | end].
-- A pinned place has place_id, place_revision, label, address, point [lng,lat], assignment_id and revision.
-- Original records and provider claims remain reachable through each real source id and recorded{}.
-- Byline: Codex · GPT-6 · 2026-11-13. Owner: separate Verified location, no exclusions, all occurrences retained.

DEFINE FUNCTION OVERWRITE fn::location_basis($o: option<object>) -> string {
    LET $basis = $o.location_basis ?? 'verified';
    IF $basis NOT IN ['recorded', 'verified'] { THROW 'location_basis must be recorded or verified'; };
    RETURN $basis;
} COMMENT 'Validate the requested location interpretation (recorded or verified, default verified). Inputs: read options. Output: basis text. Read-only; does not fetch or infer a registry snapshot';

DEFINE FUNCTION OVERWRITE fn::location_overlay_active($o: option<object>) -> bool {
    RETURN fn::location_basis($o) = 'verified' AND
        (array::len(object::keys($o.verified_assignments ?? {})) > 0 OR array::len(object::keys($o.verified_place_origins ?? {})) > 0);
} COMMENT 'Whether a server-loaded Verified overlay can change interpretation. Inputs: options. Output: bool; Recorded and an empty snapshot use the original read path. Read-only';

DEFINE FUNCTION OVERWRITE fn::location_occurrence($r: record) -> option<object> {
    LET $table = meta::tb($r); LET $id = record::id($r);
    IF $table = 'visited' { RETURN { export: $id[0], key: string::concat('visit:', $id[2]) }; };
    IF $table = 'trip' { RETURN { export: $id[0], key: string::concat('activity:', $id[2]) }; };
    IF $table = 'track_point' { RETURN { export: $id[0], key: string::concat('point:', $id[2], ':', $id[3]) }; };
    RETURN NONE;
} COMMENT 'Resolve one actual graph source record to the cross-model export/segment/seq occurrence key. Inputs: visited, trip or track_point id. Output: export/key, or NONE for a kind without one spot. No source id is fabricated; read-only';

DEFINE FUNCTION OVERWRITE fn::location_assignment($r: record, $role: string, $o: option<object>) -> option<object> {
    LET $k = fn::location_occurrence($r);
    IF $k = NONE { RETURN NONE; };
    LET $entry = $o.verified_assignments[$k.export][$k.key][$role];
    IF $entry = NONE { RETURN NONE; };
    IF $entry.place_id = NONE OR $entry.label = NONE OR !type::is_array($entry.point) OR array::len($entry.point) != 2 {
        THROW 'Invalid server-loaded Verified location assignment';
    };
    RETURN $entry;
} COMMENT 'O(1) lookup of the pinned assignment for an actual source occurrence and endpoint role. Inputs: record, role, validated server snapshot. Output: assignment or NONE. Missing assignment is normal fallback; invalid loaded data fails visibly. Read-only';

DEFINE FUNCTION OVERWRITE fn::location_origin($r: record, $role: string, $key: option<string>, $google: option<string>, $o: option<object>) -> option<object> {
    IF fn::location_basis($o) != 'verified' { RETURN NONE; };
    LET $k = fn::location_occurrence($r);
    IF $k = NONE { RETURN NONE; };
    LET $origins = $o.verified_place_origins[$k.export];
    -- Graph location nodes round coordinates and can contain distinct recorded places. Only an explicit source
    -- occurrence membership is sufficient here. The old geo adapter independently uses its exact loc_keys map.
    RETURN $origins.occurrences[$k.key][$role];
} COMMENT 'Read an explicit, source-occurrence/role origin membership for grouping only; never fall back to a rounded cell or Google-id alias. Inputs: real source id, recorded key, source Google id, options. Output: pinned canonical place or NONE. No guessing, assignment, verification status or occurrence-coordinate change; read-only';

DEFINE FUNCTION OVERWRITE fn::location_projection($r: record, $role: string, $point: option<geometry<point>>, $key: option<string>, $google: option<string>, $o: option<object>) -> object {
    LET $basis = fn::location_basis($o);
    LET $assignment = fn::location_assignment($r, $role, $o);
    LET $assigned = $basis = 'verified' AND $assignment != NONE;
    LET $group = IF $basis = 'verified' THEN $assignment ?? fn::location_origin($r, $role, $key, $google, $o) ELSE NONE END;
    RETURN { basis: $basis, verification_revision: $o.verification_revision,
        verified_location: $assignment, using_verified: $assigned,
        point: IF $assigned THEN <geometry<point>> $assignment.point ELSE $point END,
        recorded_point: $point, recorded_key: $key,
        group_key: IF $group != NONE THEN $group.place_id ELSE $key END,
        group_place: $group,
        -- Group representatives use the pinned canonical position even when the first member is an unassigned origin.
        group_point: IF $group != NONE THEN <geometry<point>> $group.point ELSE $point END };
} COMMENT 'Pure occurrence/group interpretation: assigned records use Verified coordinates; unassigned records keep recorded coordinates and status. Exact origins may normalize only the group key/representative. Inputs: source identity, role, original point/key/Google id, options. Output: projection plus pinned provenance; no row excluded or data written';

DEFINE FUNCTION OVERWRITE fn::location_group($original: any, $projection: object) {
    LET $g = $projection.group_place;
    IF $g = NONE { RETURN $original; };
    LET $canonical = { place_id: $g.place_id, label: $g.label, address: $g.address, point: $g.point };
    RETURN { id: $g.place_id, key: $projection.group_key, point: $projection.group_point,
        labels: { address: $g.address ?? $g.label, place_name: $g.label, google_place_name: NONE, google_address: NONE, google_place_url: NONE },
        verified_place: $canonical };
} COMMENT 'A read-only group representative for existing location-shaped reads. Inputs: original location reference and projection. Output: original reference or a value object with canonical key/point/labels, never a fabricated location record. Source provider claims stay on the original record';

DEFINE FUNCTION OVERWRITE fn::location_visit_derived($v: record<visited>, $projection: object) -> option<object> {
    IF !$projection.using_verified { RETURN $v.derived; };
    LET $d = $v.derived; LET $home = $d.home.point;
    LET $at = IF $home != NONE THEN fn::same_place($projection.point, $home) ELSE NONE END;
    RETURN object::extend(object::extend($d ?? {}, {
        home_distance_m: IF $home != NONE THEN math::fixed(geo::distance($projection.point, $home), 1) ELSE NONE END,
        home_distance_mi: IF $home != NONE THEN math::fixed(geo::distance($projection.point, $home) / 1609.344f, 1) ELSE NONE END,
        at_home: $at }), fn::labels(fn::local($v.start), fn::local($v.end), $at, fn::rules(NONE)));
} COMMENT 'Calculate home distance, at_home and home/away night labels for an assigned visit using its effective point and the existing dated owner home anchor. Unassigned/Recorded returns stored derived unchanged. Inputs: visit id and projection. Output: derived value object; no update or rebuild';

DEFINE FUNCTION OVERWRITE fn::location_visit_derived_value($v: object, $projection: object) -> option<object> {
    IF !$projection.using_verified { RETURN $v.derived; };
    LET $d = $v.derived; LET $home = $v.recorded_read.home_point;
    LET $at = IF $home != NONE THEN fn::same_place($projection.point, $home) ELSE NONE END;
    RETURN object::extend(object::extend($d ?? {}, {
        home_distance_m: IF $home != NONE THEN math::fixed(geo::distance($projection.point, $home), 1) ELSE NONE END,
        home_distance_mi: IF $home != NONE THEN math::fixed(geo::distance($projection.point, $home) / 1609.344f, 1) ELSE NONE END,
        at_home: $at }), fn::labels(fn::local($v.start), fn::local($v.end), $at, fn::rules(NONE)));
} COMMENT 'Calculate assigned visit home/night values from a row already loaded by a native SELECT. Inputs: real visit value and projection, including its loaded dated anchor coordinate. Output: derived value; unassigned members reuse loaded derived unchanged. No per-visit SELECT, source or anchor write';

DEFINE FUNCTION OVERWRITE fn::location_visit_value($v: object, $o: option<object>) -> object {
    LET $r = $v.id;
    LET $p = fn::location_projection($r, 'location', $v.point ?? $v.recorded_read.out_point, $v.recorded_read.out_key, $v.place_id, $o);
    IF $p.group_place = NONE AND !$p.using_verified { RETURN $v; };
    RETURN object::extend($v, { recorded: { record: $r, point: $v.point, out: $v.out, place_id: $v.place_id,
            address: $v.address, place_name: $v.place_name, map_link: $v.map_link, derived: $v.derived,
            group_key: $v.recorded_read.out_key, group_point: $v.recorded_read.out_point, home_point: $v.recorded_read.home_point },
        point: $p.point, out: fn::location_group($v.out, $p),
        address: IF $p.using_verified THEN $p.verified_location.address ?? $p.verified_location.label ELSE $v.address END,
        place_name: IF $p.using_verified THEN $p.verified_location.label ELSE $v.place_name END,
        map_link: IF $p.using_verified THEN fn::map_link($p.point) ELSE $v.map_link END,
        derived: fn::location_visit_derived_value($v, $p), verified_location: $p.verified_location,
        effective_location: $p, location_basis: $p.basis, verification_revision: $p.verification_revision });
} COMMENT 'Project an already loaded visit value without fetching the record repeatedly. Inputs: native row with actual id, recorded fields, loaded original group/home geometry and tiny validated occurrence context. Output: virtual row preserving occurrence identity and all recorded/provider fields. Origin-only membership changes grouping only; no SELECT or storage write';

DEFINE FUNCTION OVERWRITE fn::location_visit($r: record<visited>, $o: option<object>) {
    LET $p = fn::location_projection($r, 'location', $r.point ?? $r.out.point, $r.out.key, $r.place_id, $o);
    IF $p.group_place = NONE AND !$p.using_verified { RETURN $r; };
    LET $v = SELECT *, { out_key: out.key, out_point: out.point, home_point: derived.home.point } AS recorded_read OMIT raw FROM ONLY $r;
    RETURN fn::location_visit_value($v, $o);
} COMMENT 'Project one real visit for bounded direct callers. Inputs: visit and validated options. Output: original reference when unchanged, otherwise a single loaded value projected by the shared value helper. Bulk reads use location_visit_value directly after one native SELECT. No source, provider or derived write';

DEFINE FUNCTION OVERWRITE fn::location_trip($r: record<trip>, $o: option<object>) {
    LET $a = fn::location_projection($r, 'start', $r.from_point ?? $r.from.point, $r.from.key, NONE, $o);
    LET $b = fn::location_projection($r, 'end', $r.to_point ?? $r.out.point, $r.out.key, NONE, $o);
    IF $a.group_place = NONE AND $b.group_place = NONE AND !$a.using_verified AND !$b.using_verified { RETURN $r; };
    LET $v = SELECT * OMIT raw FROM ONLY $r;
    RETURN object::extend($v, { recorded: { record: $r, from: $r.from, out: $r.out, from_point: $r.from_point, to_point: $r.to_point,
            start_address: $r.start_address, start_place_name: $r.start_place_name, end_address: $r.end_address, end_place_name: $r.end_place_name,
            start_map_link: $r.start_map_link, end_map_link: $r.end_map_link },
        from: fn::location_group($r.from, $a), out: fn::location_group($r.out, $b), from_point: $a.point, to_point: $b.point,
        start_address: IF $a.using_verified THEN $a.verified_location.address ?? $a.verified_location.label ELSE $r.start_address END,
        start_place_name: IF $a.using_verified THEN $a.verified_location.label ELSE $r.start_place_name END,
        end_address: IF $b.using_verified THEN $b.verified_location.address ?? $b.verified_location.label ELSE $r.end_address END,
        end_place_name: IF $b.using_verified THEN $b.verified_location.label ELSE $r.end_place_name END,
        start_map_link: IF $a.using_verified THEN fn::map_link($a.point) ELSE $r.start_map_link END,
        end_map_link: IF $b.using_verified THEN fn::map_link($b.point) ELSE $r.end_map_link END,
        verified_location: { start: $a.verified_location, end: $b.verified_location },
        effective_location: { start: $a, end: $b }, location_basis: fn::location_basis($o), verification_revision: $o.verification_revision });
} COMMENT 'Project both endpoints of one real activity before place reads and route calculations. Inputs: trip and server options. Output: original reference or virtual row plus both original endpoints/provider claims and separate pinned Verified locations. Times, mode, recorded distance, source JSON and identity remain unchanged; no writes';

DEFINE FUNCTION OVERWRITE fn::location_point($r: record<track_point>, $o: option<object>) {
    IF fn::location_basis($o) != 'verified' { RETURN $r; };
    LET $p = fn::location_projection($r, 'location', $r.point, fn::key4($r.point), NONE, $o);
    LET $previous = $r.derived.prev;
    LET $previous_assignment = IF $previous != NONE THEN fn::location_assignment($previous, 'location', $o) ELSE NONE END;
    IF $p.group_place = NONE AND !$p.using_verified AND $previous_assignment = NONE { RETURN $r; };
    LET $previous_point = IF $previous_assignment != NONE THEN <geometry<point>> $previous_assignment.point ELSE $previous.point END;
    LET $derived = IF $previous != NONE AND ($p.using_verified OR $previous_assignment != NONE) THEN object::extend($r.derived ?? {},
        { step_m: math::fixed(geo::distance($previous_point, $p.point), 1) }) ELSE $r.derived END;
    LET $v = SELECT * OMIT raw FROM ONLY $r;
    RETURN object::extend($v, { recorded: { record: $r, point: $r.point, derived: $r.derived }, point: $p.point, derived: $derived,
        verified_location: $p.verified_location, effective_location: $p, location_basis: $p.basis, verification_revision: $p.verification_revision });
} COMMENT 'Interpret one actual GPS occurrence for a read without changing its raw coordinate or its identity. Inputs: track_point and options. Output: original reference or virtual row retaining recorded.point and a separate Verified location; no point is removed, merged or written';

DEFINE FUNCTION OVERWRITE fn::location_step_core($r: record<track_step>, $o: option<object>) {
    LET $a = fn::location_projection($r.prev, 'location', $r.p0, fn::key4($r.p0), NONE, $o);
    LET $b = fn::location_projection($r.cur, 'location', $r.p1, fn::key4($r.p1), NONE, $o);
    IF !$a.using_verified AND !$b.using_verified { RETURN $r; };
    LET $v = SELECT * FROM ONLY $r;
    LET $m = geo::distance($a.point, $b.point);
    RETURN object::extend($v, { recorded: { record: $r, p0: $r.p0, p1: $r.p1, m: $r.m, mps: $r.mps },
        p0: $a.point, p1: $b.point, m: $m, mps: IF $r.s > 0 THEN $m / $r.s ELSE NONE END,
        location_basis: fn::location_basis($o), verification_revision: $o.verification_revision });
} COMMENT 'Interpret the two actual fix identities of a stored step and calculate effective haversine metres/speed. Inputs: step and options. Output: original reference or virtual step with recorded measurement preserved; time, source links and mode classifications stay unchanged. No write';

DEFINE FUNCTION OVERWRITE fn::location_step($r: record<track_step>, $o: option<object>) {
    LET $a = fn::location_step_core($r, $o);
    LET $b = IF $r.next != NONE THEN fn::location_step_core($r.next, $o) ELSE NONE END;
    IF type::is_record($a) AND ($b = NONE OR type::is_record($b)) { RETURN $r; };
    LET $v = IF type::is_record($a) THEN (SELECT * FROM ONLY $a) ELSE $a END;
    RETURN object::extend($v, { next: $b });
} COMMENT 'Expose an effective step and its effective next step for sandwich/two-phone reads. Inputs: actual step id and options. Output: original reference or value row with one next-step value, never recursive expansion of a path. Read-only';

DEFINE FUNCTION OVERWRITE fn::location_leg($r: record<followed_by>, $o: option<object>) {
    LET $a = fn::location_visit($r.in, $o); LET $b = fn::location_visit($r.out, $o);
    IF type::is_record($a) AND type::is_record($b) { RETURN $r; };
    -- Stored leg distances used the recorded spot centres. An unassigned endpoint keeps exactly that fallback.
    LET $pa = IF !type::is_record($a) AND $a.effective_location.using_verified THEN $a.point ELSE $r.in.out.point END;
    LET $pb = IF !type::is_record($b) AND $b.effective_location.using_verified THEN $b.point ELSE $r.out.out.point END;
    LET $assigned = (!type::is_record($a) AND $a.effective_location.using_verified) OR (!type::is_record($b) AND $b.effective_location.using_verified);
    RETURN { id: $r, in: $a, out: $b, gap_s: $r.gap_s,
        distance_m: IF $assigned THEN math::fixed(geo::distance($pa, $pb), 1) ELSE $r.distance_m END,
        same_place: IF $assigned THEN fn::same_place($pa, $pb) ELSE $r.same_place END,
        recorded: { record: $r, in: $r.in, out: $r.out, distance_m: $r.distance_m, same_place: $r.same_place },
        location_basis: fn::location_basis($o), verification_revision: $o.verification_revision };
} COMMENT 'Read an existing visit-to-next-visit edge using effective endpoint groups and, when assigned, effective distance/same-place. Inputs: real edge id and options. Output: original reference or virtual edge; both visit identities and every edge occurrence remain. No delete, rebuild or update';

DEFINE FUNCTION OVERWRITE fn::location_has_kind($prefix: string, $o: option<object>) -> bool {
    LET $xs = array::distinct(array::concat(object::keys($o.verified_assignments ?? {}), object::keys($o.verified_place_origins ?? {})));
    RETURN array::any($xs, |$x: string| array::any(array::concat(
        object::keys($o.verified_assignments[$x] ?? {}), object::keys($o.verified_place_origins[$x].occurrences ?? {})),
        |$key: string| string::slice($key, 0, string::len($prefix)) = $prefix));
} COMMENT 'Whether the validated snapshot contains this kind of assignment or exact occurrence-origin membership. Inputs: visit:, activity: or point: and options. Output: bool. Avoids reading/recalculating every GPS step when only visit places changed; no data access or writes';

DEFINE FUNCTION OVERWRITE fn::location_track($r: record<track>, $o: option<object>) {
    LET $parts = record::id($r); LET $prefix = string::concat('point:', $parts[2], ':');
    LET $keys = object::keys($o.verified_assignments[$parts[0]] ?? {});
    IF !array::any($keys, |$key: string| string::slice($key, 0, string::len($prefix)) = $prefix) { RETURN $r; };
    LET $from = $r.derived.first_fix ?? $parts[1]; LET $to = $r.derived.last_fix ?? $r.end;
    LET $ids = SELECT VALUE id FROM track_point:[$parts[0], $from]..=[$parts[0], $to, 2147483647, 2147483647] WHERE track = $r;
    LET $fixes = SELECT seq, point FROM array::map($ids, |$id: record<track_point>| fn::location_point($id, $o)) ORDER BY seq;
    LET $metres = math::sum(array::map(array::windows($fixes, 2), |$w: any| geo::distance($w[0].point, $w[1].point))) ?? 0;
    LET $v = SELECT * OMIT raw FROM ONLY $r;
    RETURN object::extend($v, { recorded: { record: $r, line: $r.line, distance_m: $r.derived.distance_m },
        line: IF array::len($fixes) >= 2 THEN { type: 'LineString', coordinates: $fixes.point.coordinates } ELSE $r.line END,
        derived: object::extend($r.derived ?? {}, { distance_m: math::round($metres) }),
        location_basis: 'verified', verification_revision: $o.verification_revision });
} COMMENT 'Calculate an affected track distance from all its actual interpreted fixes in original seq order. Inputs: real track and server snapshot. Output: original reference when no point assignment belongs to it, otherwise virtual distance with raw line/distance retained. Counts/times/path identity never change; no build or write';

DEFINE FUNCTION OVERWRITE fn::location_rows($ids: array<record>, $o: option<object>) -> array {
    IF !fn::location_overlay_active($o) OR array::len($ids) = 0 { RETURN $ids; };
    LET $table = meta::tb($ids[0]);
    LET $prefix = IF $table IN ['visited','followed_by'] THEN 'visit:' ELSE IF $table = 'trip' THEN 'activity:' ELSE IF $table IN ['track_point','track_step','track'] THEN 'point:' ELSE NONE END;
    IF $prefix = NONE OR !fn::location_has_kind($prefix, $o) { RETURN $ids; };
    -- Native SELECT predicates partition the few affected source ids. No closure/function gets the full export
    -- snapshot once per unchanged occurrence; real references are emitted directly in their original order.
    IF $table = 'visited' {
        LET $loaded = SELECT *, { out_key: out.key, out_point: out.point, home_point: derived.home.point } AS recorded_read OMIT raw FROM $ids WHERE $o.verified_assignments[record::id(id)[0]][string::concat('visit:', record::id(id)[2])] != NONE OR $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:', record::id(id)[2])] != NONE;
        LET $affected = SELECT VALUE [<string> id, fn::location_visit_value($this, { location_basis: 'verified', verification_revision: $o.verification_revision, verified_assignments: object::from_entries([[record::id(id)[0], object::from_entries([[string::concat('visit:', record::id(id)[2]), $o.verified_assignments[record::id(id)[0]][string::concat('visit:', record::id(id)[2])]]])]]), verified_place_origins: object::from_entries([[record::id(id)[0], { occurrences: object::from_entries([[string::concat('visit:', record::id(id)[2]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:', record::id(id)[2])]]]) }]]) })] FROM $loaded;
        LET $projected = object::from_entries($affected);
        RETURN SELECT VALUE $projected[<string> id] ?? id FROM $ids;
    };
    IF $table = 'trip' {
        LET $affected = SELECT VALUE [<string> id, fn::location_trip(id, { location_basis: 'verified', verification_revision: $o.verification_revision, verified_assignments: object::from_entries([[record::id(id)[0], object::from_entries([[string::concat('activity:', record::id(id)[2]), $o.verified_assignments[record::id(id)[0]][string::concat('activity:', record::id(id)[2])]]])]]), verified_place_origins: object::from_entries([[record::id(id)[0], { occurrences: object::from_entries([[string::concat('activity:', record::id(id)[2]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('activity:', record::id(id)[2])]]]) }]]) })] FROM $ids WHERE $o.verified_assignments[record::id(id)[0]][string::concat('activity:', record::id(id)[2])] != NONE OR $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('activity:', record::id(id)[2])] != NONE;
        LET $projected = object::from_entries($affected);
        RETURN SELECT VALUE $projected[<string> id] ?? id FROM $ids;
    };
    IF $table = 'track_point' {
        LET $affected = SELECT VALUE [<string> id, fn::location_point(id, { location_basis: 'verified', verification_revision: $o.verification_revision, verified_assignments: object::from_entries([[record::id(id)[0], object::from_entries([[string::concat('point:', record::id(id)[2], ':', record::id(id)[3]), $o.verified_assignments[record::id(id)[0]][string::concat('point:', record::id(id)[2], ':', record::id(id)[3])]], [(IF derived.prev != NONE THEN string::concat('point:', record::id(derived.prev)[2], ':', record::id(derived.prev)[3]) ELSE '' END), $o.verified_assignments[record::id(id)[0]][(IF derived.prev != NONE THEN string::concat('point:', record::id(derived.prev)[2], ':', record::id(derived.prev)[3]) ELSE '' END)]]])]]), verified_place_origins: object::from_entries([[record::id(id)[0], { occurrences: object::from_entries([[string::concat('point:', record::id(id)[2], ':', record::id(id)[3]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('point:', record::id(id)[2], ':', record::id(id)[3])]], [(IF derived.prev != NONE THEN string::concat('point:', record::id(derived.prev)[2], ':', record::id(derived.prev)[3]) ELSE '' END), $o.verified_place_origins[record::id(id)[0]].occurrences[(IF derived.prev != NONE THEN string::concat('point:', record::id(derived.prev)[2], ':', record::id(derived.prev)[3]) ELSE '' END)]]]) }]]) })] FROM $ids WHERE $o.verified_assignments[record::id(id)[0]][string::concat('point:', record::id(id)[2], ':', record::id(id)[3])] != NONE OR $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('point:', record::id(id)[2], ':', record::id(id)[3])] != NONE OR $o.verified_assignments[record::id(id)[0]][(IF derived.prev != NONE THEN string::concat('point:', record::id(derived.prev)[2], ':', record::id(derived.prev)[3]) ELSE '' END)] != NONE;
        LET $projected = object::from_entries($affected);
        RETURN SELECT VALUE $projected[<string> id] ?? id FROM $ids;
    };
    IF $table = 'track_step' {
        LET $affected = SELECT VALUE [<string> id, fn::location_step(id, { location_basis: 'verified', verification_revision: $o.verification_revision, verified_assignments: object::from_entries([[record::id(id)[0], object::from_entries([[string::concat('point:', record::id(prev)[2], ':', record::id(prev)[3]), $o.verified_assignments[record::id(id)[0]][string::concat('point:', record::id(prev)[2], ':', record::id(prev)[3])]], [string::concat('point:', record::id(cur)[2], ':', record::id(cur)[3]), $o.verified_assignments[record::id(id)[0]][string::concat('point:', record::id(cur)[2], ':', record::id(cur)[3])]], [(IF next != NONE THEN string::concat('point:', record::id(next.cur)[2], ':', record::id(next.cur)[3]) ELSE '' END), $o.verified_assignments[record::id(id)[0]][(IF next != NONE THEN string::concat('point:', record::id(next.cur)[2], ':', record::id(next.cur)[3]) ELSE '' END)]]])]]), verified_place_origins: object::from_entries([[record::id(id)[0], { occurrences: object::from_entries([[string::concat('point:', record::id(prev)[2], ':', record::id(prev)[3]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('point:', record::id(prev)[2], ':', record::id(prev)[3])]], [string::concat('point:', record::id(cur)[2], ':', record::id(cur)[3]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('point:', record::id(cur)[2], ':', record::id(cur)[3])]], [(IF next != NONE THEN string::concat('point:', record::id(next.cur)[2], ':', record::id(next.cur)[3]) ELSE '' END), $o.verified_place_origins[record::id(id)[0]].occurrences[(IF next != NONE THEN string::concat('point:', record::id(next.cur)[2], ':', record::id(next.cur)[3]) ELSE '' END)]]]) }]]) })] FROM $ids WHERE $o.verified_assignments[record::id(id)[0]][string::concat('point:', record::id(prev)[2], ':', record::id(prev)[3])] != NONE OR $o.verified_assignments[record::id(id)[0]][string::concat('point:', record::id(cur)[2], ':', record::id(cur)[3])] != NONE OR $o.verified_assignments[record::id(id)[0]][(IF next != NONE THEN string::concat('point:', record::id(next.cur)[2], ':', record::id(next.cur)[3]) ELSE '' END)] != NONE;
        LET $projected = object::from_entries($affected);
        RETURN SELECT VALUE $projected[<string> id] ?? id FROM $ids;
    };
    IF $table = 'followed_by' {
        LET $affected = SELECT VALUE [<string> id, fn::location_leg(id, { location_basis: 'verified', verification_revision: $o.verification_revision, verified_assignments: object::from_entries([[record::id(id)[0], object::from_entries([[string::concat('visit:', record::id(in)[2]), $o.verified_assignments[record::id(id)[0]][string::concat('visit:', record::id(in)[2])]], [string::concat('visit:', record::id(out)[2]), $o.verified_assignments[record::id(id)[0]][string::concat('visit:', record::id(out)[2])]]])]]), verified_place_origins: object::from_entries([[record::id(id)[0], { occurrences: object::from_entries([[string::concat('visit:', record::id(in)[2]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:', record::id(in)[2])]], [string::concat('visit:', record::id(out)[2]), $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:', record::id(out)[2])]]]) }]]) })] FROM $ids WHERE $o.verified_assignments[record::id(id)[0]][string::concat('visit:', record::id(in)[2])] != NONE OR $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:', record::id(in)[2])] != NONE OR $o.verified_assignments[record::id(id)[0]][string::concat('visit:', record::id(out)[2])] != NONE OR $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:', record::id(out)[2])] != NONE;
        LET $projected = object::from_entries($affected);
        RETURN SELECT VALUE $projected[<string> id] ?? id FROM $ids;
    };
    IF $table = 'track' {
        LET $affected = SELECT VALUE [<string> id, fn::location_track(id, $o)] FROM $ids
            WHERE array::any(object::keys($o.verified_assignments[record::id(id)[0]] ?? {}), |$key: string|
                string::slice($key, 0, string::len(string::concat('point:', record::id($parent.id)[2], ':'))) = string::concat('point:', record::id($parent.id)[2], ':'));
        LET $projected = object::from_entries($affected);
        RETURN SELECT VALUE $projected[<string> id] ?? id FROM $ids;
    };
    RETURN $ids;
} COMMENT 'Set-based partition/projection of a bounded actual source-id read before its original WHERE/GROUP/calculation. Inputs: real ids and server context. Output: same number/order/identity, with only assigned/exact-origin rows materialized; unaffected rows stay native references. Helpers receive tiny occurrence pins. Recorded/empty snapshots are unchanged. No source, registry, schema or derived writes';

DEFINE FUNCTION OVERWRITE fn::location_position($row: object, $o: option<object>) -> object {
    IF !fn::location_overlay_active($o) { RETURN $row; };
    LET $role = IF $row.kind = 'started' THEN 'start' ELSE IF $row.kind = 'ended' THEN 'end' ELSE 'location' END;
    LET $google = IF meta::tb($row.source) = 'visited' THEN $row.source.place_id ELSE NONE END;
    LET $p = fn::location_projection($row.source, $role, $row.point, fn::key4($row.point), $google, $o);
    RETURN object::extend($row, { point: $p.point, recorded_point: $row.point,
        recorded_address: fn::spot_text($row.point).address, recorded_place_name: fn::spot_text($row.point).place,
        verified_location: $p.verified_location, effective_location: $p,
        location_basis: $p.basis, verification_revision: $p.verification_revision });
} COMMENT 'Interpret one existing position row through its actual source and role (arrived/left location, started start, ended end, point location). Inputs: page row and options. Output: same occurrence/time/id with separate recorded and Verified locations. Pagination and totals never change; read-only';

DEFINE FUNCTION OVERWRITE fn::location_annotations($rows: array, $o: option<object>) -> array {
    IF !fn::location_overlay_active($o) { RETURN $rows; };
    RETURN array::map($rows, |$row: any| {
        IF !type::is_object($row) { RETURN $row; };
        LET $r = $row.id ?? $row.record ?? $row.of ?? $row.fix ?? $row.visit ?? $row.trip ?? $row.source;
        LET $base = { location_basis: fn::location_basis($o), verification_revision: $o.verification_revision };
        IF !type::is_record($r) { RETURN object::extend($row, $base); };
        IF $row.source != NONE AND $row.kind IN ['point','arrived','left','started','ended'] {
            LET $role = IF $row.kind = 'started' THEN 'start' ELSE IF $row.kind = 'ended' THEN 'end' ELSE 'location' END;
            LET $recorded_point = IF meta::tb($r) = 'trip' THEN (IF $role = 'start' THEN $r.from_point ?? $r.from.point ELSE $r.to_point ?? $r.out.point END)
                ELSE IF meta::tb($r) = 'visited' THEN $r.point ?? $r.out.point ELSE $r.point END;
            RETURN object::extend($row, object::extend($base, { verified_location: fn::location_assignment($r, $role, $o),
                recorded: { record: $r, role: $role, point: $recorded_point, address: fn::spot_text($recorded_point).address, place_name: fn::spot_text($recorded_point).place } }));
        };
        IF meta::tb($r) = 'visited' {
            RETURN object::extend($row, object::extend($base, {
                verified_location: fn::location_assignment($r, 'location', $o),
                recorded: { record: $r, point: $r.point, out: $r.out, place_id: $r.place_id, address: $r.address, place_name: $r.place_name,
                    google_place_name: $r.google_place_name, google_address: $r.google_address, google_place_url: $r.google_place_url, map_link: $r.map_link },
                home_anchor: { record: $r.derived.home_edge, location: $r.derived.home, point: $r.derived.home.point, address: $r.derived.home_address } }));
        };
        IF meta::tb($r) = 'trip' {
            RETURN object::extend($row, object::extend($base, {
                verified_location: { start: fn::location_assignment($r, 'start', $o), end: fn::location_assignment($r, 'end', $o) },
                recorded: { record: $r, from: $r.from, out: $r.out, from_point: $r.from_point, to_point: $r.to_point,
                    start_address: $r.start_address, start_place_name: $r.start_place_name, start_map_link: $r.start_map_link,
                    end_address: $r.end_address, end_place_name: $r.end_place_name, end_map_link: $r.end_map_link, distance_m: $r.distance_m } }));
        };
        IF meta::tb($r) = 'track_point' {
            RETURN object::extend($row, object::extend($base, { verified_location: fn::location_assignment($r, 'location', $o),
                recorded: { record: $r, point: $r.point, derived: $r.derived } }));
        };
        RETURN object::extend($row, $base);
    });
} COMMENT 'Attach separate Verified assignment and recorded source/provider provenance to public occurrence rows. Inputs: read result rows and server context. Output: same number/order/identity of rows with basis/revision; unchanged for Recorded/empty overlays. This does not change source Place or raw records; read-only';

DEFINE FUNCTION OVERWRITE fn::location_result($value: any, $o: option<object>) {
    IF !fn::location_overlay_active($o) { RETURN $value; };
    IF type::is_array($value) { RETURN fn::location_annotations($value, $o); };
    IF !type::is_object($value) { RETURN $value; };
    LET $base = object::extend($value, { location_basis: fn::location_basis($o), verification_revision: $o.verification_revision });
    RETURN IF type::is_array($value.rows) THEN object::extend($base, { rows: fn::location_annotations($value.rows, $o) }) ELSE $base END;
} COMMENT 'Carry location basis, registry revision and occurrence provenance through an existing public result without changing its catalog or counts. Inputs: original result and server context. Output: same result shape with metadata on active Verified reads; original value otherwise. No storage, assignment, filtering or network calls';

DEFINE FUNCTION OVERWRITE fn::location_search_places($o: option<object>) -> array {
    IF !fn::location_overlay_active($o) { RETURN []; };
    LET $xs = array::distinct(array::concat(object::keys($o.verified_assignments ?? {}), object::keys($o.verified_place_origins ?? {})));
    LET $members = array::flatten(array::map($xs, |$x: string| {
        LET $a = $o.verified_assignments[$x] ?? {}; LET $g = $o.verified_place_origins[$x].occurrences ?? {};
        LET $keys = array::distinct(array::concat(object::keys($a), object::keys($g)));
        RETURN array::flatten(array::map($keys, |$key: string| {
            LET $roles = array::distinct(array::concat(object::keys($a[$key] ?? {}), object::keys($g[$key] ?? {})));
            RETURN array::map($roles, |$role: string| { identity: [$x, $key, $role], place: $a[$key][$role] ?? $g[$key][$role] });
        }));
    }));
    RETURN SELECT place.place_id AS place_id, math::max(place.place_revision) AS place_revision, array::first(place.label) AS label,
                  array::first(place.address) AS address, array::first(place.point) AS point, count() AS records
           FROM $members GROUP BY place_id;
} COMMENT 'Canonical search choices from validated actual occurrence memberships, deduplicated by canonical place id. Inputs: options. Output: pinned places and true distinct occurrence/role counts; an assignment overrides its origin membership without double counting. Provider results stay separate; no coordinate/address matching, registry fetch or write';

DEFINE FUNCTION OVERWRITE fn::location_spot($point: option<geometry<point>>, $record: any, $role: string, $o: option<object>) {
    LET $a = IF fn::location_basis($o) = 'verified' AND type::is_record($record) THEN fn::location_assignment($record, $role, $o) ELSE NONE END;
    IF $a = NONE { RETURN fn::spot_text($point); };
    RETURN { latlng: fn::latlng($point), address: $a.address, place: $a.label, verified_location: $a,
        recorded: { record: $record, role: $role }, location_basis: 'verified', verification_revision: $o.verification_revision };
} COMMENT 'Show a coordinate with its actual occurrence/role Verified label when assigned; otherwise retain the original spot text. Inputs: interpreted point, real source id (or NONE for an unanchored derived centre), role and options. Output: coordinate/label/provenance object. No coordinate-to-assignment inference or writes';

DEFINE FUNCTION OVERWRITE fn::location_catalog($o: option<object>) -> array {
    LET $xs = fn::scope($o).exports; LET $basis=fn::location_basis($o); LET $revision=$o.verification_revision;
    LET $pins = SELECT out, place_id,
        $o.verified_assignments[record::id(id)[0]][string::concat('visit:',segment)].location ??
        $o.verified_place_origins[record::id(id)[0]].occurrences[string::concat('visit:',segment)].location AS pin
        FROM visited WHERE record::id(id)[0] INSIDE $xs AND level=0;
    LET $members = SELECT out,place_id,IF pin!=NONE THEN {
        place_id:pin.place_id,label:pin.label,address:pin.address,point:pin.point
        } ELSE NONE END AS canonical FROM $pins;
    LET $grouped = SELECT IF canonical!=NONE THEN canonical.place_id ELSE <string>out END AS group_key,
        count() AS visits,array::group([out]) AS recorded_locations,array::group([canonical]) AS canonical_places,
        array::group([place_id]) AS google_ids FROM $members GROUP BY group_key;
    LET $groups = SELECT group_key,visits,array::first(recorded_locations) AS recorded_location,
        array::first(array::filter(canonical_places,|$p:any|$p!=NONE)) AS canonical,
        array::first(array::filter(google_ids,|$p:any|$p!=NONE)) AS google_id FROM $grouped;
    LET $display = SELECT *,recorded_location.key AS recorded_key,recorded_location.labels AS labels,
        recorded_location.point AS recorded_point,
        IF google_id!=NONE THEN type::record('place',google_id) ELSE recorded_location.labels.google_place END AS provider FROM $groups;
    RETURN SELECT $basis AS location_basis,$revision AS verification_revision,IF canonical!=NONE THEN canonical.place_id ELSE recorded_key END AS loc_key,
        IF canonical!=NONE THEN canonical.address??canonical.label ELSE labels.address END AS address,
        IF canonical!=NONE THEN canonical.label ELSE labels.place_name END AS place_name,
        provider.name??labels.google_place_name AS google_place_name,provider.address??labels.google_address AS google_address,
        visits,IF canonical!=NONE THEN canonical.point[1] ELSE recorded_point.coordinates[1] END AS lat,
        IF canonical!=NONE THEN canonical.point[0] ELSE recorded_point.coordinates[0] END AS lng,
        fn::map_link(IF canonical!=NONE THEN <geometry<point>>canonical.point ELSE recorded_point END) AS map_link
        FROM $display ORDER BY visits DESC;
} COMMENT 'Native catalog-specific Verified group read: select only source group/provider keys and exact occurrence pins, aggregate canonical identity before loading display geometry/labels. Inputs: validated basis context and source scope. Output: existing place-choice columns and exact conserved visit counts; canonical representatives use Verified coordinates, original Google claims remain provider-labelled. No source expansion, per-visit SELECT, origin inference or writes';

DEFINE FUNCTION OVERWRITE fn::location_path_row($r: record<track>, $o: option<object>) -> object {
    LET $path=fn::location_track($r,$o);LET $parts=record::id($r);
    LET $first=$path.derived.first_fix??$parts[1];LET $last=$path.derived.last_fix??$path.end;
    LET $ids=SELECT VALUE id FROM track_point:[$parts[0],$first]..=[$parts[0],$last,2147483647,2147483647] WHERE track=$r;
    LET $fixes=SELECT id,seq,point,time,derived.noise=true AS noise,derived.noise_m AS noise_m
        FROM fn::location_rows($ids,$o) ORDER BY seq;
    RETURN {id:$r,start_et:$path.start_et,end_et:$path.end_et,duration_hm:fn::hm($path.derived.duration_s??0),
        distance_mi:IF $path.derived.distance_m!=NONE THEN math::fixed($path.derived.distance_m/1609.344f,2) ELSE NONE END,
        alignment:$path.derived.alignment,activity:$path.derived.trip,point_count:$path.point_count,
        points:(SELECT VALUE [point.coordinates[0],point.coordinates[1],time::unix(time)] FROM $fixes),
        point_times_et:(SELECT VALUE fn::et(time) FROM $fixes),point_noise:(SELECT VALUE noise FROM $fixes),
        point_noise_m:(SELECT VALUE noise_m FROM $fixes),noise_points:(SELECT VALUE count() FROM $fixes WHERE noise=true GROUP ALL)[0]??0,
        code:string::concat(time::format(fn::local($first),'%Y%m%d_%H%M'),'_P')};
} COMMENT 'Construct one existing public path row from its actual track id and a single bounded ordered fix read. Inputs: source track and validated options. Output: original path columns with effective point tuples; single-point paths retain one point without an invalid line or fabricated second fix. Avoids ambiguous nested parent scopes and five duplicate point reads. No source, registry or derived writes';
