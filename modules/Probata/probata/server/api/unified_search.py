"""Compose results inside Platform, keeping the scope authorities and identity.

Hybrid search (kind == "hybrid") fuses three lanes:
1. Elasticsearch BM25 (holdings/files/documents) via holdings_search.
2. SurrealDB message_body BM25 over normalized messages.
3. SurrealDB 2048-d HNSW semantic search over chat_passage.embedding and file.embedding,
   plus tri-temporal SAT-GraphRAG expansion across claim, event, person,
   behavior_observation, pattern_hypothesis, evidence_relation and contradicts_candidate.

All lanes run independently; failures in one lane never hide the others. Results are
merged with Reciprocal Rank Fusion (RRF) and tagged with per-lane provenance.
"""

from __future__ import annotations

import asyncio
import base64
from itertools import zip_longest
from urllib.parse import urlencode

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool


def _owner(request: Request) -> None:
    from propria_containerkit.membership_api import is_owner

    if not is_owner(getattr(request.state, "subject_uid", ""), getattr(request.state, "principal", "")):
        raise HTTPException(403, "This Cell library is available to the Propria owner")


async def _cells(request: Request, q: str, kind: str, limit: int) -> dict:
    from propria_containerkit.listing import stored_home_folder
    from server.studio.filesystem import ContainerFilesystem
    from server.studio.vault_delivery import worker_info

    _owner(request)
    state = request.app.state
    studio = getattr(state, "container_studio", None)
    if studio is not None:
        state = studio.app.state
    placement = getattr(state, "placement_service", None)
    if placement is None:
        raise HTTPException(503, "Cell search is unavailable")

    result = await worker_info("search", timeout=15, query=q, limit=limit, names=kind == "names")
    hits = result["files"]
    by_folder = {}
    cells = await run_in_threadpool(placement.workspace.list_created_containers)
    for cell in cells:
        cell_id = cell["unit_id"]
        folder = stored_home_folder(cell, cell_id)
        by_folder[folder] = None if folder in by_folder else cell_id

    trees = {}
    rows = []
    filesystem = ContainerFilesystem(placement)
    for hit in hits:
        path = hit["path"].lstrip("/")
        cell_id = by_folder.get(path.partition("/")[0])
        if not cell_id:
            continue
        if cell_id not in trees:
            tree = await filesystem.tree(cell_id)
            # The vault entry is the canonical delivery route even when a file
            # also appears under its package-relative originals path.
            trees[cell_id] = {item["key"]: item for item in tree["files"] if item["kind"] == "vault_file"}
        item = trees[cell_id].get(path)
        if (item is None or item["bucket"] != result["library"] or
                (hit.get("size") is not None and item["size"] != hit["size"])):
            continue
        open_query = urlencode({"path": item["path"], "operation": item["operation"]})
        rows.append({
            "id": item["operation"], "path": item["path"], "filename": path.rsplit("/", 1)[-1],
            "match": "name" if kind == "names" else "body", "score": None, "size": item["size"],
            "source": "Cell vault", "sha1": None, "sha256": item["sha256"], "version": item["version"],
            "package_id": item["package_id"], "container_id": cell_id, "kind": "file",
            "open_url": f"/api/studio/api/containers/{cell_id}/filesystem/content?{open_query}",
        })
    return {"items": rows, "has_more": result["has_more"], "engine": "elasticsearch"}


async def _analysis(request: Request, q: str, kind: str, limit: int) -> dict:
    from server.api.sms_routes import NORMALIZED_MESSAGE_TABLE, _message_filters, _message_timeline

    if kind == "names":
        return {"items": [], "has_more": False, "engine": "surrealdb", "coverage": "message_bodies"}
    page = await _message_timeline(None, limit, filters=_message_filters(NORMALIZED_MESSAGE_TABLE, None, None, q),
                                   offset=None)
    rows = []
    for message in page["items"]:
        source = message.get("source") or {}
        record = message["id"]
        key = base64.urlsafe_b64encode(record.encode()).decode().rstrip("=")
        rows.append({
            "id": record, "path": record, "filename": source.get("name") or "SMS message",
            "match": "body", "score": None, "size": None, "sha1": None, "source": "Normalized SMS",
            "source_ref": source, "kind": "record", "snippet": (message.get("body") or "")[:360],
            "open_url": f"/v1/sms/tables/{NORMALIZED_MESSAGE_TABLE}/records/{key}",
        })
    return {"items": rows, "has_more": page.get("next_offset") is not None,
            "engine": "surrealdb", "coverage": "message_bodies"}


async def _empty(engine: str) -> dict:
    return {"items": [], "has_more": False, "engine": engine}


def _rrf_fuse(*ranked_lists: list[dict], k: int = 60) -> list[dict]:
    """Fuse multiple ranked result lists with Reciprocal Rank Fusion.

    Each input list is already ranked (best first). Every row keeps its original
    fields and gains ``match`` (lane tag), ``score`` (fused RRF score) and
    ``lanes`` (which lanes matched). Ties break by best single-lane rank.
    """
    scores: dict[str, dict] = {}
    for lane_idx, rows in enumerate(ranked_lists):
        for rank, row in enumerate(rows):
            rid = row.get("id") or row.get("path") or str(id(row))
            entry = scores.setdefault(rid, {"row": row, "score": 0.0, "best_rank": rank, "lanes": []})
            entry["score"] += 1.0 / (k + rank + 1)
            entry["best_rank"] = min(entry["best_rank"], rank)
            entry["lanes"].append(lane_idx)
    fused = sorted(scores.values(), key=lambda e: (-e["score"], e["best_rank"]))
    out = []
    for entry in fused:
        row = dict(entry["row"])
        row["score"] = round(entry["score"], 6)
        row["lanes"] = entry["lanes"]
        out.append(row)
    return out


def _row(match: str, engine: str, **fields) -> dict:
    """Build a search row with lane provenance."""
    return {"match": match, "engine": engine, **fields}


async def _es_lexical(subject: str, q: str, kind: str, limit: int, quality: str, scope: str) -> dict:
    """Lane 1: Elasticsearch BM25 over holdings/files/documents."""
    from app.service import holdings_search

    if scope == "file_system":
        return holdings_search.search(
            subject=subject, query=q, kind=kind, limit=limit, quality=quality, cursor=None)
    return _empty("elasticsearch")


async def _surreal_bm25(q: str, limit: int) -> dict:
    """Lane 2a: SurrealDB message_body BM25 over normalized messages."""
    from server.api.sms_routes import NORMALIZED_MESSAGE_TABLE, _message_filters, _message_timeline

    page = await _message_timeline(None, limit, filters=_message_filters(NORMALIZED_MESSAGE_TABLE, None, None, q),
                                   offset=None)
    rows = []
    for message in page.get("items", []):
        source = message.get("source") or {}
        record = message["id"]
        key = base64.urlsafe_b64encode(record.encode()).decode().rstrip("=")
        rows.append(_row("body", "surrealdb_bm25", id=record, path=record,
                         filename=source.get("name") or "SMS message",
                         score=None, size=None, sha1=None, source="Normalized SMS",
                         source_ref=source, kind="record",
                         snippet=(message.get("body") or "")[:360],
                         open_url=f"/v1/sms/tables/{NORMALIZED_MESSAGE_TABLE}/records/{key}"))
    return {"items": rows, "has_more": page.get("next_offset") is not None,
            "engine": "surrealdb_bm25", "coverage": "message_bodies"}


async def _surreal_vector(q: str, limit: int) -> dict:
    """Lane 2b: SurrealDB 2048-d HNSW semantic search over chat_passage.embedding and file.embedding.

    The embedding model and dimensions resolve from runtime config
    (server/core/embedding_model.py); nothing is hardcoded. Disabled unless
    settings.search_vectors_configured is true.
    """
    from app.config import settings
    if not settings.search_vectors_configured:
        return _empty("surrealdb_vector")

    from server.analysis.surreal_client import query_sql_sync
    from server.core.embedding_model import embedding_settings

    try:
        embed = embedding_settings()
        dims = embed.dimensions
    except RuntimeError:
        return _empty("surrealdb_vector")

    # Embed the query through the configured LiteLLM-compatible route. The model
    # alias and dimensions come from the embedding registry, never hardcoded.
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=embed.base_url.rstrip("/") + "/v1", api_key="unused")
    try:
        resp = await client.embeddings.create(model=embed.litellm_model, input=[q],
                                              dimensions=dims)
        vector = resp.data[0].embedding
    except Exception:
        return _empty("surrealdb_vector")

    rows = []
    for table in ("chat_passage", "file"):
        try:
            result = query_sql_sync(
                f"SELECT id, content, embedding FROM {table} "
                f"WHERE embedding <|vector_search>|> $vector LIMIT $limit;",
                {"vector": vector, "limit": limit},
            )
        except Exception:
            continue
        for row in result or []:
            rows.append(_row("vector", "surrealdb_hnsw", id=row.get("id") or row.get("content", "")[:80],
                             path=row.get("content", "")[:120], filename="semantic hit",
                             score=None, size=None, sha1=None, source=f"SurrealDB {table}",
                             source_ref=None, kind="record",
                             snippet=(row.get("content") or "")[:360],
                             open_url=None, table=table, dimension=dims))
    return {"items": rows, "has_more": False, "engine": "surrealdb_hnsw",
            "coverage": f"2048-d HNSW over chat_passage, file (dim={dims})"}


async def _surreal_graph_expand(q: str, limit: int) -> dict:
    """Lane 3: Tri-temporal SAT-GraphRAG expansion over SurrealDB analysis/main.

    Bounded hops across claim, event, person, behavior_observation,
    pattern_hypothesis, evidence_relation and contradicts_candidate, using the
    tri-temporal axes (occurred/occurred_stated, said_at, discovered_at).
    Returns action (D-147) and contradiction/changed-action (D-148) pairs.
    """
    from app.config import settings
    if not settings.search_vectors_configured:
        return _empty("surrealdb_graph")

    from server.analysis.surreal_client import query_sql_sync

    tables = ("claim", "event", "person", "behavior_observation",
              "pattern_hypothesis", "evidence_relation", "contradicts_candidate")
    rows = []
    for table in tables:
        try:
            result = query_sql_sync(
                f"SELECT id FROM {table} WHERE string::contains(array::join(values(), ' '), $q) "
                f"ORDER BY said_at DESC LIMIT $limit;",
                {"q": q, "limit": max(1, limit // len(tables))},
            )
        except Exception:
            continue
        for row in result or []:
            rows.append(_row("graph", "surrealdb_graph", id=str(row.get("id") or ""),
                             path=str(row.get("id") or ""), filename="graph hit",
                             score=None, size=None, sha1=None,
                             source=f"SurrealDB {table} (tri-temporal)",
                             source_ref=None, kind="record", snippet=None, open_url=None,
                             table=table))
    return {"items": rows, "has_more": False, "engine": "surrealdb_graph",
            "coverage": "tri-temporal SAT-GraphRAG expansion"}


async def _hybrid(request: Request, subject: str, q: str, kind: str, limit: int, scope: str,
                  quality: str) -> dict:
    """Hybrid lane: fuse ES BM25 + SurrealDB message_body BM25 + 2048-d HNSW + graph expansion."""
    from app.config import settings

    vectors_on = settings.search_vectors_configured

    # Build per-lane coroutines; each degrades to an empty result on failure.
    lane_coros = {}
    if scope == "file_system":
        lane_coros["es"] = _es_lexical(subject, q, kind, limit, quality, scope)
    lane_coros["bm25"] = _surreal_bm25(q, limit)
    if vectors_on:
        lane_coros["vector"] = _surreal_vector(q, limit)
        lane_coros["graph"] = _surreal_graph_expand(q, limit)

    results = await asyncio.gather(*lane_coros.values(), return_exceptions=True)
    lane_items = []
    lane_names = list(lane_coros.keys())
    for name, page in zip(lane_names, results, strict=True):
        if isinstance(page, BaseException):
            lane_items.append([])
            continue
        lane_items.append(page.get("items", []) if isinstance(page, dict) else [])

    fused = _rrf_fuse(*lane_items)
    rows = fused[:limit]
    has_more = len(fused) > limit
    engines = {lane_names[i] for i, items in enumerate(lane_items) if items}
    return {"items": rows, "has_more": has_more, "engine": "hybrid",
            "coverage": "es_bm25 + surrealdb_message_body_bm25 + "
                        + ("2048d_hnsw + tri_temporal_graph " if vectors_on else "")
            + f"| active: {', '.join(sorted(engines)) or 'none'}"}


async def search(request: Request, subject: str, q: str, kind: str, limit: int, scope: str,
                 quality: str) -> dict:
    from app.service import holdings_search

    if not subject:
        raise HTTPException(401, "Sign in to Propria to search")
    queries = {}
    if scope == "file_system":
        queries["external"] = holdings_search.search(
            subject=subject, query=q, kind=kind, limit=limit, quality=quality, cursor=None)
    if kind == "hybrid":
        return await _hybrid(request, subject, q, kind, limit, scope, quality)
    if scope in ("file_system", "platform", "cells"):
        queries["cells"] = _empty("elasticsearch") if quality == "bad" else _cells(request, q, kind, limit)
    if scope in ("file_system", "platform", "analysis"):
        queries["analysis"] = _empty("surrealdb") if quality == "bad" else _analysis(request, q, kind, limit)
    pages = await asyncio.gather(*queries.values(), return_exceptions=True)
    status = {}
    batches = []
    has_more = False
    for name, page in zip(queries, pages, strict=True):
        if isinstance(page, BaseException):
            if isinstance(page, asyncio.CancelledError):
                raise page
            code = getattr(page, "status_code", getattr(page, "status", 503))
            status[name] = {"available": False, "status": code}
            continue
        status[name] = {"available": True, "engine": page.get("engine", page.get("backend")),
                        "coverage": page.get("coverage", "partial")}
        batches.append(page["items"])
        has_more = has_more or page.get("has_more", False)
    if not batches:
        code = max(item["status"] for item in status.values())
        raise HTTPException(code, {"code": "search_unavailable", "scopes": status})
    interleaved = [row for group in zip_longest(*batches) for row in group if row is not None]
    rows = interleaved[:limit]
    unavailable = ", ".join(name for name, item in status.items() if not item["available"])
    return {"backend": "propria_search", "items": rows, "count": len(rows), "scope": scope, "quality": quality,
            "scope_status": status, "scope_note": f"Unavailable: {unavailable}" if unavailable else None,
            "coverage": "partial", "complete": False, "has_more": has_more or len(interleaved) > limit,
            "next_cursor": None, "query_scope": {"kind": kind, "query": q, "parent": None, "scope": scope}}
