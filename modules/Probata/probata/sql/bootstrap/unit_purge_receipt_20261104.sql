-- Unit purge receipt: one row per POST /api/unit-catalog/commands/purge that removed a catalog unit.
-- Byline: Claude Code · Opus 5.5 · 2026-11-04 (owner rule: purge test data after live tests; PostgreSQL keeps
-- the process journal, SurrealDB keeps the data).
-- Inputs: explicit DBA execution as platform_dba / platform_migrator. NOT applied by any service at startup.
-- Outputs: intake.unit_purge_receipt, insert-only from the Platform API (platform_runtime).
-- Effects: additive table only. The purge itself deletes context_unit_catalog and context_unit_source_lookup rows
-- in SurrealDB intake/context; this row records who removed which unit at which revision, and why.
BEGIN;
CREATE SCHEMA IF NOT EXISTS intake;
CREATE TABLE IF NOT EXISTS intake.unit_purge_receipt (
 receipt_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 unit_id text NOT NULL CHECK(length(unit_id) BETWEEN 1 AND 512),
 matter_id text NOT NULL CHECK(length(matter_id) BETWEEN 1 AND 512),
 catalog_key text NOT NULL CHECK(length(catalog_key) = 64),
 revision bigint NOT NULL CHECK(revision >= 1),
 lookup_count integer NOT NULL CHECK(lookup_count >= 0),
 actor text NOT NULL CHECK(length(actor) BETWEEN 1 AND 512),
 reason text NOT NULL CHECK(length(reason) BETWEEN 1 AND 1000),
 purged_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS unit_purge_receipt_unit_idx ON intake.unit_purge_receipt(unit_id, purged_at DESC);
COMMENT ON TABLE intake.unit_purge_receipt IS
 'One receipt per purged platform-catalog unit (context_unit_catalog row plus its context_unit_source_lookup rows).';
GRANT USAGE ON SCHEMA intake TO platform_runtime;
GRANT SELECT, INSERT ON intake.unit_purge_receipt TO platform_runtime;
COMMIT;
