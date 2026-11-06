-- Vestigia geo tables in the platform analysis namespace.
-- Byline: Claude Code · Fable 5.1 · 2026-11-05
-- Target: surreal-case instance, NS analysis, DB brain_tenant_propria (owner, 2026-11-05: geo data
-- lives in analysis so anything there can link to it; links only work inside one database, so the
-- tables sit beside the Brain's tables; the Brain's own tables are not touched).
-- Every statement is IF NOT EXISTS: re-running is a no-op. Applied by ops/load_timeline_surreal.py.
-- Record ids: geo_source:⟨sha256⟩; geo_visit / geo_activity / geo_path / geo_exception:[sha256, segment_index];
-- geo_point:[sha256, segment_index, seq]. Coordinates are (longitude, latitude) GeoJSON order.

USE NS analysis DB brain_tenant_propria;

-- One row per distinct export file (by sha256). Two files with the same bytes are one source.
DEFINE TABLE IF NOT EXISTS geo_source SCHEMAFULL
    COMMENT 'A Google Timeline export file (semanticSegments format), keyed by sha256';
DEFINE FIELD IF NOT EXISTS sha256        ON geo_source TYPE string;
DEFINE FIELD IF NOT EXISTS file_names    ON geo_source TYPE array<string>;
DEFINE FIELD IF NOT EXISTS bytes         ON geo_source TYPE int;
DEFINE FIELD IF NOT EXISTS format        ON geo_source TYPE string DEFAULT 'google_timeline_semantic_segments';
DEFINE FIELD IF NOT EXISTS subject       ON geo_source TYPE option<string>
    COMMENT 'Whose device/account produced it; set by the owner, never inferred';
DEFINE FIELD IF NOT EXISTS segment_count ON geo_source TYPE int;
DEFINE FIELD IF NOT EXISTS point_count   ON geo_source TYPE int;
DEFINE FIELD IF NOT EXISTS first_start   ON geo_source TYPE option<datetime>;
DEFINE FIELD IF NOT EXISTS last_end      ON geo_source TYPE option<datetime>;
DEFINE FIELD IF NOT EXISTS loaded_at     ON geo_source TYPE datetime DEFAULT time::now();
DEFINE FIELD IF NOT EXISTS loader        ON geo_source TYPE string;
DEFINE INDEX IF NOT EXISTS geo_source_sha ON geo_source FIELDS sha256 UNIQUE;

-- Visits: a stay at a place (Google's placeVisit), hierarchy_level 0 = top, 1 = nested stop.
DEFINE TABLE IF NOT EXISTS geo_visit SCHEMAFULL COMMENT 'Timeline visit segment';
DEFINE FIELD IF NOT EXISTS source            ON geo_visit TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS segment_index     ON geo_visit TYPE int;
DEFINE FIELD IF NOT EXISTS start_utc         ON geo_visit TYPE datetime;
DEFINE FIELD IF NOT EXISTS end_utc           ON geo_visit TYPE datetime;
DEFINE FIELD IF NOT EXISTS start_offset_min  ON geo_visit TYPE option<int>;
DEFINE FIELD IF NOT EXISTS end_offset_min    ON geo_visit TYPE option<int>;
DEFINE FIELD IF NOT EXISTS hierarchy_level   ON geo_visit TYPE option<int>;
DEFINE FIELD IF NOT EXISTS visit_probability ON geo_visit TYPE option<float>;
DEFINE FIELD IF NOT EXISTS place_id          ON geo_visit TYPE option<string>;
DEFINE FIELD IF NOT EXISTS semantic_type     ON geo_visit TYPE option<string>;
DEFINE FIELD IF NOT EXISTS place_probability ON geo_visit TYPE option<float>;
DEFINE FIELD IF NOT EXISTS location          ON geo_visit TYPE geometry<point>;
DEFINE FIELD IF NOT EXISTS raw               ON geo_visit TYPE object FLEXIBLE;
DEFINE INDEX IF NOT EXISTS geo_visit_start   ON geo_visit FIELDS start_utc;
DEFINE INDEX IF NOT EXISTS geo_visit_place   ON geo_visit FIELDS place_id;
DEFINE INDEX IF NOT EXISTS geo_visit_type    ON geo_visit FIELDS semantic_type;
DEFINE INDEX IF NOT EXISTS geo_visit_source  ON geo_visit FIELDS source;

-- Activities: movement between places (Google's activitySegment). raw_type 'timelineMemory' rows
-- are Google's trip memories, folded in with their trip fields kept.
DEFINE TABLE IF NOT EXISTS geo_activity SCHEMAFULL COMMENT 'Timeline activity segment (movement)';
DEFINE FIELD IF NOT EXISTS source                 ON geo_activity TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS segment_index          ON geo_activity TYPE int;
DEFINE FIELD IF NOT EXISTS raw_type               ON geo_activity TYPE string;
DEFINE FIELD IF NOT EXISTS start_utc              ON geo_activity TYPE datetime;
DEFINE FIELD IF NOT EXISTS end_utc                ON geo_activity TYPE datetime;
DEFINE FIELD IF NOT EXISTS start_offset_min       ON geo_activity TYPE option<int>;
DEFINE FIELD IF NOT EXISTS end_offset_min         ON geo_activity TYPE option<int>;
DEFINE FIELD IF NOT EXISTS activity_type          ON geo_activity TYPE option<string>;
DEFINE FIELD IF NOT EXISTS activity_probability   ON geo_activity TYPE option<float>;
DEFINE FIELD IF NOT EXISTS distance_meters        ON geo_activity TYPE option<float>;
DEFINE FIELD IF NOT EXISTS start_location         ON geo_activity TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS end_location           ON geo_activity TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS trip_distance_from_origin_km ON geo_activity TYPE option<float>;
DEFINE FIELD IF NOT EXISTS trip_destination_place_ids  ON geo_activity TYPE option<array<string>>;
DEFINE FIELD IF NOT EXISTS raw                    ON geo_activity TYPE object FLEXIBLE;
DEFINE INDEX IF NOT EXISTS geo_activity_start  ON geo_activity FIELDS start_utc;
DEFINE INDEX IF NOT EXISTS geo_activity_type   ON geo_activity FIELDS activity_type;
DEFINE INDEX IF NOT EXISTS geo_activity_source ON geo_activity FIELDS source;

-- Paths: a timelinePath segment (a window of timestamped points). line is NONE for one-point paths.
DEFINE TABLE IF NOT EXISTS geo_path SCHEMAFULL COMMENT 'Timeline path segment (window of points)';
DEFINE FIELD IF NOT EXISTS source        ON geo_path TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS segment_index ON geo_path TYPE int;
DEFINE FIELD IF NOT EXISTS start_utc     ON geo_path TYPE datetime;
DEFINE FIELD IF NOT EXISTS end_utc       ON geo_path TYPE datetime;
DEFINE FIELD IF NOT EXISTS point_count   ON geo_path TYPE int;
DEFINE FIELD IF NOT EXISTS line          ON geo_path TYPE option<geometry<line>>;
DEFINE INDEX IF NOT EXISTS geo_path_start  ON geo_path FIELDS start_utc;
DEFINE INDEX IF NOT EXISTS geo_path_source ON geo_path FIELDS source;

-- Points: one timestamped position inside a path, in file order (seq).
DEFINE TABLE IF NOT EXISTS geo_point SCHEMAFULL COMMENT 'One timestamped position of a timeline path';
DEFINE FIELD IF NOT EXISTS source        ON geo_point TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS path          ON geo_point TYPE record<geo_path>;
DEFINE FIELD IF NOT EXISTS segment_index ON geo_point TYPE int;
DEFINE FIELD IF NOT EXISTS seq           ON geo_point TYPE int;
DEFINE FIELD IF NOT EXISTS time_utc      ON geo_point TYPE datetime;
DEFINE FIELD IF NOT EXISTS location      ON geo_point TYPE geometry<point>;
DEFINE INDEX IF NOT EXISTS geo_point_time   ON geo_point FIELDS time_utc;
DEFINE INDEX IF NOT EXISTS geo_point_path   ON geo_point FIELDS path;
DEFINE INDEX IF NOT EXISTS geo_point_source ON geo_point FIELDS source;

-- Exceptions: segments that did not route to a table (kept verbatim, with the reason).
DEFINE TABLE IF NOT EXISTS geo_exception SCHEMAFULL COMMENT 'Timeline segment that did not parse';
DEFINE FIELD IF NOT EXISTS source        ON geo_exception TYPE record<geo_source>;
DEFINE FIELD IF NOT EXISTS segment_index ON geo_exception TYPE int;
DEFINE FIELD IF NOT EXISTS reason        ON geo_exception TYPE string;
DEFINE FIELD IF NOT EXISTS raw           ON geo_exception TYPE object FLEXIBLE;
