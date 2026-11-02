-- si.si_alias: every known name, number, email, handle, pet name and phonetic spelling, one row per alias and person.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Owner, 2026-11-02: the Superindex is separate and sits before the platform, so
-- aliases live in the Case Bible catalog; SurrealDB holds a projection of them for the case side.
-- Load: \copy si.si_alias from a CSV with the columns below. Projection: si_alias in surreal-intake consignatio/intake.
BEGIN;
CREATE SCHEMA IF NOT EXISTS si;
CREATE TABLE IF NOT EXISTS si.si_alias (
  id text PRIMARY KEY,
  alias text NOT NULL,
  normalized text NOT NULL,
  kind text NOT NULL,
  person text NOT NULL,
  status text NOT NULL,
  sources text[] NOT NULL DEFAULT '{}',
  source_count integer NOT NULL DEFAULT 0,
  basis text,
  dmeta text,
  ambiguous boolean NOT NULL DEFAULT false,
  not_in_case boolean NOT NULL DEFAULT false,
  on_keepers_list boolean NOT NULL DEFAULT false,
  merged_into text,
  display_names text[] NOT NULL DEFAULT '{}',
  snap_lists text[] NOT NULL DEFAULT '{}',
  loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS si_alias_normalized ON si.si_alias (normalized);
CREATE INDEX IF NOT EXISTS si_alias_person ON si.si_alias (person);
CREATE INDEX IF NOT EXISTS si_alias_kind_status ON si.si_alias (kind, status);
CREATE INDEX IF NOT EXISTS si_alias_dmeta ON si.si_alias (dmeta);
COMMENT ON TABLE si.si_alias IS '[registry: current, as of 2026-11-02] Superindex alias table. Main copy; surreal-intake si_alias is a projection. Script: casebible/tools/si_alias_20261102.sql';
COMMIT;
