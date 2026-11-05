-- Google Timeline (on-device export, semanticSegments) -> DuckDB tables
-- Byline: Claude Code · Fable 5.1 · 2026-11-05
-- Template run by explode_timeline_duckdb.py, which fills {INPUT_FILES} (a SQL list literal of
-- forward-slash paths) and {OUT_DIR} (forward-slash directory, no trailing slash).
-- Contract (same as t001 / ADR-0005): every segment becomes exactly one row in visits, activities,
-- timeline_paths, or exceptions. Raw JSON is kept on every row. Nothing in the inputs is modified.
-- Re-runnable: CREATE OR REPLACE throughout.

SET TimeZone = 'UTC';

-- ---------------------------------------------------------------- sources
CREATE OR REPLACE TABLE sources AS
SELECT
    regexp_extract(filename, '[^/\\]+$')      AS source_file,
    filename                                  AS source_path,
    size                                      AS source_bytes,
    sha256(content)                           AS source_sha256
FROM read_blob({INPUT_FILES});

-- ---------------------------------------------------------------- raw segments (order kept)
CREATE OR REPLACE TABLE raw_segments AS
WITH files AS (
    SELECT
        regexp_extract(filename, '[^/\\]+$') AS source_file,
        semanticSegments, rawSignals, userLocationProfile
    FROM read_json({INPUT_FILES},
                   columns = {semanticSegments: 'JSON[]', rawSignals: 'JSON[]', userLocationProfile: 'JSON'},
                   maximum_object_size = 300000000,
                   filename = true)
)
SELECT
    f.source_file,
    s.source_sha256,
    generate_subscripts(f.semanticSegments, 1) AS segment_index,
    unnest(f.semanticSegments)                 AS seg
FROM files f
JOIN sources s USING (source_file);

-- Helpers as macros ------------------------------------------------------------
CREATE OR REPLACE MACRO ll_lat(x) AS try_cast(split_part(replace(x, '°', ''), ',', 1) AS DOUBLE);
CREATE OR REPLACE MACRO ll_lng(x) AS try_cast(trim(split_part(replace(x, '°', ''), ',', 2)) AS DOUBLE);
CREATE OR REPLACE MACRO seg_kind(seg) AS
    CASE
        WHEN (seg ->> 'startTime') IS NULL          THEN 'exception'
        WHEN (seg -> 'visit')          IS NOT NULL  THEN 'visit'
        WHEN (seg -> 'activity')       IS NOT NULL  THEN 'activity'
        WHEN (seg -> 'timelineMemory') IS NOT NULL  THEN 'timelineMemory'
        WHEN (seg -> 'timelinePath')   IS NOT NULL  THEN 'timelinePath'
        ELSE 'exception'
    END;

-- ---------------------------------------------------------------- visits
CREATE OR REPLACE TABLE visits AS
SELECT
    source_file, source_sha256, segment_index,
    seg ->> 'startTime'                                       AS start_time_raw,
    seg ->> 'endTime'                                         AS end_time_raw,
    (seg ->> 'startTime')::TIMESTAMPTZ                        AS start_utc,
    (seg ->> 'endTime')::TIMESTAMPTZ                          AS end_utc,
    (seg ->> 'startTimeTimezoneUtcOffsetMinutes')::INTEGER    AS start_offset_min,
    (seg ->> 'endTimeTimezoneUtcOffsetMinutes')::INTEGER      AS end_offset_min,
    (seg -> 'visit' ->> 'hierarchyLevel')::INTEGER            AS hierarchy_level,
    (seg -> 'visit' ->> 'probability')::DOUBLE                AS visit_probability,
    seg -> 'visit' -> 'topCandidate' ->> 'placeId'            AS place_id,
    seg -> 'visit' -> 'topCandidate' ->> 'semanticType'       AS semantic_type,
    (seg -> 'visit' -> 'topCandidate' ->> 'probability')::DOUBLE AS place_probability,
    ll_lat(seg -> 'visit' -> 'topCandidate' -> 'placeLocation' ->> 'latLng') AS lat,
    ll_lng(seg -> 'visit' -> 'topCandidate' -> 'placeLocation' ->> 'latLng') AS lng,
    seg                                                       AS raw
FROM raw_segments
WHERE seg_kind(seg) = 'visit';

-- ---------------------------------------------------------------- activities (+ timelineMemory trips, folded)
CREATE OR REPLACE TABLE activities AS
SELECT
    source_file, source_sha256, segment_index,
    seg_kind(seg)                                             AS raw_type,     -- 'activity' | 'timelineMemory'
    seg ->> 'startTime'                                       AS start_time_raw,
    seg ->> 'endTime'                                         AS end_time_raw,
    (seg ->> 'startTime')::TIMESTAMPTZ                        AS start_utc,
    (seg ->> 'endTime')::TIMESTAMPTZ                          AS end_utc,
    (seg ->> 'startTimeTimezoneUtcOffsetMinutes')::INTEGER    AS start_offset_min,
    (seg ->> 'endTimeTimezoneUtcOffsetMinutes')::INTEGER      AS end_offset_min,
    seg -> 'activity' -> 'topCandidate' ->> 'type'            AS activity_type,
    (seg -> 'activity' -> 'topCandidate' ->> 'probability')::DOUBLE AS activity_probability,
    (seg -> 'activity' ->> 'distanceMeters')::DOUBLE          AS distance_meters,
    ll_lat(seg -> 'activity' -> 'start' ->> 'latLng')         AS start_lat,
    ll_lng(seg -> 'activity' -> 'start' ->> 'latLng')         AS start_lng,
    ll_lat(seg -> 'activity' -> 'end' ->> 'latLng')           AS end_lat,
    ll_lng(seg -> 'activity' -> 'end' ->> 'latLng')           AS end_lng,
    (seg -> 'timelineMemory' -> 'trip' ->> 'distanceFromOriginKms')::DOUBLE AS trip_distance_from_origin_km,
    (seg -> 'timelineMemory' -> 'trip' -> 'destinations')::VARCHAR          AS trip_destinations_json,
    seg                                                       AS raw
FROM raw_segments
WHERE seg_kind(seg) IN ('activity', 'timelineMemory');

-- ---------------------------------------------------------------- timeline_paths (one row per path segment)
CREATE OR REPLACE TABLE timeline_paths AS
SELECT
    source_file, source_sha256, segment_index,
    seg ->> 'startTime'                                       AS start_time_raw,
    seg ->> 'endTime'                                         AS end_time_raw,
    (seg ->> 'startTime')::TIMESTAMPTZ                        AS start_utc,
    (seg ->> 'endTime')::TIMESTAMPTZ                          AS end_utc,
    json_array_length(seg -> 'timelinePath')                  AS point_count,
    seg                                                       AS raw
FROM raw_segments
WHERE seg_kind(seg) = 'timelinePath';

-- ---------------------------------------------------------------- points (one row per timelinePath point, order kept)
CREATE OR REPLACE TABLE points AS
WITH p AS (
    SELECT
        source_file, source_sha256, segment_index,
        generate_subscripts(from_json(seg -> 'timelinePath', '["JSON"]'), 1) AS seq,
        unnest(from_json(seg -> 'timelinePath', '["JSON"]'))                 AS pt
    FROM raw_segments
    WHERE seg_kind(seg) = 'timelinePath'
)
SELECT
    source_file, source_sha256, segment_index, seq,
    pt ->> 'time'                   AS time_raw,
    (pt ->> 'time')::TIMESTAMPTZ    AS time_utc,
    ll_lat(pt ->> 'point')          AS lat,
    ll_lng(pt ->> 'point')          AS lng,
    pt ->> 'point'                  AS point_raw
FROM p;

-- ---------------------------------------------------------------- exceptions (anything that did not route)
CREATE OR REPLACE TABLE exceptions AS
SELECT
    source_file, source_sha256, segment_index,
    CASE
        WHEN (seg ->> 'startTime') IS NULL AND (seg ->> 'starttime') IS NOT NULL
            THEN 'keys lowercased (hand-edited record)'
        WHEN (seg ->> 'startTime') IS NULL THEN 'no startTime'
        ELSE 'unknown segment shape: ' || json_keys(seg)::VARCHAR
    END AS reason,
    seg AS raw
FROM raw_segments
WHERE seg_kind(seg) = 'exception';

-- ---------------------------------------------------------------- parquet copies
COPY visits         TO '{OUT_DIR}/visits.parquet'         (FORMAT PARQUET);
COPY activities     TO '{OUT_DIR}/activities.parquet'     (FORMAT PARQUET);
COPY timeline_paths TO '{OUT_DIR}/timeline_paths.parquet' (FORMAT PARQUET);
COPY points         TO '{OUT_DIR}/points.parquet'         (FORMAT PARQUET);
COPY exceptions     TO '{OUT_DIR}/exceptions.parquet'     (FORMAT PARQUET);
