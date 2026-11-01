-- Package processing receipt: one row per PackageProcessWorkflow run, written by its final Activity.
-- Byline: Claude Code · Opus 5.5 · 2026-10-31 (owner order: PostgreSQL holds the records about the work).
-- Inputs: explicit DBA execution as platform_dba / platform_migrator. NOT applied by any service at startup and
-- NOT applied to any live database by the change that adds this file.
-- Outputs: intake.package_process_receipt, upserted by workflow_id so an Activity retry is idempotent.
-- Effects: additive schema and table only. SurrealDB keeps the data; this table keeps the verification results.
BEGIN;
CREATE SCHEMA IF NOT EXISTS intake;
CREATE TABLE IF NOT EXISTS intake.package_process_receipt (
 workflow_id text PRIMARY KEY CHECK(length(workflow_id) BETWEEN 1 AND 512),
 run_id text NOT NULL CHECK(length(run_id) BETWEEN 1 AND 128),
 package_id text NOT NULL CHECK(length(package_id) BETWEEN 1 AND 512),
 state text NOT NULL CHECK(state IN ('running','completed','completed_with_issues','failed')),
 member_count integer NOT NULL CHECK(member_count>=0),
 verified_count integer NOT NULL CHECK(verified_count>=0),
 failed_count integer NOT NULL CHECK(failed_count>=0),
 record_count bigint NOT NULL CHECK(record_count>=0),
 error text,
 members jsonb NOT NULL CHECK(jsonb_typeof(members)='array'),
 recorded_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS package_process_receipt_package_idx ON intake.package_process_receipt(package_id, recorded_at DESC);
COMMENT ON TABLE intake.package_process_receipt IS
 'One receipt per PackageProcessWorkflow run. members: [{path,b2_version,occurrence_id,version_id,generation_id,route,record_count,native_count,verify_result,verify_message,error}].';
GRANT USAGE ON SCHEMA intake TO platform_runtime;
GRANT SELECT, INSERT, UPDATE ON intake.package_process_receipt TO platform_runtime;
COMMIT;
