-- Package review decision: one row per decision Matt sends at a package-run pause (E1 §2c: P1 metadata, P2 chunks,
-- P3 held candidates), stored by the Platform API BEFORE it is sent to the run as a Temporal Update.
-- Byline: Claude Code · Opus 5.5 · 2026-11-16 (E1 task S2, the review decision API; owner order: PostgreSQL holds
-- the records about the work, 2026-10-30).
-- Inputs: explicit DBA execution as platform_dba / platform_migrator. NOT applied by any service at startup and
-- NOT applied to any live database by the change that adds this file.
-- Outputs: intake.package_review_decision. The Platform API (platform_runtime) inserts a row, then updates its
-- delivery fields after each send attempt; the workflow reads it back through GET /v1/reviews/decisions/{id}.
-- Effects: additive table only. decision_id is sha256 of [review-decision/v1, workflow_id, pause, request_key], so
-- a resend lands on the same row; it is also the Temporal Update ID.
-- Test decisions (is_test = true, the dedicated Keycloak test client on a throwaway parity run) are purged by a
-- DBA after the exit test:  DELETE FROM intake.package_review_decision WHERE is_test AND workflow_id = '<parity run>';
BEGIN;
CREATE SCHEMA IF NOT EXISTS intake;
CREATE TABLE IF NOT EXISTS intake.package_review_decision (
 decision_id text PRIMARY KEY CHECK (decision_id ~ '^dec_[0-9a-f]{32}$'),
 workflow_id text NOT NULL CHECK (length(workflow_id) BETWEEN 17 AND 512 AND workflow_id LIKE 'package-process-%'),
 pause text NOT NULL CHECK (pause IN ('metadata','chunks','candidates')),
 update_name text NOT NULL CHECK (update_name IN ('metadata_decision','chunk_decision','candidate_decision')),
 target_key text NOT NULL CHECK (length(target_key) BETWEEN 1 AND 1024),
 revision bigint NOT NULL CHECK (revision >= 0),
 request_key text NOT NULL CHECK (length(request_key) BETWEEN 1 AND 256),
 payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
 payload_sha256 text NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
 decided_by text NOT NULL CHECK (length(decided_by) BETWEEN 1 AND 512),
 decided_principal text NOT NULL CHECK (length(decided_principal) BETWEEN 1 AND 512),
 is_test boolean NOT NULL DEFAULT false,
 delivery_state text NOT NULL DEFAULT 'stored'
  CHECK (delivery_state IN ('stored','applied','rejected','send_failed')),
 attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
 run_id text CHECK (run_id IS NULL OR length(run_id) BETWEEN 1 AND 128),
 outcome jsonb,
 last_error text CHECK (last_error IS NULL OR length(last_error) <= 4000),
 decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 last_attempt_at timestamptz,
 applied_at timestamptz,
 CONSTRAINT package_review_decision_update_matches_pause CHECK (
  (pause = 'metadata' AND update_name = 'metadata_decision')
  OR (pause = 'chunks' AND update_name = 'chunk_decision')
  OR (pause = 'candidates' AND update_name = 'candidate_decision')),
 CONSTRAINT package_review_decision_request_key_unique UNIQUE (workflow_id, pause, request_key)
);
CREATE INDEX IF NOT EXISTS package_review_decision_run_idx
 ON intake.package_review_decision (workflow_id, decided_at DESC);
CREATE INDEX IF NOT EXISTS package_review_decision_unsent_idx
 ON intake.package_review_decision (delivery_state, decided_at) WHERE delivery_state IN ('stored','send_failed');
CREATE INDEX IF NOT EXISTS package_review_decision_test_idx
 ON intake.package_review_decision (workflow_id) WHERE is_test;
COMMENT ON TABLE intake.package_review_decision IS
 'One review decision per (package run, pause, request_key), stored before its Temporal Update is sent. payload = '
 'the decision body without request_key; the Update argument adds decision_id, decided_by, decided_at, test_mode.';
GRANT USAGE ON SCHEMA intake TO platform_runtime;
GRANT SELECT, INSERT, UPDATE ON intake.package_review_decision TO platform_runtime;
COMMIT;
