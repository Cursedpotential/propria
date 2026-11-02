-- UP: the single Superindex schema. Additive only; touches nothing outside schema si. Plan: docs/planning/si-reconciliation-20261102.md.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Rollback: si_reconcile_down_20261102.sql.
BEGIN;
CREATE SCHEMA IF NOT EXISTS si;

CREATE TABLE IF NOT EXISTS si.si_location (
  id text PRIMARY KEY,               -- b2:salem-data, r2:casebible-raw, local:D-Backup, drive:D:, server:/data/...
  kind text NOT NULL,                -- bucket, local_disk, cloud_drive, server_folder, database, file
  name text NOT NULL,
  listed_at timestamptz,
  coverage text NOT NULL DEFAULT 'unknown',  -- complete, partial, unknown
  origin text NOT NULL,
  note text
);

CREATE TABLE IF NOT EXISTS si.si_unit (
  id text PRIMARY KEY,
  parent_id text,
  kind text NOT NULL,                -- container, package, atomic_unit
  name text,
  location_id text REFERENCES si.si_location(id),
  root_path text,
  members bigint,
  total_bytes numeric,
  status text NOT NULL DEFAULT 'unknown',    -- complete, partial, unknown
  origin text NOT NULL
);

CREATE TABLE IF NOT EXISTS si.si_copy (
  id bigserial PRIMARY KEY,
  location_id text NOT NULL REFERENCES si.si_location(id),
  path text NOT NULL,
  size bigint,
  sha1 text,
  md5 text,
  other_hash_kind text,
  other_hash text,
  version_id text,
  file_date timestamptz,
  file_date_quality text,            -- plausible, implausible, none
  first_seen timestamptz,
  last_seen timestamptz,
  ext text,
  carved boolean NOT NULL DEFAULT false,
  device text,
  device_owner text,                 -- kk, ms
  platform text,
  app text,
  unit_id text REFERENCES si.si_unit(id),
  linked_key text,                   -- B2 key an earlier agent linked this copy to
  origin text NOT NULL,              -- source table
  origin_status text                 -- that table's own disposition or status
);

CREATE TABLE IF NOT EXISTS si.si_content (
  sha1 text,
  md5 text,
  size bigint,
  copies bigint NOT NULL,
  locations bigint NOT NULL
);

CREATE TABLE IF NOT EXISTS si.si_date (
  copy_id bigint REFERENCES si.si_copy(id),
  unit_id text REFERENCES si.si_unit(id),
  date_type text NOT NULL,
  raw_value text,
  normalized timestamptz,
  source text NOT NULL,
  confidence numeric,
  accepted boolean,
  reason text
);

CREATE TABLE IF NOT EXISTS si.si_integrity (
  copy_id bigint REFERENCES si.si_copy(id),
  location_hint text,
  path text,
  status text NOT NULL,
  check_name text,
  checked_at timestamptz,
  detail text,
  origin text NOT NULL
);

CREATE TABLE IF NOT EXISTS si.si_keep (
  set_id text NOT NULL,
  copy_id bigint NOT NULL REFERENCES si.si_copy(id),
  won_date boolean NOT NULL DEFAULT false,
  won_metadata boolean NOT NULL DEFAULT false,
  status text NOT NULL,              -- chosen, unresolved
  reason text,
  decided_by text NOT NULL,
  decided_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS si.si_relevance (
  copy_id bigint REFERENCES si.si_copy(id),
  unit_id text REFERENCES si.si_unit(id),
  value text NOT NULL,               -- case, personal, junk, unclear
  decided_by text NOT NULL,
  reason text,
  decided_at timestamptz,
  origin text NOT NULL
);

CREATE TABLE IF NOT EXISTS si.si_derived (
  id text PRIMARY KEY,
  what text NOT NULL,
  location text NOT NULL,
  rows_count bigint,
  made_at date,
  made_by text,
  covers text,
  note text
);

COMMENT ON SCHEMA si IS '[registry: current, as of 2026-11-02] The Superindex: one reconciled schema of where everything is, its dates, integrity, and the copies to keep. Plan: docs/planning/si-reconciliation-20261102.md';
COMMIT;
