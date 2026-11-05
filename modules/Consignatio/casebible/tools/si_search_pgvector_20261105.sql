-- Superindex search on Postgres, step 1 of 3: the tables (indexes come after the load).
--
-- Byline: Claude Code · Opus 5.5 · 2026-11-05. Owner decision 2026-11-05 00:57 EST: "Use full text
-- search, but move vector stores to PG vector." Owner 03:02 EST: load with pyarrow -> psycopg COPY
-- (not pg_duckdb); keep the exact vector(2048) with an HNSW index on the halfvec(2048) cast; full-text
-- indexes in both the 'english' and 'simple' configurations.
--
-- Additive only: three new tables in schema si. Nothing existing changes.
-- Steps:
--   1. this file (tables)
--   2. si_search_pgvector_export_20261105.py   (Superindex container: one Parquet per table)
--      si_search_pgvector_load_20261105.py     (pyarrow -> COPY into these tables)
--   3. si_search_pgvector_index_20261105.sql   (indexes, grants, analyze, counts)
-- Sources (Superindex volume on ovh-files, /var/lib/superindex/output/si_datasets/):
--   chunks/*.parquet              482,261 chunks of the 6,051 active documents (snapshot 2026-10-15)
--   vectors/text_nim/*.parquet    447,730 vectors, nvidia/nemotron-3-embed-1b, 2048-d, by content_hash
--   images/vectors/image_maxsim/  39 images, jina-embeddings-v4 multi-vector, 28,733 patches of 128-d
-- Messages need no load: si.si_comm_events_20260918 (540,901 messages, 8,417 calls, 2,559 AI-chat
-- events) already has an 'english' GIN index on body; step 3 adds the 'simple' one. No message
-- vectors were ever stored outside Weaviate, so messages are full-text only.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS si.si_chunk_text_20261015 (
    chunk_id       text PRIMARY KEY,
    document_id    text NOT NULL,
    version_id     text NOT NULL,
    artifact_id    text,
    content_hash   text,
    relative_path  text NOT NULL,
    vault_key      text,
    resolution     text,
    filename       text,
    document_type  text,
    document_date  text,
    title          text,
    short_summary  text,
    chunk_ordinal  integer,
    char_start     bigint,
    char_end       bigint,
    chunk_kind     text,
    text           text NOT NULL,
    indexed_at     timestamptz,
    snapshot       text NOT NULL
);
-- Source identity for Workbench citations (added 2026-11-05 after the first load; backfilled from
-- the same chunk Parquet by si_chunk_text_identity_20261105.py).
ALTER TABLE si.si_chunk_text_20261015 ADD COLUMN IF NOT EXISTS source_id text;
ALTER TABLE si.si_chunk_text_20261015 ADD COLUMN IF NOT EXISTS sha1 text;

-- The exact float32 vectors; the ANN index (step 3) is on a half-precision cast because pgvector
-- indexes vector only up to 2,000 dimensions (halfvec up to 4,000).
CREATE TABLE IF NOT EXISTS si.si_text_vector_nim_20261015 (
    content_hash  text PRIMARY KEY,
    model         text NOT NULL,
    dimensions    integer NOT NULL,
    embedding     vector(2048) NOT NULL,
    embedded_at   timestamptz
);

-- One row per image patch vector (multi-vector, scored with MaxSim). 39 images: no ANN index.
CREATE TABLE IF NOT EXISTS si.si_image_vector_jina_v4_20261015 (
    identity     text NOT NULL,
    patch        integer NOT NULL,
    model        text NOT NULL,
    embedding    vector(128) NOT NULL,
    embedded_at  timestamptz,
    PRIMARY KEY (identity, patch)
);
