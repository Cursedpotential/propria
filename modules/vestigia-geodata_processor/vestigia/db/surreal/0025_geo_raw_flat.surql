-- Vestigia geo (analysis/geo): the whole export as one flat list, as close to the source as it is stored.
-- Byline: Claude Code · Fable 5.2 · 2026-11-13. Owner 2026-11-13 02:54: "a complete flattened, mostly raw ... human readable
-- at the same time, as raw as possible, with all of the data, all of the points ... so that I can validate and
-- troubleshoot and double check."
-- Read-only. One row per source segment (visit, activity, path) in the export's own order, and under each path one row
-- per point of it. Nothing is merged, labelled, corrected or left out; no address lookups are joined in.
-- STATUS 2026-11-16 (Claude Code · Opus 5.5): installed on live analysis/geo and identical to this file (INFO FOR DB read
-- back). Shares the number 0025 with 0025_geo_scoped_events.surql. The unregistered georaw workflow (branch
-- wip/georaw-20261114) covers the same raw-flat need; one feature per capability, so when it lands it replaces or reuses
-- this function rather than running beside it.

DEFINE FUNCTION OVERWRITE fn::geo_raw_flat($src: record<geo_source>, $from: datetime, $to: datetime, $limit: int) {
    LET $v = SELECT segment_index, 'visit' AS kind, fn::geo_et(start_utc) AS start_et, fn::geo_et(end_utc) AS end_et,
                    raw.startTime AS start_recorded, raw.endTime AS end_recorded, start_utc, end_utc, start_offset_min AS utc_offset_min,
                    location.coordinates[1] AS lat, location.coordinates[0] AS lng, hierarchy_level, semantic_type, place_id,
                    visit_probability, place_probability, raw
             FROM geo_visit WHERE source = $src AND start_utc >= $from AND start_utc < $to;
    LET $a = SELECT segment_index, 'activity' AS kind, fn::geo_et(start_utc) AS start_et, fn::geo_et(end_utc) AS end_et,
                    raw.startTime AS start_recorded, raw.endTime AS end_recorded, start_utc, end_utc, end_offset_min AS utc_offset_min,
                    start_location.coordinates[1] AS lat, start_location.coordinates[0] AS lng,
                    end_location.coordinates[1] AS end_lat, end_location.coordinates[0] AS end_lng,
                    activity_type, activity_probability, distance_meters, raw
             FROM geo_activity WHERE source = $src AND start_utc >= $from AND start_utc < $to;
    LET $p = SELECT segment_index, 'path' AS kind, fn::geo_et(start_utc) AS start_et, fn::geo_et(end_utc) AS end_et, start_utc, end_utc, point_count
             FROM geo_path WHERE source = $src AND start_utc >= $from AND start_utc < $to;
    LET $t = SELECT segment_index, seq, 'point' AS kind, fn::geo_et(time_utc) AS start_et, time_utc AS start_utc,
                    location.coordinates[1] AS lat, location.coordinates[0] AS lng
             FROM geo_point WHERE source = $src AND time_utc >= $from AND time_utc < $to;
    LET $all = array::concat(array::concat($v, $a), array::concat($p, $t));
    RETURN { segments: array::len($v) + array::len($a) + array::len($p), points: array::len($t), total: array::len($all), limit: $limit,
             rows: (SELECT * FROM $all ORDER BY segment_index, seq LIMIT $limit) };
} COMMENT "The export flat and as stored: every visit, activity and path segment starting in [from, to) in the export's own order (segment_index), and each path's points under it (seq), with the times as Google wrote them, UTC, Eastern, coordinates, Google's own fields and the segment's verbatim JSON. Returns { segments, points, total, limit, rows }";
