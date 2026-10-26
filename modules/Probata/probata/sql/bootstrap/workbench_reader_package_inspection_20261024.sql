-- Add only the reader privileges needed by native package inspection.
-- Apply separately as the existing authorized DBA; no role creation/password/reset.
-- Inputs: existing schema and workbench_reader. Output: bounded SELECT grants.
-- Side effects: additive reader privileges only; retained source bytes stay inaccessible.
BEGIN;
GRANT SELECT ON context.source_metadata, context.source_metadata_correction,
  context.source_version_object, working.candidate_fact TO workbench_reader;
GRANT SELECT (id, storage_class, object_uri, content_sha256, byte_length, immutable_at, created_at)
  ON context.retained_object TO workbench_reader;
COMMIT;
