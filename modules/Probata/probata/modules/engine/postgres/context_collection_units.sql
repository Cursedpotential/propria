-- Add independently registered logical source-unit identity and immutable producer-pin revisions.
-- Inputs: explicit DBA migration execution. Outputs: metadata-only tables and owner-scoped policies.
-- Effects: additive context_review schema only; never modifies source, placement, evidence or producer rows.
BEGIN;
CREATE SCHEMA IF NOT EXISTS context_review;
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='context_collection_writer') THEN
  CREATE ROLE context_collection_writer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
 END IF;
END $$;

CREATE TABLE context_review.source_unit (
 unit_id uuid PRIMARY KEY,
 actor_subject_uid text NOT NULL CHECK(length(actor_subject_uid) BETWEEN 1 AND 512),
 matter_id uuid NOT NULL CHECK(matter_id='01a0f751-e07b-75cc-9ad5-63ad9449a8ba'),
 court_case_id uuid NOT NULL CHECK(court_case_id='01a0f751-e07b-76a1-a738-eb3e3aa3e68c'),
 source_version_id uuid NOT NULL UNIQUE REFERENCES context.source_version(id),
 source_workflow_id text NOT NULL CHECK(length(source_workflow_id) BETWEEN 1 AND 512),
 source_ref text NOT NULL CHECK(length(source_ref) BETWEEN 1 AND 2048),
 registration_receipt_id uuid NOT NULL REFERENCES context.activity_receipt(id),
 declared_format text NOT NULL CHECK(declared_format IN ('plain_text','markdown')),
 current_revision bigint NOT NULL CHECK(current_revision>=1),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE context_review.source_unit_revision (
 unit_id uuid NOT NULL REFERENCES context_review.source_unit,
 revision bigint NOT NULL CHECK(revision>0),
 expected_revision bigint NOT NULL CHECK(expected_revision=revision-1),
 request_key text NOT NULL CHECK(length(request_key) BETWEEN 1 AND 200),
 request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
 generation_ref text CHECK(generation_ref IS NULL OR length(generation_ref) BETWEEN 1 AND 4096),
 support_ref text CHECK(support_ref IS NULL OR length(support_ref) BETWEEN 1 AND 4096),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(unit_id,revision), UNIQUE(unit_id,request_key)
);
ALTER TABLE context_review.source_unit ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.source_unit FORCE ROW LEVEL SECURITY;
ALTER TABLE context_review.source_unit_revision ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.source_unit_revision FORCE ROW LEVEL SECURITY;
CREATE POLICY source_unit_owner ON context_review.source_unit
 USING(actor_subject_uid=current_setting('context_review.actor',true)
 AND matter_id::text=current_setting('context_review.matter',true)
 AND court_case_id::text=current_setting('context_review.court',true))
 WITH CHECK(actor_subject_uid=current_setting('context_review.actor',true)
 AND matter_id::text=current_setting('context_review.matter',true)
 AND court_case_id::text=current_setting('context_review.court',true));
CREATE POLICY source_unit_revision_owner ON context_review.source_unit_revision
 USING(EXISTS(SELECT 1 FROM context_review.source_unit u WHERE u.unit_id=source_unit_revision.unit_id))
 WITH CHECK(EXISTS(SELECT 1 FROM context_review.source_unit u WHERE u.unit_id=source_unit_revision.unit_id));
REVOKE ALL ON context_review.source_unit,context_review.source_unit_revision FROM PUBLIC;
GRANT USAGE ON SCHEMA context_review TO context_collection_writer;
GRANT USAGE ON SCHEMA context TO context_collection_writer;
GRANT SELECT,INSERT ON context_review.source_unit,context_review.source_unit_revision TO context_collection_writer;
GRANT UPDATE(current_revision) ON context_review.source_unit TO context_collection_writer;
GRANT SELECT ON context.source,context.source_version,context.source_metadata,context.activity_execution,context.activity_receipt TO context_collection_writer;
COMMENT ON TABLE context_review.source_unit IS 'New actor-owned logical document unit domain linked to an actual registration workflow, source version and receipt.';
COMMENT ON TABLE context_review.source_unit_revision IS 'Append-only exact producer pins; an empty generation/support is valid before optional processing completes.';
COMMIT;
