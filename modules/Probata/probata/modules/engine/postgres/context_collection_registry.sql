-- Add optional context-review metadata without modifying source/placement/evidence schemas.
-- Inputs: explicit DBA migration execution. Outputs: append-only membership/result metadata.
-- Effects: additive schema, tables, policies and NOLOGIN role; never applied at application startup.
BEGIN;
CREATE SCHEMA IF NOT EXISTS context_review;
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='context_collection_writer') THEN
  CREATE ROLE context_collection_writer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
 END IF;
END $$;
CREATE TABLE context_review.collection (
 collection_id uuid PRIMARY KEY,
 actor_subject_uid text NOT NULL CHECK(length(actor_subject_uid) BETWEEN 1 AND 512),
 matter_id uuid NOT NULL CHECK(matter_id='01a0f751-e07b-75cc-9ad5-63ad9449a8ba'),
 court_case_id uuid NOT NULL CHECK(court_case_id='01a0f751-e07b-76a1-a738-eb3e3aa3e68c'),
 current_revision bigint NOT NULL DEFAULT 0 CHECK(current_revision>=0)
);
CREATE TABLE context_review.collection_revision (
 collection_id uuid NOT NULL REFERENCES context_review.collection,
 revision bigint NOT NULL CHECK(revision>0),
 expected_revision bigint NOT NULL CHECK(expected_revision=revision-1),
 request_key text NOT NULL CHECK(length(request_key) BETWEEN 1 AND 200),
 request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[0-9a-f]{64}$'),
 title text NOT NULL CHECK(length(title) BETWEEN 1 AND 300),
 members jsonb NOT NULL CHECK(jsonb_typeof(members)='array' AND jsonb_array_length(members)<=200 AND octet_length(members::text)<=1600000),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(collection_id,revision), UNIQUE(collection_id,request_key)
);
CREATE TABLE context_review.collection_result (
 collection_id uuid NOT NULL,
 revision bigint NOT NULL,
 result_ref text NOT NULL CHECK(length(result_ref) BETWEEN 1 AND 2048),
 result_version text NOT NULL CHECK(length(result_version) BETWEEN 1 AND 2048),
 result_key text NOT NULL CHECK(result_key ~ '^[0-9a-f]{64}$'),
 binding jsonb NOT NULL CHECK(jsonb_typeof(binding)='object' AND octet_length(binding::text)<=1700000),
 PRIMARY KEY(collection_id,revision,result_key),
 FOREIGN KEY(collection_id,revision) REFERENCES context_review.collection_revision(collection_id,revision)
);
ALTER TABLE context_review.collection ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.collection FORCE ROW LEVEL SECURITY;
ALTER TABLE context_review.collection_revision ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.collection_revision FORCE ROW LEVEL SECURITY;
ALTER TABLE context_review.collection_result ENABLE ROW LEVEL SECURITY;
ALTER TABLE context_review.collection_result FORCE ROW LEVEL SECURITY;
CREATE POLICY collection_owner ON context_review.collection
 USING(actor_subject_uid=current_setting('context_review.actor',true)
 AND matter_id::text=current_setting('context_review.matter',true)
 AND court_case_id::text=current_setting('context_review.court',true));
CREATE POLICY collection_revision_owner ON context_review.collection_revision
 USING(EXISTS(SELECT 1 FROM context_review.collection c WHERE c.collection_id=collection_revision.collection_id));
CREATE POLICY collection_result_owner ON context_review.collection_result
 USING(EXISTS(SELECT 1 FROM context_review.collection c WHERE c.collection_id=collection_result.collection_id));
REVOKE ALL ON SCHEMA context_review FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA context_review FROM PUBLIC;
GRANT USAGE ON SCHEMA context_review TO context_collection_writer;
GRANT SELECT,INSERT ON context_review.collection,context_review.collection_revision,context_review.collection_result TO context_collection_writer;
GRANT UPDATE(current_revision) ON context_review.collection TO context_collection_writer;
COMMENT ON TABLE context_review.collection IS 'Actor-owned logical collection identity; optional review metadata, never context admission.';
COMMENT ON TABLE context_review.collection_revision IS 'Append-only exact membership; expected-revision CAS preserves prior source/version references.';
COMMENT ON TABLE context_review.collection_result IS 'Immutable external result receipts bound to a collection revision; no result or source bodies.';
COMMIT;
