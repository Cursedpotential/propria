"""SurrealQL schema for the chat corpus. The vector dimension comes from config, never from this file.

Tables: source (one file, by hash) -> session (one conversation) -[has_chunk]-> chunk (one turn or part of a turn:
text + vector + metadata) -[mentions]-> entity (people, tools, projects, topics). `chunk` keeps the shape
langchain-surrealdb's SurrealDBVectorStore expects (text, metadata, vector) so the library writes and searches it.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

SCHEMA = """
DEFINE ANALYZER IF NOT EXISTS chat_text TOKENIZERS class FILTERS lowercase, ascii, snowball(english);

DEFINE TABLE IF NOT EXISTS source SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS path ON source TYPE string;
DEFINE FIELD IF NOT EXISTS platform ON source TYPE string;
DEFINE FIELD IF NOT EXISTS sha256 ON source TYPE string;
DEFINE FIELD IF NOT EXISTS md5 ON source TYPE string;
DEFINE FIELD IF NOT EXISTS sha1 ON source TYPE string;
DEFINE FIELD IF NOT EXISTS size ON source TYPE int;
DEFINE FIELD IF NOT EXISTS si_copy_id ON source TYPE option<string>;
DEFINE FIELD IF NOT EXISTS si_content_id ON source TYPE option<string>;
DEFINE FIELD IF NOT EXISTS run_tag ON source TYPE string;
DEFINE FIELD IF NOT EXISTS ingested_at ON source TYPE datetime DEFAULT time::now();

DEFINE TABLE IF NOT EXISTS session SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS session_id ON session TYPE string;
DEFINE FIELD IF NOT EXISTS platform ON session TYPE string;
DEFINE FIELD IF NOT EXISTS title ON session TYPE option<string>;
DEFINE FIELD IF NOT EXISTS cwd ON session TYPE option<string>;
DEFINE FIELD IF NOT EXISTS source ON session TYPE record<source>;
DEFINE FIELD IF NOT EXISTS started_at ON session TYPE option<string>;
DEFINE FIELD IF NOT EXISTS ended_at ON session TYPE option<string>;
DEFINE FIELD IF NOT EXISTS turns ON session TYPE int;
DEFINE FIELD IF NOT EXISTS run_tag ON session TYPE string;

DEFINE TABLE IF NOT EXISTS chunk SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS text ON chunk TYPE string;
DEFINE FIELD IF NOT EXISTS metadata ON chunk TYPE object FLEXIBLE;
DEFINE FIELD IF NOT EXISTS vector ON chunk TYPE array<float>;
DEFINE INDEX IF NOT EXISTS chunk_vector_idx ON chunk FIELDS vector HNSW DIMENSION {dim} DIST COSINE TYPE F32 CONCURRENTLY;
DEFINE INDEX IF NOT EXISTS chunk_text_bm25 ON chunk FIELDS text FULLTEXT ANALYZER chat_text BM25;
DEFINE INDEX IF NOT EXISTS chunk_session_seq ON chunk FIELDS metadata.session_id, metadata.seq;
DEFINE INDEX IF NOT EXISTS chunk_run_tag ON chunk FIELDS metadata.run_tag;

DEFINE TABLE IF NOT EXISTS entity SCHEMAFULL;
DEFINE FIELD IF NOT EXISTS name ON entity TYPE string;
DEFINE FIELD IF NOT EXISTS kind ON entity TYPE string;
DEFINE FIELD IF NOT EXISTS run_tag ON entity TYPE string;
DEFINE INDEX IF NOT EXISTS entity_name_bm25 ON entity FIELDS name FULLTEXT ANALYZER chat_text BM25;

DEFINE TABLE IF NOT EXISTS has_chunk TYPE RELATION IN session OUT chunk ENFORCED;
DEFINE FIELD IF NOT EXISTS seq ON has_chunk TYPE int;
DEFINE TABLE IF NOT EXISTS mentions TYPE RELATION IN chunk OUT entity ENFORCED;
"""


def statements(dim: int) -> str:
    return SCHEMA.format(dim=dim)
