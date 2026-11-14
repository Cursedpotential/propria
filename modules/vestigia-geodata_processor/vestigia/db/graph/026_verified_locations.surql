-- Owner Verified location registry, independent of recorded coordinates and provider claims.
-- Target existing analysis/geo2, future consolidated Geo database. No source or provider table is changed.
-- One assignment identifies one source occurrence and endpoint role. History is append-only; undo appends.
-- Applying definitions does not create a place, assignment or state row. Writes require the commit function.
USE NS analysis DB geo2;

DEFINE TABLE IF NOT EXISTS verified_place SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS current_revision ON verified_place TYPE int;
DEFINE FIELD IF NOT EXISTS created_at ON verified_place TYPE datetime DEFAULT time::now();

DEFINE TABLE IF NOT EXISTS verified_place_revision SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS place ON verified_place_revision TYPE record<verified_place>;
DEFINE FIELD IF NOT EXISTS revision ON verified_place_revision TYPE int;
DEFINE FIELD IF NOT EXISTS payload ON verified_place_revision TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS created_at ON verified_place_revision TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS verified_place_revision_unique ON verified_place_revision FIELDS place, revision UNIQUE;

DEFINE TABLE IF NOT EXISTS verified_location_state SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS export ON verified_location_state TYPE record<export>;
DEFINE FIELD IF NOT EXISTS revision ON verified_location_state TYPE int;
DEFINE FIELD IF NOT EXISTS updated_at ON verified_location_state TYPE datetime DEFAULT time::now();

DEFINE TABLE IF NOT EXISTS verified_location_assignment SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS export ON verified_location_assignment TYPE record<export>;
DEFINE FIELD IF NOT EXISTS occurrence_key ON verified_location_assignment TYPE string;
DEFINE FIELD IF NOT EXISTS role ON verified_location_assignment TYPE string;
DEFINE FIELD IF NOT EXISTS payload ON verified_location_assignment TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS change_id ON verified_location_assignment TYPE record<verified_location_change>;
DEFINE FIELD IF NOT EXISTS revision ON verified_location_assignment TYPE int;
DEFINE INDEX IF NOT EXISTS verified_assignment_occurrence ON verified_location_assignment FIELDS export, occurrence_key, role UNIQUE;

DEFINE TABLE IF NOT EXISTS verified_location_origin SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS export ON verified_location_origin TYPE record<export>;
DEFINE FIELD IF NOT EXISTS map_name ON verified_location_origin TYPE string;
DEFINE FIELD IF NOT EXISTS origin_key ON verified_location_origin TYPE string;
DEFINE FIELD IF NOT EXISTS payload ON verified_location_origin TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS active ON verified_location_origin TYPE bool;
DEFINE FIELD IF NOT EXISTS change_id ON verified_location_origin TYPE record<verified_location_change>;
DEFINE FIELD IF NOT EXISTS revision ON verified_location_origin TYPE int;
DEFINE INDEX IF NOT EXISTS verified_origin_identity ON verified_location_origin FIELDS export, map_name, origin_key UNIQUE;

DEFINE TABLE IF NOT EXISTS verified_location_change SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS export ON verified_location_change TYPE record<export>;
DEFINE FIELD IF NOT EXISTS revision ON verified_location_change TYPE int;
DEFINE FIELD IF NOT EXISTS command_hash ON verified_location_change TYPE string;
DEFINE FIELD IF NOT EXISTS payload ON verified_location_change TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS created_at ON verified_location_change TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS verified_change_revision ON verified_location_change FIELDS export, revision UNIQUE;

DEFINE FUNCTION OVERWRITE fn::verified_places() {
    LET $places = SELECT id, current_revision FROM verified_place ORDER BY id;
    RETURN array::map($places, |$p| {
        LET $payload = type::record('verified_place_revision', [record::id($p.id), $p.current_revision]).payload;
        LET $active = SELECT export, map_name, origin_key FROM verified_location_origin
            WHERE active = true AND payload.place_id = <string> $p.id;
        RETURN object::extend($payload, {
            recorded_origins: array::filter($payload.recorded_origins ?? [], |$o| array::any($active, |$a|
                record::id($a.export) = $o.source_sha AND (
                    ($a.map_name = 'loc_keys' AND $a.origin_key = $o.recorded_loc_key)
                    OR ($a.map_name = 'google_places' AND $a.origin_key = $o.google_place_id)
                    OR ($a.map_name = 'graph_locations' AND $a.origin_key = $o.graph_location_key)
                )
            ))
        });
    });
} COMMENT 'Read current owner-created canonical places and only their currently active exact recorded origins; undone aliases stay in history without appearing active; provider caches are untouched';

DEFINE FUNCTION OVERWRITE fn::verified_record($x: string, $key: string, $role: string) {
    LET $a = type::record('verified_location_assignment', [$x, $key, $role]);
    LET $history = SELECT id, revision, payload, created_at FROM verified_location_change
        WHERE export = type::record('export', $x)
          AND array::any(payload.changes, |$c| $c.target.occurrence_key = $key AND $c.target.role = $role)
        ORDER BY revision DESC;
    RETURN {
        registry_revision: type::record('verified_location_state', $x).revision ?? 0,
        assignment: $a.payload,
        history: array::map($history, |$h| {
            LET $c = array::first(array::filter($h.payload.changes, |$c| $c.target.occurrence_key = $key AND $c.target.role = $role));
            RETURN { change_id: <string> $h.id, revision: $h.revision, created_at: $h.created_at,
                     attribution: $h.payload.attribution, reason: $h.payload.reason,
                     before: $c.before, after: $c.after, target: $c.target };
        })
    };
} COMMENT 'Read one source occurrence and role assignment and all retained append-only changes; no assignment returns NONE and revision zero when that export has no state';

DEFINE FUNCTION OVERWRITE fn::verified_context($xs: array<string>) {
    LET $assignments = object::from_entries(array::map($xs, |$x| {
        LET $a = SELECT occurrence_key, array::group([[role, payload]]) AS role_pairs
            FROM verified_location_assignment
            WHERE export = type::record('export', $x) AND payload.active = true GROUP BY occurrence_key;
        RETURN [$x, object::from_entries(array::map($a, |$g| [
            $g.occurrence_key, object::from_entries($g.role_pairs)
        ]))];
    }));
    LET $origins = object::from_entries(array::map($xs, |$x| {
        LET $o = SELECT * FROM verified_location_origin WHERE export = type::record('export', $x) AND active = true;
        RETURN [$x, object::from_entries(array::map(['loc_keys', 'google_places', 'graph_locations', 'occurrences'], |$m| [
            $m, object::from_entries(array::map(array::filter($o, |$r| $r.map_name = $m), |$r| [$r.origin_key, $r.payload]))
        ]))];
    }));
    RETURN {
        verification_revisions: object::from_entries(array::map($xs, |$x| [$x, type::record('verified_location_state', $x).revision ?? 0])),
        verified_assignments: $assignments, verified_place_origins: $origins
    };
} COMMENT 'Read server-authoritative assignment and exact-origin maps by export, occurrence and role with per-export revisions; unassigned records are not filtered and no proximity aliases are inferred';

DEFINE FUNCTION OVERWRITE fn::verified_commit($x: string, $command: object, $expected: int, $hash: string) {
    LET $e = type::record('export', $x);
    IF !record::exists($e) { THROW 'verified_source_missing'; };
    LET $change = type::record('verified_location_change', $command.change_key);
    IF record::exists($change) {
        IF $change.command_hash != $hash { THROW 'verified_preview_conflict'; };
        RETURN $change.payload.receipt;
    };
    LET $state = type::record('verified_location_state', $x);
    IF ($state.revision ?? 0) != $expected { THROW 'verified_revision_conflict'; };
    IF array::len($command.changes) = 0 OR array::len($command.changes) > 1000 { THROW 'verified_targets_required'; };
    LET $revision = $expected + 1;
    -- Optimistic checks and every write below share this function call's one database transaction.
    FOR $c IN $command.changes {
        LET $a = type::record('verified_location_assignment', [$x, $c.target.occurrence_key, $c.target.role]);
        IF $command.operation = 'undo' AND <string> $a.change_id != $command.undo_of { THROW 'verified_undo_superseded'; };
    };
    FOR $o IN $command.origins {
        LET $r = type::record('verified_location_origin', [$x, $o.map_name, $o.origin_key]);
        IF $command.operation = 'undo' {
            IF <string> $r.change_id != $command.undo_of { THROW 'verified_undo_superseded'; };
        } ELSE IF $r.active = true AND ($r.payload.place_id ?? $r.payload.location.place_id) != ($o.after.place_id ?? $o.after.location.place_id) {
            THROW 'verified_origin_conflict';
        };
    };
    IF $command.place_write != NONE {
        LET $p = type::record('verified_place', $command.place_write.place_key);
        IF ($p.current_revision ?? 0) != $command.place_write.expected_place_revision { THROW 'verified_place_revision_conflict'; };
        INSERT INTO verified_place_revision [{
            id: type::record('verified_place_revision', [$command.place_write.place_key, $command.place_write.payload.place_revision]),
            place: $p, revision: $command.place_write.payload.place_revision, payload: object::extend($command.place_write.payload, { created_at: time::now() })
        }] RETURN NONE;
        UPSERT $p SET current_revision = $command.place_write.payload.place_revision RETURN NONE;
    };
    LET $changes = array::map($command.changes, |$c| object::extend($c, {
        after: object::extend($c.after ?? { active: false }, {
            assignment_id: <string> type::record('verified_location_assignment', [$x, $c.target.occurrence_key, $c.target.role]),
            revision: $revision
        })
    }));
    FOR $c IN $changes {
        UPSERT type::record('verified_location_assignment', [$x, $c.target.occurrence_key, $c.target.role]) CONTENT {
            export: $e, occurrence_key: $c.target.occurrence_key, role: $c.target.role,
            payload: $c.after, change_id: $change, revision: $revision
        } RETURN NONE;
    };
    FOR $o IN $command.origins {
        UPSERT type::record('verified_location_origin', [$x, $o.map_name, $o.origin_key]) CONTENT {
            export: $e, map_name: $o.map_name, origin_key: $o.origin_key, payload: $o.after ?? {},
            active: $o.after != NONE, change_id: $change, revision: $revision
        } RETURN NONE;
    };
    LET $receipt = {
        change_id: <string> $change, revision: $revision, verification_revision: $revision,
        affected_count: $command.affected_count, assignment_count: array::len($changes)
    };
    INSERT INTO verified_location_change [{
        id: $change, export: $e, revision: $revision, command_hash: $hash,
        payload: { operation: $command.operation, undo_of: $command.undo_of,
            reason: $command.reason, attribution: $command.attribution,
            changes: $changes, origins: $command.origins, receipt: $receipt }
    }] RETURN NONE;
    UPSERT $state CONTENT { export: $e, revision: $revision, updated_at: time::now() } RETURN NONE;
    RETURN $receipt;
} COMMENT 'Atomically commit a server-validated preview with expected export revision: append change/place revision history, update active assignment/origin pointers and state; retries are idempotent by command id/hash; undo appends inactive assignments rather than deleting; recorded and provider tables are never written';
