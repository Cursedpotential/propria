-- Verified-location read overlay (draft, Codex GPT-6, 2026-11-13): requires 025; Recorded/empty snapshot preserves original values.
-- Vestigia geo graph (analysis/geo2): Google "timelineMemory" trip records.
-- Byline: Claude Code · Fable 5.2 · 2026-11-13. Owner 2026-11-13 03:29-03:30: "Those trips should still be somewhere in
-- there ... Just because it's missing the end point doesn't mean that that's not valuable data" and "that needs to be in
-- there with the rest of the records."
-- A timelineMemory segment has a start and end time, one or more destination place ids and a distance from the origin,
-- and no coordinates, so it cannot be a trip edge to a location (the graph build skipped it for that reason). It is kept
-- here whole, one record per segment, beside the visits, trips and tracks of the same export.
-- Claude Code · Opus · 2026-11-13: reads now take their scope from fn::scope (export / person / format in the options;
-- every export when none); visits_during counts the visits of the trip memory's own export.

DEFINE TABLE OVERWRITE trip_memory SCHEMAFULL
    COMMENT 'One Google timelineMemory trip segment: when, where to (place ids) and how far from the origin. id = [export sha, start, segment], like a trip';
DEFINE FIELD OVERWRITE export  ON trip_memory TYPE record<export> REFERENCE ON DELETE REJECT ASSERT record::exists($value);
DEFINE FIELD OVERWRITE person  ON trip_memory TYPE record<person> COMMENT 'The person the export is about';
DEFINE FIELD OVERWRITE segment ON trip_memory TYPE int COMMENT 'Position of the segment in the export file';
DEFINE FIELD OVERWRITE start   ON trip_memory TYPE datetime;
DEFINE FIELD OVERWRITE end     ON trip_memory TYPE datetime;
DEFINE FIELD OVERWRITE destination_place_ids ON trip_memory TYPE array<string> COMMENT 'Google place ids of the destinations, in the order given';
DEFINE FIELD OVERWRITE distance_from_origin_km ON trip_memory TYPE option<number> COMMENT 'distanceFromOriginKms as Google wrote it';
DEFINE FIELD OVERWRITE raw     ON trip_memory TYPE object FLEXIBLE COMMENT 'The segment exactly as it is in the export';
DEFINE FIELD OVERWRITE start_et ON trip_memory COMPUTED fn::et(start);
DEFINE FIELD OVERWRITE end_et   ON trip_memory COMPUTED fn::et(end);
DEFINE FIELD OVERWRITE duration_s  ON trip_memory COMPUTED time::unix(end) - time::unix(start);
DEFINE FIELD OVERWRITE duration_hm ON trip_memory COMPUTED fn::hm(time::unix(end) - time::unix(start));
DEFINE FIELD OVERWRITE distance_from_origin_mi ON trip_memory COMPUTED IF distance_from_origin_km != NONE THEN math::fixed(distance_from_origin_km / 1.609344f, 1) ELSE NONE END;
DEFINE FIELD OVERWRITE destination_links ON trip_memory COMPUTED array::map(destination_place_ids, |$p: any| string::concat('https://www.google.com/maps/place/?q=place_id:', $p))
    COMMENT 'A Google Maps link for each destination place id';
DEFINE INDEX OVERWRITE trip_memory_export_start ON trip_memory FIELDS export, start;

DEFINE FUNCTION OVERWRITE fn::trip_memories($o: option<object>) {
    LET $w = fn::win($o); LET $xs = fn::scope($o).exports;
    RETURN fn::location_result(((SELECT segment, start_et, end_et, duration_hm, distance_from_origin_km, distance_from_origin_mi, destination_place_ids, destination_links,
                   (SELECT VALUE { name: name, address: address } FROM place WHERE record::id(id) IN $parent.destination_place_ids) AS destinations_known,
                   (SELECT count() FROM fn::location_rows((SELECT VALUE id FROM visited WHERE export = $parent.export), $o) WHERE export = $parent.export AND level = 0 AND start < $parent.end AND end > $parent.start GROUP ALL)[0].count ?? 0 AS visits_during,
                   raw
            FROM trip_memory WHERE record::id(id)[0] INSIDE $xs AND end > $w.f AND start < $w.t ORDER BY start)), $o);
} COMMENT 'Google timelineMemory trip records of the exports in scope (export / person / format; every export when none) that overlap the window [from, to): when, how long, distance from the origin, each destination place id with a Google Maps link, what is known about those places, how many top-level visits fall inside the trip, and the untouched segment';
