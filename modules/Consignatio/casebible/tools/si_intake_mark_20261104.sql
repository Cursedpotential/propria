-- si.si_intake_mark: the Superindex's one intake job (plan D1, C4; owner approved 2026-11-04).
--
-- When Container Studio accepts a container, ContainerAcceptWorkflow's Activity
-- intake_accept_superindex_mark_activity (modules/Consignatio/Intake/backend/.../container_accept.py)
-- records which B2 copies became which container and package, and their planned Case Vault destination.
-- After that si's intake job is done; everything else about the container lives in SurrealDB intake/context.
-- Leftover duplicate copies get no row. A copy is keyed by (bucket, key, version_id), so a re-accept updates
-- the same row and the copy's other versions stay unmarked.
--
-- Writer: si_intake_writer (INSERT/UPDATE/SELECT on this table only). Readers: metabase_ro, cb_agent.
-- Apply as postgres on casebible-pg (database casebible). The password for si_intake_writer is set by the
-- operator and stored at /data/probata/secrets/casebible/si-intake-writer on ovh-files; it never sits in Git.

CREATE TABLE IF NOT EXISTS si.si_intake_mark (
  bucket        text        NOT NULL,
  key           text        NOT NULL,
  version_id    text        NOT NULL,
  container_id  text        NOT NULL,
  unit_ids      jsonb       NOT NULL DEFAULT '[]'::jsonb,
  destination   text        NOT NULL,
  outbox_id     text        NOT NULL,
  matter_id     text        NOT NULL,
  marked_at     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (bucket, key, version_id)
);
CREATE INDEX IF NOT EXISTS si_intake_mark_container ON si.si_intake_mark (container_id);
COMMENT ON TABLE si.si_intake_mark IS
  'Copies accepted into the platform: (bucket,key,version) -> container, package unit IDs, planned Case Vault '
  'destination. Written once per Accept by ContainerAcceptWorkflow (plan C4). Owner decision 2026-11-04.';

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'si_intake_writer') THEN
    CREATE ROLE si_intake_writer LOGIN;
  END IF;
END $$;
GRANT CONNECT ON DATABASE casebible TO si_intake_writer;
GRANT USAGE ON SCHEMA si TO si_intake_writer;
GRANT SELECT, INSERT, UPDATE ON si.si_intake_mark TO si_intake_writer;
GRANT SELECT ON si.si_intake_mark TO metabase_ro;
GRANT ALL ON si.si_intake_mark TO cb_agent;
