"""Search Superindex chunks on Postgres: full-text plus pgvector, fused. One unit, one job: read.

> Byline: Claude Code · Opus 5.5 · 2026-11-05. Owner decision 2026-11-05 00:57 EST: "Use full text
> search, but move vector stores to PG vector."

Tables (casebible on casebible-pg, schema si; DDL and load in
``modules/Consignatio/casebible/tools/si_search_pgvector_*_20261105.*``):

- ``si.si_chunk_text_20261015``: one row per chunk of the active snapshot, GIN full-text index on
  ``to_tsvector('english', text)``.
- ``si.si_text_vector_nim_20261015``: the stored vectors of the registry embedding space (2048-d) keyed by
  ``content_hash``, HNSW on the ``halfvec(2048)`` cast with cosine distance.

A query runs two candidate lists, keyword (``websearch_to_tsquery`` in the 'english' and 'simple'
configurations, each with its own GIN index, ranked with ``ts_rank_cd``, the better of the two) and
vector (nearest content hashes, then their chunks), and fuses them with reciprocal-rank fusion
(k = 60), so a chunk found by both ranks first and either list alone still returns hits. With no
query vector (keyword mode) only the keyword list runs. Filters (path prefix, document type, chunk
kind) apply to both lists. Reads go through the read-only catalog login; nothing is written.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import duckdb

CHUNKS = "si.si_chunk_text_20261015"
VECTORS = "si.si_text_vector_nim_20261015"
DIMENSIONS = 2048
RRF_K = 60
# Both configurations are indexed (owner 2026-11-05 03:02 EST): 'english' stems, 'simple' keeps full
# names and rare spellings as written. A chunk matching either is a candidate; the better rank wins.
_EN = "to_tsvector('english', c.text)"
_SIMPLE = "to_tsvector('simple', c.text)"
_COLUMNS = (
    "chunk_id",
    "source_id",
    "document_id",
    "version_id",
    "sha1",
    "content_hash",
    "relative_path",
    "vault_key",
    "resolution",
    "filename",
    "document_type",
    "document_date",
    "title",
    "short_summary",
    "chunk_ordinal",
    "char_start",
    "char_end",
    "chunk_kind",
    "text",
    "snapshot",
)


class PgSearchError(RuntimeError):
    pass


@dataclass(frozen=True)
class PgChunkHit:
    """One fused chunk hit: the chunk row plus its keyword, vector and fused scores."""

    row: dict[str, object]
    lexical: float
    semantic: float | None
    score: float


def _literal(value: str) -> str:
    """Quote a PostgreSQL string literal; NUL is refused."""
    if "\x00" in value:
        raise ValueError("text must not contain NUL")
    return "'" + value.replace("'", "''") + "'"


def _vector_literal(vector: list[float]) -> str:
    if len(vector) != DIMENSIONS or not all(math.isfinite(v) for v in vector) or not any(vector):
        raise ValueError("query vector must be finite, nonzero and 2048-d")
    text = "[" + ",".join(repr(float(v)) for v in vector) + "]"
    return _literal(text) + f"::halfvec({DIMENSIONS})"


def _filters(path_prefix: str | None, document_type: str | None, chunk_kind: str | None) -> str:
    clauses = []
    if path_prefix:
        escaped = path_prefix.replace("\\", "/").replace("%", "\\%").replace("_", "\\_")
        clauses.append(f"c.relative_path LIKE {_literal(escaped + '%')} ESCAPE '\\'")
    if document_type:
        clauses.append(f"lower(c.document_type) = lower({_literal(document_type)})")
    if chunk_kind:
        clauses.append(f"c.chunk_kind = {_literal(chunk_kind)}")
    return "".join(" AND " + clause for clause in clauses)


def chunks_sql(
    query: str,
    vector: list[float] | None,
    *,
    limit: int,
    path_prefix: str | None = None,
    document_type: str | None = None,
    chunk_kind: str | None = None,
    use_keyword: bool = True,
) -> str:
    """Build the fused read-only query. Inputs are validated; every value is quoted.

    ``use_keyword=False`` with a vector runs the vector list alone (the old non-hybrid mode).
    """
    if vector is None and not use_keyword:
        raise ValueError("a vector is required when the keyword list is off")
    pool = max(limit * 4, 50)
    filters = _filters(path_prefix, document_type, chunk_kind)
    columns = ", ".join(f"c.{name}" for name in _COLUMNS)
    keyword = (
        f"SELECT c.chunk_id, greatest("
        f"CASE WHEN {_EN} @@ q.en THEN ts_rank_cd({_EN}, q.en, 33) ELSE 0 END, "
        f"CASE WHEN {_SIMPLE} @@ q.si THEN ts_rank_cd({_SIMPLE}, q.si, 33) ELSE 0 END"
        f")::float8 AS lexical FROM {CHUNKS} c, (SELECT websearch_to_tsquery('english', "
        f"{_literal(query)}) AS en, websearch_to_tsquery('simple', {_literal(query)}) AS si) q "
        f"WHERE ({_EN} @@ q.en OR {_SIMPLE} @@ q.si){filters} ORDER BY lexical DESC LIMIT {pool}"
    )
    parts = [
        f"kw AS ({keyword})",
        "kwr AS (SELECT chunk_id, lexical, row_number() OVER (ORDER BY lexical DESC) AS r FROM kw)",
    ]
    union = (
        "SELECT chunk_id, lexical, NULL::float8 AS semantic, r AS rl, NULL::bigint AS rv FROM kwr"
        if use_keyword
        else "SELECT NULL::text, NULL::float8, NULL::float8, NULL::bigint, NULL::bigint WHERE false"
    )
    if vector is not None:
        target = _vector_literal(vector)
        # Filtered queries look further down the vector list, because filters drop candidates.
        nearest = pool * (10 if filters else 1)
        parts += [
            f"nn AS (SELECT v.content_hash, "
            f"(1 - (v.embedding::halfvec({DIMENSIONS}) <=> {target}))::float8 AS semantic "
            f"FROM {VECTORS} v ORDER BY v.embedding::halfvec({DIMENSIONS}) <=> {target} "
            f"LIMIT {nearest})",
            f"vc AS (SELECT c.chunk_id, nn.semantic FROM nn JOIN {CHUNKS} c "
            f"ON c.content_hash = nn.content_hash WHERE true{filters} "
            f"ORDER BY nn.semantic DESC LIMIT {pool})",
            "vcr AS (SELECT chunk_id, semantic, row_number() OVER (ORDER BY semantic DESC) AS r "
            "FROM vc)",
        ]
        union += " UNION ALL SELECT chunk_id, NULL::float8, semantic, NULL::bigint, r FROM vcr"
    parts += [
        f"ranked AS ({union})",
        "fused AS (SELECT chunk_id, max(lexical) AS lexical, max(semantic) AS semantic, "
        f"sum(COALESCE(1.0 / ({RRF_K} + rl), 0) + COALESCE(1.0 / ({RRF_K} + rv), 0))::float8 "
        "AS score FROM ranked GROUP BY chunk_id)",
    ]
    return (
        "WITH " + ", ".join(parts) + f" SELECT {columns}, f.lexical, f.semantic, f.score "
        f"FROM fused f JOIN {CHUNKS} c USING (chunk_id) "
        f"ORDER BY f.score DESC, c.relative_path, c.chunk_ordinal LIMIT {int(limit)}"
    )


def search_chunks_pg(
    dsn: str,
    query: str,
    vector: list[float] | None,
    *,
    limit: int = 10,
    path_prefix: str | None = None,
    document_type: str | None = None,
    chunk_kind: str | None = None,
    use_keyword: bool = True,
) -> list[PgChunkHit]:
    """Run the fused chunk search against the catalog and return hits best first.

    Inputs: catalog DSN (read-only login), query text, the query vector (None for keyword only),
    limit and optional filters. Output: fused hits with ``lexical`` (0..1 ts_rank_cd), ``semantic``
    (cosine similarity, None when the chunk came only from the keyword list) and ``score`` (RRF).
    Side effects: one read-only transaction that raises ``hnsw.ef_search`` for this query only.
    Pick this for content questions over the indexed documents; messages have their own lane.
    """
    from .investigation.container_tree import connect_catalog

    sql = chunks_sql(
        query,
        vector,
        limit=limit,
        path_prefix=path_prefix,
        document_type=document_type,
        chunk_kind=chunk_kind,
        use_keyword=use_keyword,
    )
    ef_search = min(1000, max(limit * 4, 50) * (10 if path_prefix or document_type else 1))
    try:
        con = connect_catalog(dsn)
        try:
            con.execute("BEGIN")
            con.execute(
                f"CALL postgres_execute('catalog', 'SET LOCAL hnsw.ef_search = {int(ef_search)}')"
            )
            cursor = con.execute("SELECT * FROM postgres_query('catalog', ?)", [sql])
            names = [d[0] for d in cursor.description]
            rows = cursor.fetchall()
            con.execute("COMMIT")
        finally:
            con.close()
    except duckdb.Error as exc:
        raise PgSearchError("Chunk search catalog unavailable") from exc
    hits = []
    for values in rows:
        row = dict(zip(names, values, strict=True))
        lexical = row.pop("lexical")
        semantic = row.pop("semantic")
        score = row.pop("score")
        hits.append(
            PgChunkHit(
                row=row,
                lexical=float(lexical or 0.0),
                semantic=None if semantic is None else float(semantic),
                score=float(score or 0.0),
            )
        )
    return hits
