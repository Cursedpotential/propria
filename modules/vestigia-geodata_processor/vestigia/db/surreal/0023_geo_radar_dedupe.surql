-- Vestigia geo: the geocode cache holds each distinct answer once. Repeats sit in a holding table, not deleted.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004 (geo_radar), 0020 (call_id).
--
-- Owner, 2026-11-10 21:19: "you need to dedupe your cache its dirty"; 21:46: approved the plan below.
--   * Two cached rows are the same answer when the returned point (6 decimals), formatted address, place label and layer
--     are all equal. A raw-response hash cannot be used: each response carries its own distance and currentTime.
--   * One row per answer stays in geo_radar: the highest-fidelity one (owner 21:49: "keep the highest fidelity as once
--     you round the request it should cover it"). Every other row leaves the cache; it is held whole in geo_radar_dup
--     with dup_of = the kept row, so the move can be undone from `row`.
--   * Then one row per 4-decimal request key: when several real requests round to the same key, the highest-fidelity
--     answer stays (place over address over postal code, then the most precise request, then the nearest answer).
--   * Rows within 20 m of another call that returned a DIFFERENT address are different answers and stay.
--   * request_real = false marks a kept row whose `request` is not a coordinate that was ever sent: the old ingest wrote
--     the answer point as the request (Ingest_all_data.py, "rounded coords as keys, which we ignore"), or the row came
--     from a geocoding_cache JSON keyed at 2-3 decimals. Such a row is an answer only; it must never count as an
--     exact-coordinate match.
-- The move itself is ops/radar_dedupe.py (plan first, then a verified move). This file only defines the shapes.

USE NS analysis DB geo;

DEFINE FIELD IF NOT EXISTS request_real ON geo_radar TYPE option<bool>
    COMMENT 'False when request is not a coordinate that was sent (answer point written as the request, or a 2-3 decimal cache key): answer only, never an exact match';

DEFINE TABLE IF NOT EXISTS geo_radar_dup SCHEMAFULL
    COMMENT 'Cached geocode rows taken out of geo_radar because geo_radar already holds the same answer. Same record key as the original row; nothing here is deleted';
DEFINE FIELD IF NOT EXISTS row         ON geo_radar_dup TYPE object FLEXIBLE COMMENT 'The whole original geo_radar row, for restore';
DEFINE FIELD IF NOT EXISTS request     ON geo_radar_dup TYPE geometry<point> COMMENT 'The coordinate this row was stored under';
DEFINE FIELD IF NOT EXISTS call_id     ON geo_radar_dup TYPE option<uuid> COMMENT 'call_id of the original row';
DEFINE FIELD IF NOT EXISTS source_file ON geo_radar_dup TYPE option<string>;
DEFINE FIELD IF NOT EXISTS dup_of      ON geo_radar_dup TYPE record<geo_radar> COMMENT 'The kept row with the same answer';
DEFINE FIELD IF NOT EXISTS reason      ON geo_radar_dup TYPE string COMMENT 'same_answer | same_key';
DEFINE FIELD IF NOT EXISTS moved_at    ON geo_radar_dup TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS geo_radar_dup_of ON geo_radar_dup FIELDS dup_of;
