"""Compose results inside Platform, keeping the scope authorities and identity."""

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


async def search(request: Request, subject: str, q: str, kind: str, limit: int, scope: str,
                 quality: str) -> dict:
    from app.service import holdings_search

    if not subject:
        raise HTTPException(401, "Sign in to Propria to search")
    queries = {}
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
