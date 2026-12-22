-- Provider response storage foundation. Execute in explicitly selected Geo database.
-- No namespace, database, endpoint, provider credentials or private source paths embedded.
-- Preserve original payload and artifact/occurrence identity independently per provider.
-- Historical request coordinates and precision are optional: do not reconstruct missing
-- metadata by assuming the response coordinate was sent. Keep raw source objects intact.
-- Prior design references (review; do not execute legacy fixed-target SQL):
--   modules/vestigia-geodata_processor/vestigia/ops/load_src_caches.py
--   modules/vestigia-geodata_processor/vestigia/ops/radar_reverse.py
--   modules/vestigia-geodata_processor/vestigia/db/surreal/0020_geo_radar_match.surql
--   modules/vestigia-geodata_processor/vestigia/db/surreal/0023_geo_radar_dedupe.surql
--   modules/vestigia-geodata_processor/vestigia/db/surreal/0024_geo_radar_key.surql
-- Import adapters still require actual source-format inventory and independent tests.
BEGIN TRANSACTION;
DEFINE TABLE IF NOT EXISTS radar_geocode_response SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS source_sha256 ON TABLE radar_geocode_response TYPE string;
DEFINE FIELD IF NOT EXISTS source_record_locator ON TABLE radar_geocode_response TYPE string;
DEFINE FIELD IF NOT EXISTS payload_json ON TABLE radar_geocode_response TYPE string;
DEFINE FIELD IF NOT EXISTS payload_sha256 ON TABLE radar_geocode_response TYPE option<string>;
DEFINE FIELD IF NOT EXISTS requested_at ON TABLE radar_geocode_response TYPE option<datetime>;
DEFINE FIELD IF NOT EXISTS http_status ON TABLE radar_geocode_response TYPE option<int>;
DEFINE FIELD IF NOT EXISTS imported_at ON TABLE radar_geocode_response TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS source_occurrence ON TABLE radar_geocode_response FIELDS source_sha256, source_record_locator UNIQUE;
DEFINE TABLE IF NOT EXISTS google_place_response SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS source_sha256 ON TABLE google_place_response TYPE string;
DEFINE FIELD IF NOT EXISTS source_record_locator ON TABLE google_place_response TYPE string;
DEFINE FIELD IF NOT EXISTS payload_json ON TABLE google_place_response TYPE string;
DEFINE FIELD IF NOT EXISTS payload_sha256 ON TABLE google_place_response TYPE option<string>;
DEFINE FIELD IF NOT EXISTS requested_at ON TABLE google_place_response TYPE option<datetime>;
DEFINE FIELD IF NOT EXISTS http_status ON TABLE google_place_response TYPE option<int>;
DEFINE FIELD IF NOT EXISTS imported_at ON TABLE google_place_response TYPE datetime DEFAULT time::now();
DEFINE INDEX IF NOT EXISTS source_occurrence ON TABLE google_place_response FIELDS source_sha256, source_record_locator UNIQUE;
DEFINE FIELD IF NOT EXISTS request_position ON TABLE radar_geocode_response TYPE option<geometry<point>>;
DEFINE FIELD IF NOT EXISTS request_precision_m ON TABLE radar_geocode_response TYPE option<float>;
DEFINE FIELD IF NOT EXISTS google_place_id ON TABLE google_place_response TYPE option<string>;
COMMIT TRANSACTION;
