-- Add independent native review identity/revisions/contributors without changing document or fixed v1 catalog tables.
-- Inputs: explicit DBA migration after existing collection role and source/catalog prerequisites. Outputs: metadata-only tables.
-- Effects: additive unapplied DDL, RLS and narrow privileges; never invoked by enrollment/startup.
BEGIN;
CREATE TABLE context_review.native_unit (
 unit_id uuid PRIMARY KEY, actor_subject_uid text NOT NULL,
 matter_id uuid NOT NULL CHECK(matter_id='01a0f751-e07b-75cc-9ad5-63ad9449a8ba'),
 court_case_id uuid NOT NULL CHECK(court_case_id='01a0f751-e07b-76a1-a738-eb3e3aa3e68c'),
 identity_key text NOT NULL CHECK(identity_key ~ '^[0-9a-f]{64}$'),
 master_id text NOT NULL CHECK(length(master_id) BETWEEN 1 AND 300),
 native_unit_id text NOT NULL CHECK(length(native_unit_id) BETWEEN 1 AND 300),
 current_revision bigint NOT NULL CHECK(current_revision>=0), UNIQUE(actor_subject_uid,matter_id,court_case_id,identity_key)
);
CREATE TABLE context_review.native_unit_revision (
 unit_id uuid NOT NULL REFERENCES context_review.native_unit,
 revision bigint NOT NULL CHECK(revision>0), expected_revision bigint NOT NULL CHECK(expected_revision=revision-1),
 request_key text NOT NULL CHECK(length(request_key) BETWEEN 1 AND 200), request_sha256 text NOT NULL,
 observation jsonb NOT NULL CHECK(jsonb_typeof(observation)='object' AND octet_length(observation::text)<=300000),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(unit_id,revision),UNIQUE(unit_id,request_key)
);
CREATE TABLE context_review.native_contributor (
 unit_id uuid NOT NULL,revision bigint NOT NULL,ordinal integer NOT NULL,
 source_version_id uuid NOT NULL REFERENCES context.source_version(id),
 registration_receipt_id uuid NOT NULL REFERENCES context.activity_receipt(id),
 source_label text NOT NULL,native_locator text NOT NULL,component_sha256 text NOT NULL,
 FOREIGN KEY(unit_id,revision) REFERENCES context_review.native_unit_revision(unit_id,revision),PRIMARY KEY(unit_id,revision,ordinal)
);
ALTER TABLE context_review.native_unit ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.native_unit FORCE ROW LEVEL SECURITY;
ALTER TABLE context_review.native_unit_revision ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.native_unit_revision FORCE ROW LEVEL SECURITY;
ALTER TABLE context_review.native_contributor ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.native_contributor FORCE ROW LEVEL SECURITY;
CREATE POLICY native_unit_owner ON context_review.native_unit USING(actor_subject_uid=current_setting('context_review.actor',true) AND matter_id::text=current_setting('context_review.matter',true) AND court_case_id::text=current_setting('context_review.court',true));
CREATE POLICY native_revision_owner ON context_review.native_unit_revision USING(EXISTS(SELECT 1 FROM context_review.native_unit u WHERE u.unit_id=native_unit_revision.unit_id));
CREATE POLICY native_contributor_owner ON context_review.native_contributor USING(EXISTS(SELECT 1 FROM context_review.native_unit u WHERE u.unit_id=native_contributor.unit_id));
REVOKE ALL ON context_review.native_unit,context_review.native_unit_revision,context_review.native_contributor FROM PUBLIC;
GRANT SELECT,INSERT ON context_review.native_unit,context_review.native_unit_revision,context_review.native_contributor TO context_collection_writer;
GRANT UPDATE(current_revision) ON context_review.native_unit TO context_collection_writer;
GRANT USAGE ON SCHEMA context TO context_collection_writer;
GRANT SELECT ON context.source,context.source_version,context.source_metadata,context.activity_execution,context.activity_receipt TO context_collection_writer;
GRANT USAGE ON SCHEMA source_occurrence_api TO context_collection_writer;
GRANT EXECUTE ON FUNCTION source_occurrence_api.read_ai_context_package(text,text) TO context_collection_writer;
COMMENT ON TABLE context_review.native_contributor IS 'Native review associations: many units per registered export and multiple original contributors per unit; no AI content or evidence admission.';
COMMIT;
