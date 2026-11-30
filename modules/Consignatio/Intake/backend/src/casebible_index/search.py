from __future__ import annotations

import asyncio
import re
import tempfile
from pathlib import Path

import duckdb

from .catalog_source import catalog_dsn
from .config import Settings
from .embed_stage import vectors_dir
from .models import SearchHit, SearchResponse
from .nim import NimClient
from .pg_search import CHUNKS as PG_CHUNKS
from .pg_search import search_chunks_pg
from .snapshots import newest_snapshot
from .summaries import documents_relation

# The embed stage's slot whose vectors match the query embedder (the registry embedding model, 2048-d).
SEARCH_SLOT = "text_nim"


def _connect() -> duckdb.DuckDBPyConnection:
    """Open an in-memory DuckDB capped at 2 GB that spills to the system temp directory."""
    connection = duckdb.connect(":memory:")
    connection.execute("SET memory_limit='2GB'")
    temp = Path(tempfile.gettempdir()).resolve().as_posix().replace("'", "''")
    connection.execute(f"SET temp_directory='{temp}'")
    return connection


def _sql_path(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def _lexical_score(query: str, text: str) -> float:
    terms = {term for term in re.findall(r"[\w'-]+", query.casefold()) if len(term) >= 3}
    if not terms:
        return 0.0
    haystack = text.casefold()
    return sum(term in haystack for term in terms) / len(terms)


class SemanticSearcher:
    def __init__(self, settings: Settings, nim_client: NimClient) -> None:
        self.settings = settings
        self.nim_client = nim_client

    async def search(
        self,
        query: str,
        *,
        limit: int = 10,
        document_type: str | None = None,
        path_prefix: str | None = None,
        hybrid: bool = True,
    ) -> SearchResponse:
        dsn = catalog_dsn()
        if dsn:
            return await self._search_postgres(
                dsn,
                query,
                limit=limit,
                document_type=document_type,
                path_prefix=path_prefix,
                hybrid=hybrid,
            )
        snapshot = newest_snapshot(self.settings.output_dir)
        if snapshot is None:
            raise FileNotFoundError("No active index snapshot exists; run `casebible-index index`")
        chunks_dir = self.settings.output_dir / "si_datasets" / "chunks"
        if not any(chunks_dir.glob("*.parquet")):
            return SearchResponse(
                query=query,
                model=self.settings.embed_model,
                snapshot=str(snapshot),
                hits=[],
            )
        vector = await self.nim_client.embed_query(query)
        candidates = await asyncio.to_thread(
            self._query_chunks,
            vector,
            max(limit * 8, 50),
            snapshot,
            document_type,
            path_prefix,
        )
        hits: list[SearchHit] = []
        for row in candidates:
            lexical = _lexical_score(query, row["text"]) if hybrid else 0.0
            semantic = float(row["semantic_score"])
            score = semantic * 0.9 + lexical * 0.1 if hybrid else semantic
            hits.append(
                SearchHit(
                    score=score,
                    semantic_score=semantic,
                    lexical_score=lexical,
                    **{key: value for key, value in row.items() if key != "semantic_score"},
                )
            )
        hits.sort(key=lambda hit: (hit.score, hit.semantic_score), reverse=True)
        return SearchResponse(
            query=query,
            model=self.settings.embed_model,
            snapshot=str(snapshot),
            hits=hits[:limit],
        )

    async def _search_postgres(
        self,
        dsn: str,
        query: str,
        *,
        limit: int,
        document_type: str | None,
        path_prefix: str | None,
        hybrid: bool,
    ) -> SearchResponse:
        """Search the Postgres copy (owner 2026-11-05: full-text search plus pgvector).

        Inputs: catalog DSN, query, limit, filters and ``hybrid`` (keyword and vector lists fused;
        False = vector list only). Output: the same SearchResponse shape as the Parquet path, with
        ``score`` the reciprocal-rank fusion, ``semantic_score`` the cosine similarity (0 when only
        the keyword list found it) and ``lexical_score`` the 0..1 ts_rank_cd. ``snapshot`` names
        the loaded snapshot. Side effects: one query embedding and one read-only transaction.
        """
        vector = await self.nim_client.embed_query(query)
        hits = await asyncio.to_thread(
            search_chunks_pg,
            dsn,
            query,
            vector,
            limit=limit,
            path_prefix=path_prefix,
            document_type=document_type,
            use_keyword=hybrid,
        )
        snapshot = str(hits[0].row.get("snapshot") or "") if hits else ""
        return SearchResponse(
            query=query,
            model=self.settings.embed_model,
            snapshot=f"postgres:{PG_CHUNKS}" + (f"@{snapshot}" if snapshot else ""),
            hits=[
                SearchHit(
                    score=hit.score,
                    semantic_score=hit.semantic if hit.semantic is not None else 0.0,
                    lexical_score=hit.lexical,
                    **{
                        k: ("" if v is None and k != "document_date" else v)
                        for k, v in hit.row.items()
                        if k in SearchHit.model_fields and k not in ("score",)
                    },
                )
                for hit in hits
            ],
        )

    def _query_chunks(
        self,
        vector: list[float],
        candidate_limit: int,
        snapshot: Path,
        document_type: str | None,
        path_prefix: str | None,
    ) -> list[dict[str, object]]:
        """Rank active chunks by cosine similarity against the slot's vector shards.

        Inputs: the query vector, how many candidates to return, the active snapshot and the
        optional document-type and path-prefix filters. Output: candidate rows with
        ``semantic_score``. Effects: read-only DuckDB over Parquet, memory capped at 2 GB.

        Vectors come from ``si_datasets/vectors/<slot>/`` keyed by ``content_hash`` (the embed
        stage's output since 2026-10-02), not from the chunk shard's inline ``embedding`` column:
        that column is the pre-2026-10-02 placeholder and is ``pending`` for 99.5% of chunks.
        Cosine against a zero vector is NaN, and DuckDB sorts NaN first in ``DESC``, so reading
        the inline column ranked arbitrary chunks on top of every query (fixed 2026-11-04).
        Chunks without a ``content_hash`` have no vector and drop out, as in the embed stage.
        """
        chunks_glob = self.settings.output_dir / "si_datasets" / "chunks" / "*.parquet"
        vectors_glob = vectors_dir(self.settings.output_dir, SEARCH_SLOT) / "*.parquet"
        if not any(vectors_glob.parent.glob(vectors_glob.name)):
            return []
        dims = int(self.settings.embed_dimensions)
        clauses: list[str] = ["c.content_hash IS NOT NULL"]
        parameters: list[object] = []
        if document_type:
            clauses.append("lower(COALESCE(d.document_type, c.document_type)) = lower(?)")
            parameters.append(document_type)
        if path_prefix:
            clauses.append("starts_with(lower(c.relative_path), lower(?))")
            parameters.append(path_prefix.replace("\\", "/"))
        where = "WHERE " + " AND ".join(clauses)
        filters = list(parameters)
        joins = f"""
            FROM read_parquet('{_sql_path(chunks_glob)}', union_by_name = true) c
            JOIN read_parquet('{_sql_path(snapshot)}') s
              USING (document_id, version_id, artifact_id)
            JOIN {documents_relation(self.settings.output_dir)} d
              USING (document_id, version_id, artifact_id)
        """
        vectors = f"read_parquet('{_sql_path(vectors_glob)}', union_by_name = true)"
        # Two statements, never one: the lake is about 13,000 small Parquet files, and scanning the
        # chunk and document globs twice in one plan ran out of file handles. Only named columns
        # are read; the inline ``embedding`` column alone is about 4 GB.
        # One connection per statement: DuckDB keeps a scan's file handles open on its connection,
        # and the container allows 1,024.
        connection = _connect()
        try:
            score = f"""
                SELECT v.content_hash,
                       max(array_cosine_similarity(
                           v.embedding::FLOAT[{dims}], ?::FLOAT[{dims}]
                       )) AS semantic_score
                FROM {vectors} v
                {{semi}}
                WHERE v.status = 'ok' AND len(v.embedding) = {dims}
                GROUP BY v.content_hash
                HAVING semantic_score IS NOT NULL AND NOT isnan(semantic_score)
                ORDER BY semantic_score DESC
                LIMIT ?
            """
            if filters:
                # Filtered: score only the hashes of chunks that pass the filters.
                connection.execute(
                    f"CREATE TEMP TABLE hashes AS SELECT DISTINCT c.content_hash {joins} {where}",
                    filters,
                )
                semi = "SEMI JOIN hashes h USING (content_hash)"
            else:
                # Unfiltered: every vector belongs to some chunk; inactive ones are dropped below.
                semi = ""
            top = connection.execute(
                score.format(semi=semi), [vector, candidate_limit * 2]
            ).fetchall()
        finally:
            connection.close()
        if not top:
            return []
        connection = _connect()
        try:
            connection.execute("CREATE TABLE top (content_hash VARCHAR, semantic_score DOUBLE)")
            connection.executemany("INSERT INTO top VALUES (?, ?)", top)
            cursor = connection.execute(
                f"""
                SELECT
                    c.document_id,
                    c.version_id,
                    c.chunk_id,
                    c.relative_path,
                    -- Vault identity on every hit (Claude Code · Opus 5 · 2026-09-22).
                    COALESCE(c.vault_key, '') AS vault_key,
                    COALESCE(c.resolution, 'unknown') AS resolution,
                    c.filename,
                    -- The document row is the authority for these: a streaming run writes
                    -- chunk shards before the summary exists, so the chunk copies are the
                    -- filename placeholder (Claude Code · Opus 5 · 2026-09-22).
                    COALESCE(d.document_type, c.document_type) AS document_type,
                    COALESCE(d.document_date, c.document_date) AS document_date,
                    COALESCE(d.title, c.title) AS title,
                    COALESCE(d.short_summary, c.short_summary) AS short_summary,
                    c.chunk_ordinal,
                    c.char_start,
                    c.char_end,
                    c.text,
                    t.semantic_score
                {joins}
                JOIN top t ON t.content_hash = c.content_hash
                {where}
                ORDER BY t.semantic_score DESC, c.relative_path, c.chunk_ordinal
                LIMIT ?
                """,
                [*filters, candidate_limit],
            )
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
        finally:
            connection.close()


def list_documents(settings: Settings, *, limit: int = 100) -> list[dict[str, object]]:
    snapshot = newest_snapshot(settings.output_dir)
    if snapshot is None:
        return []
    documents_glob = settings.output_dir / "si_datasets" / "documents" / "*.parquet"
    if not any(documents_glob.parent.glob(documents_glob.name)):
        return []
    connection = duckdb.connect(":memory:")
    try:
        cursor = connection.execute(
            f"""
            SELECT d.document_id, d.relative_path,
                   COALESCE(d.vault_key, '') AS vault_key,
                   COALESCE(d.resolution, 'unknown') AS resolution,
                   d.filename, d.title,
                   d.document_type, d.document_date, d.short_summary,
                   d.review_state, d.index_status
            FROM {documents_relation(settings.output_dir)} d
            JOIN read_parquet('{_sql_path(snapshot)}') s
              USING (document_id, version_id, artifact_id)
            ORDER BY d.relative_path
            LIMIT ?
            """,
            [limit],
        )
        columns = [description[0] for description in cursor.description]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    finally:
        connection.close()


# Byline: Claude Code · Sonnet 5 · 2026-09-14
# Only the columns the pipeline actually writes to the documents dataset are
# surfaced here (see models.py / pipeline.py `write_document_bundle`). Never add
# a field the extractor does not populate (no invented EXIF/PDF/media metadata) --
# a native panel renders a "not extracted" flag for those categories instead.
_LOOKUP_COLUMNS = (
    "d.document_id",
    "d.relative_path",
    "d.filename",
    "d.extension",
    "d.media_type",
    "d.byte_size",
    "d.content_sha256",
    "d.source_created_at",
    "d.source_modified_at",
    "d.indexed_at",
    "d.title",
    "d.document_type",
    "d.document_date",
    "d.date_basis",
    "d.short_summary",
    "d.detailed_summary",
    "d.people",
    "d.organizations",
    "d.locations",
    "d.dates_mentioned",
    "d.topics",
    "d.keywords",
    "d.case_relevance",
    "d.language",
    "d.confidence",
    "d.review_notes",
    "d.review_state",
    "d.record_role",
    "d.index_status",
    "d.extraction_method",
    "d.extraction_notes",
    "d.page_count",
    "d.text_char_count",
    "d.chunk_count",
    "d.summary_coverage",
    "d.summary_coverage_ratio",
    "d.summary_model",
    "d.embedding_model",
    "d.embedding_dimensions",
    "d.schema_version",
)


_FORBIDDEN_SQL_KEYWORDS = (
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "attach",
    "detach",
    "copy",
    "pragma",
    "create",
    "call",
    "checkpoint",
    "install",
    "load",
    "export",
    "import",
    "set ",
    "grant",
    "revoke",
    "vacuum",
    "merge",
)


class DuckDbQueryError(ValueError):
    pass


def run_lake_query(settings: Settings, sql: str, *, limit: int = 200) -> dict[str, object]:
    """Read-only SQL over the derived Parquet lake. Two fixed views only:
    `documents` and `chunks` (bound to this backend's own output dir) -- never an
    arbitrary filesystem path from the caller. Single SELECT statement, bounded
    result rows; any DDL/DML keyword is rejected before DuckDB ever sees it.
    """
    stripped = sql.strip().rstrip(";")
    if not stripped or len(stripped) > 8000:
        raise DuckDbQueryError("Query must be 1-8000 characters")
    if ";" in stripped:
        raise DuckDbQueryError("Only a single statement is allowed")
    lowered = stripped.casefold()
    if not lowered.startswith(("select", "with")):
        raise DuckDbQueryError("Only SELECT/WITH queries are allowed")
    for keyword in _FORBIDDEN_SQL_KEYWORDS:
        if keyword in lowered:
            raise DuckDbQueryError(f"Disallowed keyword in query: {keyword.strip()}")
    bounded_limit = min(max(limit, 1), 1000)
    documents_glob = settings.output_dir / "si_datasets" / "documents" / "*.parquet"
    chunks_glob = settings.output_dir / "si_datasets" / "chunks" / "*.parquet"
    connection = duckdb.connect(":memory:")
    try:
        if any(documents_glob.parent.glob(documents_glob.name)):
            connection.execute(
                f"CREATE VIEW documents AS SELECT * FROM {documents_relation(settings.output_dir)}"
            )
        if any(chunks_glob.parent.glob(chunks_glob.name)):
            connection.execute(
                f"CREATE VIEW chunks AS "
                f"SELECT * FROM read_parquet('{_sql_path(chunks_glob)}', union_by_name = true)"
            )
        wrapped = f"SELECT * FROM ({stripped}) AS query_result LIMIT {bounded_limit}"
        try:
            cursor = connection.execute(wrapped)
        except duckdb.Error as exc:
            raise DuckDbQueryError(f"Query failed: {type(exc).__name__}") from exc
        columns = [description[0] for description in cursor.description]
        rows = cursor.fetchall()

        def _cell(value: object) -> object:
            return value.isoformat() if hasattr(value, "isoformat") else value

        return {
            "columns": columns,
            "rows": [[_cell(value) for value in row] for row in rows],
            "row_count": len(rows),
            "truncated": len(rows) >= bounded_limit,
            "views_available": [
                name
                for name, glob_path in (("documents", documents_glob), ("chunks", chunks_glob))
                if any(glob_path.parent.glob(glob_path.name))
            ],
        }
    finally:
        connection.close()


def relative_path_for(settings: Settings, absolute_path: str) -> str | None:
    """Best-effort relative path of `absolute_path` under the configured source.

    Returns None (never raises) when the path is outside the configured source
    tree -- that is a normal "not this backend's source" outcome, not an error.
    """
    try:
        candidate = Path(absolute_path).resolve()
        source_root = settings.source_dir.resolve()
        if not candidate.is_relative_to(source_root):
            return None
        return candidate.relative_to(source_root).as_posix()
    except (OSError, ValueError):
        return None


def lookup_document(settings: Settings, absolute_path: str) -> dict[str, object]:
    """Real catalog/fingerprint row(s) for one source path; never reads source bytes.

    `found: False` (no exception) covers both "outside the configured source" and
    "inside the source but not yet indexed" -- the caller renders one small flag,
    never a fabricated row.
    """
    relative_path = relative_path_for(settings, absolute_path)
    if relative_path is None:
        return {"found": False, "reason": "path_outside_configured_source", "duplicates": []}
    snapshot = newest_snapshot(settings.output_dir)
    if snapshot is None:
        return {"found": False, "reason": "no_active_index_snapshot", "duplicates": []}
    documents_glob = settings.output_dir / "si_datasets" / "documents" / "*.parquet"
    if not any(documents_glob.parent.glob(documents_glob.name)):
        return {"found": False, "reason": "no_active_index_snapshot", "duplicates": []}
    connection = duckdb.connect(":memory:")
    try:
        columns_sql = ", ".join(_LOOKUP_COLUMNS)
        row = connection.execute(
            f"""
            SELECT {columns_sql}
            FROM {documents_relation(settings.output_dir)} d
            JOIN read_parquet('{_sql_path(snapshot)}') s
              USING (document_id, version_id, artifact_id)
            WHERE d.relative_path = ?
            ORDER BY d.indexed_at DESC
            LIMIT 1
            """,
            [relative_path],
        ).fetchone()
        if row is None:
            return {
                "found": False,
                "reason": "not_yet_indexed",
                "relative_path": relative_path,
                "duplicates": [],
            }
        names = [column.split(".", 1)[1] for column in _LOOKUP_COLUMNS]
        record: dict[str, object] = dict(zip(names, row, strict=True))
        for key, value in record.items():
            if hasattr(value, "isoformat"):
                record[key] = value.isoformat()
        duplicates: list[dict[str, object]] = []
        content_sha256 = record.get("content_sha256")
        if content_sha256:
            duplicate_rows = connection.execute(
                f"""
                SELECT d.relative_path, d.filename
                FROM {documents_relation(settings.output_dir)} d
                JOIN read_parquet('{_sql_path(snapshot)}') s
                  USING (document_id, version_id, artifact_id)
                WHERE d.content_sha256 = ? AND d.relative_path != ?
                LIMIT 50
                """,
                [content_sha256, relative_path],
            ).fetchall()
            duplicates = [{"relative_path": r[0], "filename": r[1]} for r in duplicate_rows]
        return {"found": True, "snapshot": str(snapshot), "duplicates": duplicates, **record}
    finally:
        connection.close()
