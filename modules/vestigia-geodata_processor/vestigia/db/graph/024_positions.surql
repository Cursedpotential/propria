-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): the position table, every moment a record puts the person at a coordinate, in time order.
-- Byline: Claude Code · Opus · 2026-11-13 (merge plan step F). Owner 2026-11-13 03:59-04:00: "a table that's not only path
-- points, but all of the points, in time order, regardless of whether it was a visit or an activity or a path point";
-- "You would need to split the activities"; "Visits will always be the same, but you would have the same point at two
-- different times." Design: docs/plans/2026-11-13-one-geo-database.md, "The position table".
-- Derived and rebuildable at any time by fn::build_positions; the visits, trips, tracks, points and their verbatim JSON
-- are not changed or replaced. Trip memories have no coordinate and are not in it.
-- Rows per source record: a path point 1 (kind point, its time and coordinate); a visit 2 (arrived at start, left at
-- end, both at the visit's coordinate); an activity 2 (started at start at its start coordinate, ended at end at its end
-- coordinate). A bare point from another source will be 1 row of kind point.
-- id [export sha, time, kind, source segment, seq] (seq = the point's seq, 0 for visits and activities), so the table is
-- read by one id range per export and paged by a cursor on (time, kind, segment, seq), with the export as the last tie-break
-- when two exports share all four. At one instant the kinds sort as text: arrived, ended, left, point, started.

DEFINE TABLE OVERWRITE position SCHEMAFULL
    COMMENT 'One moment a record puts the person at a coordinate (path point, visit arrival or departure, activity start or end). id = [export sha, time, kind, segment, seq]. Built by fn::build_positions, read by fn::positions';
DEFINE FIELD OVERWRITE export  ON position TYPE record<export> COMMENT 'The export the source record belongs to';
DEFINE FIELD OVERWRITE person  ON position TYPE option<record<person>> COMMENT 'The person who recorded that export';
DEFINE FIELD OVERWRITE kind    ON position TYPE 'point' | 'arrived' | 'left' | 'started' | 'ended' COMMENT 'point: a path point; arrived, left: a visit; started, ended: an activity';
DEFINE FIELD OVERWRITE time    ON position TYPE datetime COMMENT 'UTC';
DEFINE FIELD OVERWRITE point   ON position TYPE geometry<point> COMMENT '[lng, lat] at full resolution';
DEFINE FIELD OVERWRITE source  ON position TYPE record<track_point | visited | trip> COMMENT 'The record this moment comes from; both rows of a visit or activity link to the same record';
DEFINE FIELD OVERWRITE segment ON position TYPE int COMMENT 'Segment of the source record in its export file';
DEFINE FIELD OVERWRITE seq     ON position TYPE int COMMENT 'Seq of a path point inside its path; 0 for visits and activities';
DEFINE FIELD OVERWRITE time_et ON position COMPUTED fn::et(time);

DEFINE FUNCTION OVERWRITE fn::build_positions($x: string) {
    LET $e = type::record('export', $x); LET $who = array::first(fn::export_people($x));
    LET $a = d'1900-01-01T00:00:00Z'; LET $z = d'9999-01-01T00:00:00Z';
    DELETE position:[$x, $a]..[$x, $z] RETURN NONE;
    -- one calendar year of source records per statement (the 16 MiB statement limit), from the year before the export's
    -- first record to the year after its last; a visit or activity is placed by its start, its second row may fall later
    FOR $y IN array::range(time::year($e.first_start) - 1, time::year($e.last_end) + 2) {
        LET $f = <datetime> string::concat($y, '-01-01T00:00:00Z'); LET $t = <datetime> string::concat($y + 1, '-01-01T00:00:00Z');
        INSERT INTO position (SELECT type::record('position', [$x, time, 'point', record::id(id)[2], seq]) AS id, $e AS export, $who AS person, 'point' AS kind,
                time, point, id AS source, record::id(id)[2] AS segment, seq FROM track_point:[$x, $f]..[$x, $t]) RETURN NONE;
        INSERT INTO position (SELECT type::record('position', [$x, start, 'arrived', segment, 0]) AS id, $e AS export, $who AS person, 'arrived' AS kind,
                start AS time, point ?? out.point AS point, id AS source, segment, 0 AS seq FROM visited:[$x, $f]..[$x, $t] WHERE (point ?? out.point) != NONE) RETURN NONE;
        INSERT INTO position (SELECT type::record('position', [$x, end, 'left', segment, 0]) AS id, $e AS export, $who AS person, 'left' AS kind,
                end AS time, point ?? out.point AS point, id AS source, segment, 0 AS seq FROM visited:[$x, $f]..[$x, $t] WHERE (point ?? out.point) != NONE) RETURN NONE;
        INSERT INTO position (SELECT type::record('position', [$x, start, 'started', segment, 0]) AS id, $e AS export, $who AS person, 'started' AS kind,
                start AS time, from_point ?? from.point AS point, id AS source, segment, 0 AS seq FROM trip:[$x, $f]..[$x, $t] WHERE (from_point ?? from.point) != NONE) RETURN NONE;
        INSERT INTO position (SELECT type::record('position', [$x, end, 'ended', segment, 0]) AS id, $e AS export, $who AS person, 'ended' AS kind,
                end AS time, to_point ?? out.point AS point, id AS source, segment, 0 AS seq FROM trip:[$x, $f]..[$x, $t] WHERE (to_point ?? out.point) != NONE) RETURN NONE;
    };
    LET $by = SELECT kind, count() AS n FROM position:[$x, $a]..[$x, $z] GROUP BY kind;
    RETURN { rows: math::sum($by.n) ?? 0, by_kind: $by,
             expected: (SELECT count() AS n FROM track_point:[$x, $a]..[$x, $z] GROUP ALL)[0].n + 2 * (SELECT count() AS n FROM visited:[$x, $a]..[$x, $z] GROUP ALL)[0].n
                       + 2 * (SELECT count() AS n FROM trip:[$x, $a]..[$x, $z] GROUP ALL)[0].n };
} COMMENT 'Delete and rebuild the position rows of export x (sha256 text): one per path point, two per visit (arrived, left), two per activity (started, ended), each with export, person, kind, time, point, source record, segment and seq. A visit or activity with no coordinate gets no row. Returns rows by kind and the expected count (points + 2 x visits + 2 x activities)';

-- Options: export / person / format (fn::scope; every export when none), from, to (UTC, default the whole record), limit
-- (rows per page, default 500, 1 to 5000), cursor (the next_cursor of the previous page: { time, kind, segment, seq,
-- export }). Each export is read by its own id range from just after the cursor, a page plus one row each, and the rows
-- are merged in (time, kind, segment, seq, export) order; nothing sorts the whole window.
DEFINE FUNCTION OVERWRITE fn::positions($o: option<object>) {
    LET $xs = fn::scope($o).exports;
    LET $from = <datetime> ($o.from ?? d'1900-01-01T00:00:00Z'); LET $to = <datetime> ($o.to ?? d'9999-01-01T00:00:00Z');
    LET $lim = math::min([math::max([$o.limit ?? 500, 1]), 5000]);
    LET $c = $o.cursor;
    LET $ct = IF $c != NONE THEN <datetime> $c.time ELSE NONE END;
    LET $total = math::sum(array::map($xs, |$x: string| (SELECT count() AS n FROM position:[$x, $from]..[$x, $to] GROUP ALL)[0].n ?? 0)) ?? 0;
    LET $read = array::flatten(array::map($xs, |$x: string|
        IF $c = NONE THEN (SELECT id, export, person, kind, time, point, source, segment, seq FROM position:[$x, $from]..[$x, $to] LIMIT $lim + 1)
        -- an export that sorts after the cursor's export may hold a row with the same (time, kind, segment, seq): keep it
        ELSE IF $x > <string> $c.export THEN (SELECT id, export, person, kind, time, point, source, segment, seq FROM position:[$x, $ct, $c.kind, $c.segment, $c.seq]..[$x, $to] LIMIT $lim + 1)
        ELSE (SELECT id, export, person, kind, time, point, source, segment, seq FROM position:[$x, $ct, $c.kind, $c.segment, $c.seq]>..[$x, $to] LIMIT $lim + 1) END));
    LET $merged = SELECT *, record::id(export) AS x FROM $read ORDER BY time, kind, segment, seq, x;
    LET $page = array::slice($merged, 0, $lim);
    LET $last = array::last($page);
    LET $interpreted = array::map($page, |$row: object| fn::location_position($row, $o));
    RETURN fn::location_result(({
        rows: (SELECT fn::et(time) AS time_et, time AS time_utc, kind, point.coordinates[1] AS lat, point.coordinates[0] AS lng, fn::latlng(point) AS latlng,
                      (IF effective_location.using_verified = true THEN verified_location.address ?? verified_location.label ELSE fn::spot_text(point).address END) ?? (IF kind = 'point' THEN (source->resolved_to[WHERE hit_id != NONE].out.radar.hits[0].formattedAddress)[0] END) AS address,
                      (IF effective_location.using_verified = true THEN verified_location.label ELSE fn::spot_text(point).place END) ?? (IF kind = 'point' THEN (source->resolved_to[WHERE hit_id != NONE].out.radar.hits[0].placeLabel)[0] END) AS place_name,
                      fn::map_link(point) AS map_link, source, segment, seq, x AS export, person
               FROM $interpreted),
        next_cursor: IF array::len($merged) > $lim THEN { time: $last.time, kind: $last.kind, segment: $last.segment, seq: $last.seq, export: $last.x } ELSE NONE END,
        total_in_window: $total, limit: $lim, from: $from, to: $to }), $o);
} COMMENT 'One page of the position table for the exports in scope (export / person / format; every export when none) in [from, to), in time order: Eastern and UTC time, kind (point, arrived, left, started, ended), lat and lng, "lat, lng" text, the spot address and place name (the location label at the same 4-decimal key; for a path point without one, the Radar answer its own coordinate resolved to), Maps link, source record, segment, seq, export and person. Options limit (default 500, at most 5000) and cursor (the next_cursor of the previous page); next_cursor is NONE on the last page; total_in_window counts every row in the window';
