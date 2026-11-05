-- Superindex search on Postgres, step 3 of 3: indexes, grants, statistics and counts.
--
-- Byline: Claude Code · Opus 5.5 · 2026-11-05. Run after si_search_pgvector_load_20261105.py, as the
-- table owner, outside a transaction:
--   psql -v ON_ERROR_STOP=1 -d casebible -f si_search_pgvector_index_20261105.sql
-- maintenance_work_mem is raised for this session only (owner 2026-11-05 03:02 EST).

\set ON_ERROR_STOP on
\timing on
SET maintenance_work_mem = '3GB';
-- No parallel workers: a parallel HNSW build allocates its graph in dynamic shared memory, and
-- casebible-pg's /dev/shm is 64 MB ("could not resize shared memory segment ... No space left").
-- A single-process build uses maintenance_work_mem instead.
SET max_parallel_maintenance_workers = 0;

-- Full text, both configurations (owner 03:02): 'english' stems, 'simple' keeps names and rare
-- spellings as written. Search queries both and merges.
CREATE INDEX IF NOT EXISTS si_chunk_text_20261015_fts_english
    ON si.si_chunk_text_20261015 USING gin (to_tsvector('english', text));
CREATE INDEX IF NOT EXISTS si_chunk_text_20261015_fts_simple
    ON si.si_chunk_text_20261015 USING gin (to_tsvector('simple', text));
CREATE INDEX IF NOT EXISTS si_chunk_text_20261015_content_hash
    ON si.si_chunk_text_20261015 (content_hash);
CREATE INDEX IF NOT EXISTS si_chunk_text_20261015_path
    ON si.si_chunk_text_20261015 (relative_path text_pattern_ops);
-- Messages already have the 'english' index (comm_events_20260918_body_fts); add 'simple'.
CREATE INDEX CONCURRENTLY IF NOT EXISTS comm_events_20260918_body_fts_simple
    ON si.si_comm_events_20260918 USING gin (to_tsvector('simple', COALESCE(body, '')));

-- Vector ANN on the half-precision cast, cosine distance.
CREATE INDEX IF NOT EXISTS si_text_vector_nim_20261015_hnsw ON si.si_text_vector_nim_20261015
    USING hnsw ((embedding::halfvec(2048)) halfvec_cosine_ops) WITH (m = 16, ef_construction = 64);

ANALYZE si.si_chunk_text_20261015;
ANALYZE si.si_text_vector_nim_20261015;
ANALYZE si.si_image_vector_jina_v4_20261015;
ANALYZE si.si_comm_events_20260918;

-- The Superindex service reads through the read-only catalog login.
GRANT SELECT ON si.si_chunk_text_20261015, si.si_text_vector_nim_20261015,
    si.si_image_vector_jina_v4_20261015 TO metabase_ro;

SELECT 'chunk_text' AS t, count(*) FROM si.si_chunk_text_20261015
UNION ALL SELECT 'text_vector', count(*) FROM si.si_text_vector_nim_20261015
UNION ALL SELECT 'image_vector', count(*) FROM si.si_image_vector_jina_v4_20261015;
SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) FROM pg_class
WHERE relname IN ('si_chunk_text_20261015', 'si_text_vector_nim_20261015',
                  'si_image_vector_jina_v4_20261015', 'si_text_vector_nim_20261015_hnsw',
                  'si_chunk_text_20261015_fts_english', 'si_chunk_text_20261015_fts_simple',
                  'comm_events_20260918_body_fts_simple');
