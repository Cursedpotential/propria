-- Step 1b: fold earlier agents' decisions into the si schema as opinions, and measure each copy against B2. Source tables are only read.
-- Earlier keep, junk and delete labels are not trusted (owner); they're recorded, never applied. Re-runnable.
-- Byline: Claude Code · Opus 5.5 · 2026-11-02. Plan: docs/planning/si-reconciliation-20261102.md.
\set ON_ERROR_STOP on
\timing on
SET statement_timeout = 0;
SET work_mem = '512MB';

-- si_opinion: one row per copy and earlier decision. si_b2_status: one row per copy outside B2.
CREATE TABLE IF NOT EXISTS si.si_opinion (
  copy_id text REFERENCES si.si_copy(id),
  location_hint text,
  path text,
  opinion text NOT NULL,
  detail text,
  times bigint NOT NULL DEFAULT 1,
  origin text NOT NULL
);
CREATE TABLE IF NOT EXISTS si.si_b2_status (
  copy_id text PRIMARY KEY REFERENCES si.si_copy(id),
  status text NOT NULL CHECK (status IN ('on_b2_by_hash','on_b2_by_name_size','on_b2_by_name_size_weak','damaged','not_on_b2','not_on_b2_no_hash','bookkeeping')),
  match_copy_id text
);
TRUNCATE si.si_opinion, si.si_b2_status;

\echo == earlier sort decisions, rolled up per copy
INSERT INTO si.si_opinion (copy_id, location_hint, path, opinion, detail, times, origin)
SELECT c.id, min(l.loc), s.path, s.decision, nullif(string_agg(DISTINCT nullif(s.junk_class,''), ','),''), count(*), 'raw_duck.sort_decisions:'||s.source_table
FROM raw_duck.sort_decisions s
CROSS JOIN LATERAL (SELECT CASE WHEN nullif(s.bucket,'') IS NOT NULL THEN 'r2:'||s.bucket ELSE 'b2:salem-data' END loc) l
LEFT JOIN si.si_copy c ON c.location_id = l.loc AND c.path = s.path
GROUP BY c.id, s.path, s.decision, s.source_table;

\echo == Codex's open work items
INSERT INTO si.si_opinion (location_hint, path, opinion, detail, origin)
SELECT 'codex', payload->>'item_id', payload->>'kind', concat_ws(' | ', payload->>'status', payload->>'priority', payload->>'reason', left(payload->>'next_step',200)), 'raw_duck.reconcile_work_items_20260920'
FROM raw_duck.reconcile_work_items_20260920;
CREATE INDEX IF NOT EXISTS si_opinion_copy ON si.si_opinion (copy_id) WHERE copy_id IS NOT NULL;
ANALYZE si.si_opinion;

\echo == every copy outside B2 against B2
CREATE TEMP TABLE b2_hash AS SELECT DISTINCT ON (content_id) content_id, id FROM si.si_copy WHERE location_id='b2:salem-data' AND content_id IS NOT NULL ORDER BY content_id, id;
CREATE UNIQUE INDEX ON b2_hash (content_id);
CREATE TEMP TABLE b2_name AS SELECT DISTINCT ON (nm, size) lower(regexp_replace(path,'^.*[/\\]','')) nm, size, id FROM si.si_copy WHERE location_id='b2:salem-data' AND size > 0 ORDER BY nm, size, id;
CREATE INDEX ON b2_name (nm, size);
ANALYZE b2_hash; ANALYZE b2_name;
CREATE TEMP TABLE bad AS SELECT DISTINCT copy_id FROM si.si_integrity WHERE copy_id IS NOT NULL AND status IN ('all_zero','zero_byte','corrupt');
ANALYZE bad;
INSERT INTO si.si_b2_status (copy_id, status, match_copy_id)
SELECT o.id,
  CASE WHEN o.location_id = 'r2:casebible-hash-ledger' THEN 'bookkeeping'
       WHEN b.copy_id IS NOT NULL THEN 'damaged'
       WHEN h.id IS NOT NULL THEN 'on_b2_by_hash'
       WHEN n.id IS NOT NULL AND o.size >= 1048576 THEN 'on_b2_by_name_size'
       WHEN n.id IS NOT NULL THEN 'on_b2_by_name_size_weak'
       WHEN o.content_id IS NULL THEN 'not_on_b2_no_hash'
       ELSE 'not_on_b2' END,
  coalesce(h.id, n.id)
FROM si.si_copy o
LEFT JOIN bad b ON b.copy_id = o.id
LEFT JOIN b2_hash h ON h.content_id = o.content_id
LEFT JOIN b2_name n ON n.nm = lower(regexp_replace(o.path,'^.*[/\\]','')) AND n.size = o.size
WHERE o.location_id <> 'b2:salem-data';
ANALYZE si.si_b2_status;

\echo == report
\pset format unaligned
\pset fieldsep ' | '
\pset footer off
SELECT 'opinions', count(*), count(copy_id) linked FROM si.si_opinion;
SELECT opinion, count(*), count(copy_id) linked FROM si.si_opinion GROUP BY 1 ORDER BY 2 DESC LIMIT 22;
\echo == status overall
SELECT s.status, count(*), count(DISTINCT c.content_id) contents, round(sum(c.size)/1e12,3) tb FROM si.si_b2_status s JOIN si.si_copy c ON c.id=s.copy_id GROUP BY 1 ORDER BY 4 DESC NULLS LAST;
\echo == status by location
SELECT c.location_id, s.status, count(*), round(sum(c.size)/1e12,3) tb FROM si.si_b2_status s JOIN si.si_copy c ON c.id=s.copy_id WHERE s.status IN ('not_on_b2','not_on_b2_no_hash','on_b2_by_name_size') GROUP BY 1,2 ORDER BY 4 DESC NULLS LAST LIMIT 22;
\echo == hashed and not on B2: distinct bytes by type
WITH g AS (SELECT DISTINCT ON (c.content_id) c.content_id, c.ext, c.size FROM si.si_b2_status s JOIN si.si_copy c ON c.id=s.copy_id WHERE s.status='not_on_b2' ORDER BY c.content_id)
SELECT ext, count(*), round(sum(size)/1e9,1) gb FROM g GROUP BY 1 ORDER BY 3 DESC NULLS LAST LIMIT 16;
\echo == hashed and not on B2: what earlier agents said
SELECT o.opinion, count(DISTINCT c.content_id), round(sum(c.size)/1e9,1) gb FROM si.si_b2_status s JOIN si.si_copy c ON c.id=s.copy_id JOIN si.si_opinion o ON o.copy_id=c.id WHERE s.status='not_on_b2' GROUP BY 1 ORDER BY 3 DESC NULLS LAST LIMIT 12;
\echo == hashed and not on B2: largest
SELECT round(c.size/1e9,2) gb, c.location_id, left(regexp_replace(c.path,'^.*[/\\]',''),60), left(c.path,70) FROM si.si_b2_status s JOIN si.si_copy c ON c.id=s.copy_id WHERE s.status='not_on_b2' ORDER BY c.size DESC NULLS LAST LIMIT 12;
SELECT pg_size_pretty(sum(pg_total_relation_size(c.oid))) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='si' AND c.relkind='r';
\echo FOLD_DONE
