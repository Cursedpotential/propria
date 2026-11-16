-- Container Studio workspace store: names unique ignoring case (name_key + unique indexes).
-- _Byline: Claude Code · Opus 5.5 · 2026-11-16 (task surrealfix; Surreal advisor review 2026-11-16, Matt 16:45
-- "get everything reviewed")_
--
-- Target: surreal-analysis (SurrealDB 4.0.1), namespace container_studio, database workspace.
-- NOT RUN BY THIS COMMIT. The parent applies it at deploy, Matt's go-ahead first (2026-11-16 11:22: nothing moves).
--
-- Step 1 (DDL) is also what SurrealWorkspace.connect() runs on every connect from STORE_SCHEMA_VERSION 1.1.0
-- (workspace.NAME_KEY_DDL), so the first connect of the new build defines it if this step was not run by hand.
-- Step 2 (backfill) is a write: a VALUE field is computed when a row is written, so rows written before step 1 hold
-- no name_key until they are touched. The no-op UPDATE recomputes it on the working containers and adopted packages
-- only (1 container and 1 package on 2026-11-16; no case collisions, checked read-only by the Surreal advisor).
--
-- Rehearse first: run steps 0-2 inside BEGIN TRANSACTION ... CANCEL TRANSACTION and read the results, then run them
-- for real. Expected on 2026-11-16: step 0 returns every n = 1; step 3 returns ['chatgpt'] and the package's key.

-- Step 0 (read-only): no two working containers, and no two adopted packages, share a name ignoring case.
SELECT string::lowercase(label) AS k, count() AS n FROM cs_container WHERE record_kind = 'working' GROUP BY k;
SELECT string::lowercase(group_key) AS k, count() AS n FROM cs_package
    WHERE (owner_container_id ?? '') != '' GROUP BY k;

-- Step 1 (DDL).
DEFINE FIELD OVERWRITE name_key ON cs_container
    VALUE IF record_kind = 'working' AND label { label.lowercase() } ELSE { NONE };
DEFINE INDEX IF NOT EXISTS cs_container_name_key ON cs_container FIELDS name_key UNIQUE;
DEFINE FIELD OVERWRITE name_key ON cs_package
    VALUE IF (owner_container_id ?? '') != '' AND group_key { group_key.lowercase() } ELSE { NONE };
DEFINE INDEX IF NOT EXISTS cs_package_name_key ON cs_package FIELDS name_key UNIQUE;

-- Step 2 (backfill, a write): recompute name_key on the rows that carry one.
UPDATE cs_container WHERE record_kind = 'working' RETURN NONE;
UPDATE cs_package WHERE (owner_container_id ?? '') != '' RETURN NONE;
UPSERT cs_meta:schema MERGE { store_schema_version: '1.1.0' } RETURN NONE;

-- Step 3 (read-only readback).
SELECT VALUE name_key FROM cs_container WHERE record_kind = 'working';
SELECT VALUE name_key FROM cs_package WHERE (owner_container_id ?? '') != '';
