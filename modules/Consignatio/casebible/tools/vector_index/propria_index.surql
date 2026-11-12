-- Schema of SurrealDB `propria.index` on surreal-case (ovh-files, 3.3.4): the platform's vector index.
-- Byline: Claude Code · Opus 5.5 · 2026-11-12
--
-- `chunk` (B4, 2026-11-09) holds one record per content_hash: the 2048-d vector, its model and the file locators
-- as they were recorded at embed time. Its records are never rewritten for a rename.
-- `chunk_file` (2026-11-12) maps each locator to the catalog `casevault.index.files` (Unity, Delta on B2) by
-- rename-stable keys: `catalog_original_location` (carried across renames by unity_files_refresh_b2.py) and `sha1`.
-- The catalog's `file_id` is sha256 of the CURRENT location, so it changes on every move; it is kept here only
-- as "file_id as of catalog_version". Readers resolve the current path from the catalog at query time.
--
-- Every statement is idempotent (IF NOT EXISTS / OVERWRITE). The chunk_hnsw build is heavy (B4 receipt:
-- ~14 min scan plus ~2 h merge); never re-run it by hand. Never read `chunk` with an open-ended record range
-- (`chunk:x..`): on 3.3.4 it materialises the whole range and OOM-killed surreal-case twice on 2026-11-12.

DEFINE TABLE IF NOT EXISTS chunk TYPE ANY SCHEMALESS
    COMMENT 'B4 2026-11-09: search vectors + file locators, one record per content_hash; no text' PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS model ON chunk TYPE string;
DEFINE FIELD IF NOT EXISTS embedding ON chunk TYPE array<float, 2048>;
DEFINE FIELD IF NOT EXISTS locators ON chunk TYPE array<object>;
DEFINE INDEX IF NOT EXISTS chunk_hnsw ON chunk FIELDS embedding
    HNSW DIMENSION 2048 DIST COSINE TYPE F32 EFC 200 M 16 M0 32 CONCURRENTLY;
-- Count index (2026-11-12): SELECT count() FROM chunk GROUP ALL went from 346.5 s to 1-3 ms.
DEFINE INDEX IF NOT EXISTS chunk_count ON chunk COUNT CONCURRENTLY
    COMMENT 'count index: SELECT count() FROM chunk GROUP ALL reads stored deltas (2026-11-12 vector-index-reshape)';

DEFINE TABLE IF NOT EXISTS chunk_file TYPE NORMAL SCHEMAFULL
    COMMENT 'one row per chunk locator (id = locator chunk_id): rename-stable catalog keys for the file behind a vector'
    PERMISSIONS NONE;
DEFINE FIELD IF NOT EXISTS chunk ON chunk_file TYPE record<chunk>;
DEFINE FIELD IF NOT EXISTS locator_path ON chunk_file TYPE string COMMENT 'B2 key as recorded at embed time';
DEFINE FIELD IF NOT EXISTS sha1 ON chunk_file TYPE option<string> COMMENT 'file content sha1 from the locator';
DEFINE FIELD IF NOT EXISTS catalog_original_location ON chunk_file TYPE option<string>
    COMMENT 'join key into casevault.index.files.original_location (rename-stable)';
DEFINE FIELD IF NOT EXISTS file_id ON chunk_file TYPE option<string> COMMENT 'catalog file_id as of catalog_version only';
DEFINE FIELD IF NOT EXISTS catalog_version ON chunk_file TYPE int COMMENT 'Delta version of casevault.index.files used';
DEFINE FIELD IF NOT EXISTS match ON chunk_file TYPE string
    ASSERT $value IN ['path_original', 'path_current', 'sha1', 'none'];
DEFINE FIELD IF NOT EXISTS candidates ON chunk_file TYPE int COMMENT 'catalog rows that matched (sha1 can hit several copies)';
DEFINE FIELD IF NOT EXISTS mapped_at ON chunk_file TYPE datetime;
DEFINE INDEX IF NOT EXISTS chunk_file_chunk ON chunk_file FIELDS chunk;
DEFINE INDEX IF NOT EXISTS chunk_file_count ON chunk_file COUNT;

-- Nearest stored vectors. Additive change 2026-11-12: `id` and `files` (from chunk_file) were added; `locators`,
-- `model` and `distance` are unchanged so older readers keep working. The chunk_file lookup runs per hit with a
-- bound value: a `$parent.id` subquery inside the KNN SELECT is planned as a full TableScan of chunk_file on 3.3.4
-- (24.8 s), while `chunk = $h.id` uses chunk_file_chunk (whole call about 16 ms warm).
DEFINE FUNCTION OVERWRITE fn::vector_search($embedding: array<float>, $limit: int) {
    LET $hits = (
        SELECT id, locators, model, vector::distance::knn() AS distance
        FROM chunk WHERE embedding <|100,100|> $embedding ORDER BY distance LIMIT $limit
    );
    RETURN $hits.map(|$h| {
        id: meta::id($h.id), locators: $h.locators, model: $h.model, distance: $h.distance,
        files: (SELECT locator_path, sha1, catalog_original_location, file_id, catalog_version, match, candidates
                FROM chunk_file WHERE chunk = $h.id)
    });
} COMMENT 'Find-2: nearest stored vectors; returns file locators, catalog join keys (files) and cosine distance, no text.'
  PERMISSIONS FULL;
