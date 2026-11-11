-- Vestigia geo: the request key, and the key -> call lookup that makes matching an id read instead of a search.
-- Byline: Claude Code · Fable 5.2 · 2026-11-10
-- Target: surreal-analysis (SurrealDB 4.0.1), NS analysis, DB geo. Needs 0004 (geo_radar), 0023 (request_real).
--
-- Ported from the owner's Python (plan approved 2026-11-10 21:57):
--   coordinate_utils.py:35-36     round to 4 decimals for comparison only; the original coordinate is kept
--   create_api_orders.py:91-97    one order per 4-decimal key
--   api_caller.py:62,234-235      skip a call when the key is cached (his check ran at 3 decimals: the bug; here it is 4)
-- The key is TEXT with exactly four decimals ("42.5334,-83.1140"), so a trailing zero can never be dropped.
-- This file is the only place a key is computed: ops/radar_reverse.py asks the database for keys and never rounds.
--
--   geo_radar_key:⟨key⟩ { call }   one row per key that has been asked, pointing at the cached call. A key is here
--                                  whether or not Radar returned an address (geo_radar.answered), so it is not asked twice.
-- A key is recorded only where that key text is what was sent (owner 22:02: "you don't backfill info you don't have").
-- The rows loaded from locations.db and the old JSON caches were asked at full precision or at an unknown key, so
-- their key is NONE and they have no geo_radar_key row. Only calls made by ops/radar_reverse.py (source_file
-- 'radar-api:...', the coordinate sent = the key text) carry a key.

USE NS analysis DB geo;

DEFINE FUNCTION OVERWRITE fn::geo_num4($v: number) {
    LET $n = <int> math::round($v * 10000);
    LET $a = math::abs($n);
    LET $f = <string> ($a % 10000);
    RETURN string::concat(IF $n < 0 THEN '-' ELSE '' END, <string> (<int> math::floor($a / 10000)), '.',
                          string::repeat('0', 4 - string::len($f)), $f);
} COMMENT 'A number as text with exactly four decimals (rounded): -83.114 -> "-83.1140"';

DEFINE FUNCTION OVERWRITE fn::geo_key4($p: geometry<point>) {
    RETURN string::concat(fn::geo_num4($p.coordinates[1]), ',', fn::geo_num4($p.coordinates[0]));
} COMMENT 'A point -> its request key "lat,lng", each with exactly four decimals. The record keeps its full coordinate';

DEFINE FIELD IF NOT EXISTS key         ON geo_radar TYPE option<string> COMMENT 'The key text that was sent as the coordinates parameter; NONE on rows loaded from older caches (not backfilled)';
DEFINE FIELD IF NOT EXISTS layers_sent ON geo_radar TYPE option<string> COMMENT 'The layers parameter sent; NONE = none sent (Radar then returns address and coarse layers) or not recorded by the earlier tool';
DEFINE FIELD IF NOT EXISTS answered    ON geo_radar TYPE option<bool> COMMENT 'True when the response holds an address with formattedAddress, latitude and longitude (the owner validate_geocode_details rule)';

DEFINE TABLE IF NOT EXISTS geo_radar_key SCHEMAFULL COMMENT 'Request key -> the cached call made for it. Record id is the key text';
DEFINE FIELD IF NOT EXISTS call ON geo_radar_key TYPE record<geo_radar>;

UPDATE geo_radar SET key = IF string::starts_with(source_file, 'radar-api:') THEN fn::geo_key4(request) ELSE NONE END,
                     answered = (result != NONE AND formatted_address != NONE) RETURN NONE;
DELETE geo_radar_key RETURN NONE;
FOR $r IN (SELECT id, key FROM geo_radar WHERE key != NONE) {
    UPSERT type::record('geo_radar_key', $r.key) SET call = $r.id RETURN NONE;
};
DEFINE INDEX IF NOT EXISTS geo_radar_key_unique ON geo_radar FIELDS key UNIQUE;

DEFINE FUNCTION OVERWRITE fn::geo_call_for($p: geometry<point>) {
    RETURN type::record('geo_radar_key', fn::geo_key4($p)).call;
} COMMENT 'The cached call made for the request key of this point, or NONE when that key has not been asked. An id read; no distance search';
