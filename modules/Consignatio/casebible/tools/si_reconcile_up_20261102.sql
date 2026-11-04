-- UP: the single Superindex schema. Additive only; touches nothing outside schema si. Plan: docs/planning/si-reconciliation-20261102.md.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Rollback: si_reconcile_down_20261102.sql.
-- Row meanings:
--   si_location  one place anything lives
--   si_unit      one container or package
--   si_hash_link one MD5 known to be the same bytes as one SHA-1
--   si_copy      one file at one path and version in one location
--   si_content   one set of distinct bytes
--   si_date      one date claim
--   si_integrity one check on a copy
--   si_keep      one candidate in a same-source set
--   si_relevance one judgment on a copy or unit
--   si_derived   one body of processed work
BEGIN;
CREATE SCHEMA IF NOT EXISTS si;

CREATE TABLE IF NOT EXISTS si.si_location (
  id text PRIMARY KEY,
  kind text NOT NULL,
  name text NOT NULL,
  listed_at timestamptz,
  coverage text NOT NULL DEFAULT 'unknown' CHECK (coverage IN ('complete','partial','empty','unknown')),
  origin text NOT NULL,
  note text
);

CREATE TABLE IF NOT EXISTS si.si_unit (
  id text PRIMARY KEY,
  parent_id text,
  kind text NOT NULL,
  name text,
  location_id text REFERENCES si.si_location(id),
  root_path text,
  members bigint,
  members_linked bigint,
  total_bytes numeric,
  status text NOT NULL DEFAULT 'unknown' CHECK (status IN ('complete','partial','unknown')),
  origin text NOT NULL
);

CREATE TABLE IF NOT EXISTS si.si_hash_link (
  md5 text PRIMARY KEY,
  sha1 text NOT NULL,
  sources text[] NOT NULL
);
CREATE INDEX IF NOT EXISTS si_hash_link_sha1 ON si.si_hash_link (sha1);

CREATE TABLE IF NOT EXISTS si.si_copy (
  id text PRIMARY KEY,               -- md5 of location, path and version, so it survives a reload
  location_id text NOT NULL REFERENCES si.si_location(id),
  path text NOT NULL,
  version_id text,
  size bigint,
  sha1 text,
  md5 text,
  other_hash_kind text,
  other_hash text,
  content_id text,                   -- sha1:<sha1> where known or linked, otherwise md5:<md5>
  file_date timestamptz,
  file_date_quality text CHECK (file_date_quality IN ('plausible','implausible','none')),
  first_seen timestamptz,
  last_seen timestamptz,
  ext text,
  carved boolean NOT NULL DEFAULT false,
  device text,
  device_owner text CHECK (device_owner IN ('kk','ms')),
  platform text,
  app text,
  unit_id text REFERENCES si.si_unit(id),
  unit_basis text,                   -- exact_key, same_sha1
  linked_key text,
  origin text NOT NULL,
  origin_status text
);
CREATE INDEX IF NOT EXISTS si_copy_location_path ON si.si_copy (location_id, path);
CREATE INDEX IF NOT EXISTS si_copy_content ON si.si_copy (content_id) WHERE content_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_sha1 ON si.si_copy (sha1) WHERE sha1 IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_md5 ON si.si_copy (md5) WHERE md5 IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_unit ON si.si_copy (unit_id) WHERE unit_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS si_copy_name_size ON si.si_copy (lower(regexp_replace(path,'^.*[/\\]','')), size);

CREATE TABLE IF NOT EXISTS si.si_content (
  id text PRIMARY KEY,
  sha1 text,
  md5 text,
  size bigint,
  sizes_seen integer NOT NULL,
  copies bigint NOT NULL,
  locations bigint NOT NULL
);

CREATE TABLE IF NOT EXISTS si.si_date (
  copy_id text REFERENCES si.si_copy(id),
  unit_id text REFERENCES si.si_unit(id),
  date_type text NOT NULL,
  raw_value text,
  normalized timestamptz,
  source text NOT NULL,
  confidence numeric,
  accepted boolean,
  reason text,
  CHECK (num_nonnulls(copy_id, unit_id) = 1)
);

CREATE TABLE IF NOT EXISTS si.si_integrity (
  copy_id text REFERENCES si.si_copy(id),
  location_hint text,
  path text,
  status text NOT NULL CHECK (status IN ('verified_good','zero_byte','all_zero','corrupt','truncated','partial','unknown')),
  check_name text,
  checked_at timestamptz,
  origin_status text,
  detail text,
  origin text NOT NULL
);
CREATE INDEX IF NOT EXISTS si_integrity_copy ON si.si_integrity (copy_id) WHERE copy_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS si.si_keep (
  set_key text NOT NULL,             -- content or unit, plus device, platform and app
  copy_id text NOT NULL REFERENCES si.si_copy(id),
  won_date boolean NOT NULL DEFAULT false,
  won_metadata boolean NOT NULL DEFAULT false,
  date_value timestamptz,
  metadata_score numeric,
  status text NOT NULL CHECK (status IN ('chosen','candidate','unresolved')),
  reason text,
  decided_by text NOT NULL,
  decided_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS si.si_relevance (
  copy_id text REFERENCES si.si_copy(id),
  unit_id text REFERENCES si.si_unit(id),
  value text NOT NULL CHECK (value IN ('case','personal','junk','unclear')),
  decided_by text NOT NULL,
  reason text,
  decided_at timestamptz,
  origin text NOT NULL,
  CHECK (num_nonnulls(copy_id, unit_id) = 1)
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
