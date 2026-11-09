"""SurrealDB connection, schema setup and the ingest write path (LangChain vector store + graph edges).

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

from dataclasses import dataclass

from langchain_surrealdb.vectorstores import SurrealDBVectorStore
from surrealdb import RecordID, Surreal

from .catalog import SourceIdentity
from .chunking import chunk_session, session_key
from .config import Config
from .embeddings import RemoteEmbeddings
from .loaders import Session
from .schema import statements

WRITE_BATCH = 64


def connect(cfg: Config):
    conn = Surreal(cfg.surreal_url)
    level = cfg.surreal_auth_level
    creds = {"username": cfg.surreal_user, "password": cfg.surreal_pass}
    if level in ("namespace", "database"):
        creds["namespace"] = cfg.surreal_ns
    if level == "database":
        creds["database"] = cfg.surreal_db
    conn.signin(creds)
    conn.use(cfg.surreal_ns, cfg.surreal_db)
    return conn


def run(conn, sql: str, params: dict | None = None):
    """query_raw, raising on any statement error (the SDK's query() hides per-statement failures in some versions)."""
    raw = conn.query_raw(sql, params or {})
    if "error" in raw:
        raise RuntimeError(raw["error"]["message"])
    out = []
    for stmt in raw["result"]:
        if stmt["status"] != "OK":
            raise RuntimeError(f"SurrealQL error: {stmt['result']}")
        out.append(stmt["result"])
    return out


def apply_schema(conn, cfg: Config) -> None:
    run(conn, statements(cfg.embedding_dimensions))


def vector_store(conn, cfg: Config, embeddings: RemoteEmbeddings) -> SurrealDBVectorStore:
    return SurrealDBVectorStore(
        embeddings, conn, table="chunk", index_name="chunk_vector_idx", embedding_dimension=cfg.embedding_dimensions
    )


@dataclass
class IngestResult:
    sessions: int = 0
    chunks: int = 0
    entities: int = 0
    mentions: int = 0


def ingest_session(conn, vs: SurrealDBVectorStore, cfg: Config, s: Session, ident: SourceIdentity) -> tuple[IngestResult, list]:
    """Write one session: source, session, chunks (embedded by the vector store) and has_chunk edges. Idempotent."""
    docs = chunk_session(s, ident, cfg.run_tag)
    key = session_key(s)
    run(
        conn,
        """
        UPSERT type::record('source', $sha) CONTENT {
            path: $path, platform: $platform, sha256: $sha, md5: $md5, sha1: $sha1, size: $size,
            si_copy_id: $si_copy, si_content_id: $si_content, run_tag: $tag, ingested_at: time::now()
        };
        UPSERT type::record('session', $key) CONTENT {
            session_id: $sid, platform: $platform, title: $title, cwd: $cwd, source: type::record('source', $sha),
            started_at: $started, ended_at: $ended, turns: $turns, run_tag: $tag
        };
        DELETE has_chunk WHERE in = type::record('session', $key);
        """,
        {
            "sha": ident.sha256, "path": s.path, "platform": s.platform, "md5": ident.md5, "sha1": ident.sha1,
            "size": ident.size, "si_copy": ident.si_copy_id, "si_content": ident.si_content_id, "tag": cfg.run_tag,
            "key": key, "sid": s.session_id, "title": s.title, "cwd": s.cwd,
            "started": s.turns[0].ts if s.turns else None, "ended": s.turns[-1].ts if s.turns else None,
            "turns": len(s.turns),
        },
    )
    for i in range(0, len(docs), WRITE_BATCH):
        batch = docs[i : i + WRITE_BATCH]
        vs.add_documents(batch, ids=[d.id for d in batch])
        run(
            conn,
            """
            FOR $r IN $rows {
                RELATE (type::record('session', $key))->has_chunk->(type::record('chunk', $r.id)) SET seq = $r.seq;
            };
            """,
            {"key": key, "rows": [{"id": d.id, "seq": d.metadata["seq"]} for d in batch]},
        )
    return IngestResult(sessions=1, chunks=len(docs)), docs


def purge_run(conn, run_tag: str) -> dict[str, int]:
    """Delete every row a run created: chunks (their edges go with them), sessions, sources, then orphaned entities."""
    counts = {}
    for table, field in (("chunk", "metadata.run_tag"), ("session", "run_tag"), ("source", "run_tag"), ("entity", "run_tag")):
        counts[table] = run(conn, f"SELECT count() FROM {table} WHERE {field} = $t GROUP ALL", {"t": run_tag})[0]
        counts[table] = counts[table][0]["count"] if counts[table] else 0
        run(conn, f"DELETE {table} WHERE {field} = $t", {"t": run_tag})
    return counts
