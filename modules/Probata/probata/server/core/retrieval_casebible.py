"""Adapt CaseBible chunk hits from the Superindex's Postgres search to exact context citations.

Byline: Codex · GPT-6.1-Sol · 2026-10-06 (vector-store adapter); Claude Code · Opus 5.5 · 2026-11-05 (moved to the
Superindex's POST /chunks/search over si.si_chunk_text_20261015, owner decision 2026-11-05: full-text search and
pgvector replace the empty vector-store collection; plan D7: the Workbench talks to the Superindex for search).

Inputs are the /chunks/search response and the requested mode; output keeps the chunk's own source/document/version
identity, SHA-1 source fingerprint, chunk-text hash and character offsets. No I/O happens here.
"""

from __future__ import annotations

from typing import Any, Literal

from server.core.retrieval_contracts import ReadHit, RetrievalScope

CASEBIBLE_VECTOR_NAME = "text_nim"
CASEBIBLE_MODES = frozenset({"keyword", "hybrid"})
CASEBIBLE_SCOPES = frozenset({"path_prefix"})
LOCATOR_FIELDS = ("version_id", "sha1", "vault_key", "catalog_path", "filename", "char_start", "char_end", "resolution")


def casebible_body(query: str, mode: Literal["keyword", "hybrid"], limit: int, scope: RetrievalScope) -> dict[str, Any]:
    """Build the /chunks/search request; input is a validated query, mode, limit and scope, output is JSON, no I/O.

    Only ``path_prefix`` narrows the search (the Postgres copy has no thread column; every chunk shares one
    source). Wildcards are refused rather than passed through.
    """
    body: dict[str, Any] = {"query": query, "mode": mode, "limit": limit}
    if scope.path_prefix:
        if any(wildcard in scope.path_prefix for wildcard in ("*", "?")):
            raise ValueError("CaseBible path_prefix wildcards are unsupported")
        body["path_prefix"] = scope.path_prefix
    return body


def casebible_hits(
    collection: str,
    result: dict[str, Any],
    *,
    mode: Literal["keyword", "hybrid"],
    limit: int,
) -> list[ReadHit]:
    """Convert /chunks/search hits to cited hits without guessing identity; perform no I/O.

    Inputs: the allowlisted collection, the response, the requested mode and the leg limit. Output: one ReadHit per
    hit with source_id, document_id, chunk_index, content_hash and a locator holding version_id, sha1, vault_key,
    catalog_path, filename and character offsets. A hit without source, document, version or content hash fails the
    leg, as does a response from a different collection or longer than the limit.
    """
    if result.get("collection") != collection:
        raise ValueError("CaseBible collection differs from the server allowlist")
    rows = result.get("hits")
    if not isinstance(rows, list) or len(rows) > limit:
        raise ValueError("invalid CaseBible result list")
    hits = []
    for row in rows:
        source_id = _required_text(row, "source_id")
        document_id = _required_text(row, "document_id")
        version_id = _required_text(row, "version_id")
        content_hash = _required_text(row, "content_hash")
        object_id = _required_text(row, "object_id")
        locator = {key: str(row[key]) for key in LOCATOR_FIELDS if row.get(key) is not None and row[key] != ""}
        locator["version_id"] = version_id
        chunk_index = row.get("chunk_index")
        hits.append(
            ReadHit(
                text=_required_text(row, "text"),
                score=float(row["score"]),
                citation={
                    "collection": collection,
                    "object_id": object_id,
                    "source_id": source_id,
                    "document_id": document_id,
                    "chunk_index": chunk_index if isinstance(chunk_index, int) else None,
                    "content_hash": content_hash,
                    "vector_name": CASEBIBLE_VECTOR_NAME if mode == "hybrid" else None,
                    "record_kind": row.get("record_kind") or None,
                    "locator": locator,
                },
            )
        )
    return hits


def _required_text(row: dict[str, Any], field: str) -> str:
    """Require a nonblank identity field; input is one hit, output is its unchanged string value."""
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"CaseBible chunk is missing {field}")
    return value
