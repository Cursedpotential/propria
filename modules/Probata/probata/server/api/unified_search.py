"""Fuse independently available message, claim, passage and Holdings results."""

from __future__ import annotations

import asyncio
import base64
import json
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
    rows = [message_result(message) for message in page["items"]]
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
        return await holdings_search.search(
            subject=subject, query=q, kind=kind, limit=limit, quality=quality, cursor=None)
    return _empty("elasticsearch")


def message_result(message: dict) -> dict:
    source = message.get("source") or {}
    record = message["id"]
    key = base64.urlsafe_b64encode(record.encode()).decode().rstrip("=")
    return {**message, "path": record, "filename": source.get("name") or "SMS message",
            "match": "body", "engine": "surrealdb_bm25", "score": None, "size": None, "sha1": None,
            "source": "Normalized SMS", "source_ref": source, "kind": "record",
            "snippet": (message.get("body") or "")[:360],
            "open_url": f"/v1/sms/tables/message/records/{key}"}


def _passage_row(row: dict) -> dict:
    from server.studio.chat_passage_routes import ChatPlanPin, KnowledgeScope, PassageCitation, SpanRef

    source = {key: row[key] for key in ChatPlanPin.model_fields}
    spans = [{key: piece[key] for key in SpanRef.model_fields} for piece in json.loads(row["pieces_json"])]
    citation = PassageCitation(**source, chunk_id=row["chunk_id"], spans=spans, scope=KnowledgeScope())
    # Reuse the package reader's existing exact citation and original-source validation.
    query = urlencode({"chat_package": citation.package_id, "citation": citation.model_dump_json()})
    return _row(
        "vector", "surrealdb_hnsw", id=row["id"], path=row["id"], filename="Chat passage",
        source="Chat passage",
        source_ref={**source, "chunk_id": row["chunk_id"], "embedding_model": row["embedding_model"],
                    "distance": row["distance"]},
        kind="record", snippet=row["content"][:360], open_url=f"/read?{query}", size=None, sha1=None,
        score=row["distance"],
    )


async def _surreal_vector(q: str, limit: int, *, rerank_model: str = "") -> dict:
    from server.api.sms_routes import _sql
    from server.core.embedding_model import embedding_settings
    from server.core.llm import LLMError, embed_one, rerank

    config = embedding_settings()
    vector = await embed_one(q, settings=config, side="query")
    if len(vector) != config.dimensions:
        raise ValueError("Embedding dimensions differ from registry")
    # Read the existing HNSW index. The provider receives only text of returned candidates.
    rows, = await _sql(
        "SELECT id, content, embedding_model, package_id, occurrence_id, version_id, plan_ref, "
        "plan_revision, generation_id, plan_digest, chunk_id, archive_member, pieces_json, "
        "vector::distance::knn() AS distance "
        f"FROM chat_passage WHERE embedding <|{int(limit)},100|> $vector ORDER BY distance;",
        vector=vector,
    )
    candidates = []
    items = []
    unopenable = 0
    for row in rows:
        if not config.accepts_stored_model(row["embedding_model"]):
            continue
        try:
            result = _passage_row(row)
        except (KeyError, TypeError, ValueError):
            unopenable += 1
            continue
        candidates.append(row)
        items.append(result)
    provenance = {"embedding_model": config.litellm_model, "dimensions": config.dimensions,
                  "stored_models": sorted({row["embedding_model"] for row in candidates}),
                  "unopenable": unopenable}
    if rerank_model and candidates:
        try:
            ranks, request_id = await asyncio.to_thread(
                rerank, rerank_model, q, [row["content"] for row in candidates], timeout=12.0,
            )
        except LLMError:
            provenance["reranker"] = {"available": False, "model": rerank_model, "reason": "provider_error"}
        else:
            items = [dict(items[index], rerank_score=score, rerank_rank=rank)
                     for rank, (index, score) in enumerate(ranks, start=1)]
            provenance["reranker"] = {"available": True, "model": rerank_model, "count": len(items),
                                       "request_id": request_id}
    return {"items": items, "has_more": len(rows) == limit, "engine": "surrealdb_hnsw",
            "coverage": "chat_passage only", "provenance": provenance}


async def _global_vector(request: Request, q: str, limit: int) -> dict:
    from app.config import settings

    _owner(request)
    if not settings.search_vectors_configured:
        raise HTTPException(503, "Vector search is unconfigured")
    return await _surreal_vector(q, limit, rerank_model=settings.search_rerank_model.strip())


async def _surreal_graph_expand(q: str, limit: int) -> dict:
    from server.api.sms_routes import _sql

    rows, = await _sql(
        "SELECT id, quote, proposition, anchors, said_at, author_ref FROM claim "
        "WHERE quote @1@ $q ORDER BY said_at DESC LIMIT $limit;", q=q, limit=limit,
    )
    return {"items": [_row("graph", "claim_quote", id=r["id"], path=r["id"], filename="Claim",
                           source="Claim", source_ref=r, kind="record", snippet=(r.get("quote") or "")[:360],
                           open_url=None, size=None, sha1=None) for r in rows],
            "has_more": len(rows) == limit, "coverage": "claim quotes"}


async def _hybrid(request: Request, subject: str, q: str, kind: str, limit: int, scope: str,
                  quality: str) -> dict:
    """Hybrid lane: fuse ES BM25 + SurrealDB message_body BM25 + 2048-d HNSW + graph expansion."""
    from app.config import settings

    vectors_on = settings.search_vectors_configured

    lane_coros = {}
    if scope == "cells":
        lane_coros["cells"] = _cells(request, q, "both", limit, quality)
    if scope == "file_system":
        lane_coros["holdings"] = _es_lexical(subject, q, "both", limit, quality, scope)
    if scope in ("analysis", "platform", "file_system"):
        _owner(request)
        lane_coros["messages"] = _analysis(request, q, kind, limit)
        lane_coros["graph"] = _surreal_graph_expand(q, limit)
        if vectors_on:
            lane_coros["vector"] = _surreal_vector(q, limit, rerank_model=settings.search_rerank_model.strip())
    results = await asyncio.gather(*lane_coros.values(), return_exceptions=True)
    status = {}
    lane_items = []
    more = False
    for name, page in zip(lane_coros, results, strict=True):
        if isinstance(page, BaseException):
            status[name] = {"available": False, "reason": type(page).__name__}
            continue
        status[name] = {"available": True, "count": len(page["items"]), "coverage": page.get("coverage"),
                        **page.get("provenance", {})}
        more |= bool(page.get("has_more"))
        lane_items.append(page["items"])
    if not vectors_on:
        status["vector"] = {"available": False, "reason": "unconfigured"}
    fused = _rrf_fuse(*lane_items)
    rows = fused[:limit]
    return {"items": rows, "has_more": more or len(fused) > limit, "engine": "hybrid",
            "scope_status": status, "complete": False, "coverage": "partial", "count": len(rows)}


async def search(request: Request, subject: str, q: str, kind: str, limit: int, scope: str,
                 quality: str) -> dict:
    from app.service import holdings_search

    if not subject:
        raise HTTPException(401, "Sign in to Propria to search")
    if kind == "hybrid":
        return await _hybrid(request, subject, q, kind, limit, scope, quality)
    queries = {}
    if kind in ("vectors", "both") and scope in ("file_system", "platform", "analysis") and quality != "bad":
        queries["vector"] = _global_vector(request, q, limit)
    if scope == "file_system":
        queries["external"] = holdings_search.search(
            subject=subject, query=q, kind=kind, limit=limit, quality=quality, cursor=None)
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
                        "coverage": page.get("coverage", "partial"), **page.get("provenance", {})}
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
