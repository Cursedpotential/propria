-- Trigram indexes for the Workbench "Names and paths" search (GET /api/intake/discovery/search).
--
-- Byline: Claude Code · Opus 5.5 · 2026-11-04. Owner, 2026-11-04: fix Superindex search.
--
-- The Workbench's substring search runs `name ILIKE '%q%' OR rel ILIKE '%q%'` over
-- si.si_intake_catalog_fs_20260917 (1.57 M rows) and si.si_intake_catalog_dirs_20260917 with a
-- 4 s statement timeout. With no index that can serve a leading-wildcard ILIKE it was a parallel
-- sequential scan: 8.1 s for "Kinzel", so the route answered 503 "Pre-ingest catalog query
-- unavailable or timed out". These are the same kind of index si.si_catalog_current already has
-- (si_catalog_current_trgm). Additive only: no rows or columns change.
--
-- Run with psql as the table owner, outside a transaction (CONCURRENTLY takes no write lock):
--   psql -d casebible -f si_intake_catalog_trgm_20261104.sql

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX CONCURRENTLY IF NOT EXISTS si_intake_catalog_fs_20260917_rel_trgm
    ON si.si_intake_catalog_fs_20260917 USING gin (rel gin_trgm_ops);
CREATE INDEX CONCURRENTLY IF NOT EXISTS si_intake_catalog_fs_20260917_name_trgm
    ON si.si_intake_catalog_fs_20260917 USING gin (name gin_trgm_ops);
CREATE INDEX CONCURRENTLY IF NOT EXISTS si_intake_catalog_dirs_20260917_rel_trgm
    ON si.si_intake_catalog_dirs_20260917 USING gin (rel gin_trgm_ops);
CREATE INDEX CONCURRENTLY IF NOT EXISTS si_intake_catalog_dirs_20260917_name_trgm
    ON si.si_intake_catalog_dirs_20260917 USING gin (name gin_trgm_ops);

ANALYZE si.si_intake_catalog_fs_20260917;
ANALYZE si.si_intake_catalog_dirs_20260917;
