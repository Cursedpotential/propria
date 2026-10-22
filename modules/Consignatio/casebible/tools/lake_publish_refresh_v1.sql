-- Record every verified recurring publication object without overwriting historical pointer receipts.
-- Inputs: validated manifest rows from lake_publish_20261004.sh using LEDGER_TABLE=lake_publication_objects.
-- Outputs: additive lake artifact ledger. Effects: catalog-only table/rows; no inventory or corpus mutation.
-- Choose for recurring generations; keep the October4 ledger and publication unchanged.
-- Byline: Codex GPT-6, 2026-10-06.
CREATE TABLE IF NOT EXISTS raw_duck.lake_publication_objects (
 table_name text NOT NULL,
 rows bigint NOT NULL,
 parquet_bytes bigint NOT NULL,
 b2_key text NOT NULL,
 sha256 text NOT NULL CHECK(sha256 ~ '^[0-9a-f]{64}$'),
 published_at timestamptz NOT NULL,
 status text NOT NULL,
 object_kind text NOT NULL CHECK(object_kind IN ('parquet','csv','json','text')),
 recorded_at timestamptz NOT NULL DEFAULT now(),
 script text NOT NULL DEFAULT 'casebible/tools/inventory_refresh_20261006.py',
 PRIMARY KEY(b2_key,published_at)
);
COMMENT ON TABLE raw_duck.lake_publication_objects IS
 'Recurring verified lake publication artifacts; dated b2_key and published_at identify the manifest and pointer receipt. Generation/source coverage and row fingerprints are carried by the verified schema.json. October4 ledger retained independently. Codex 2026-10-06.';
