"""Read-only Intake discovery endpoints. Byline: Codex · 2026-09-20."""
import hashlib
import re
from urllib.parse import quote
from propria_containerkit.locations import primary_storage_bucket
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.repo.intake_discovery import (
    DiscoveryError,
    atomic_unit,
    atomic_members,
    atomic_units,
    catalog_by_vault_key,
    catalog_page,
    units_for_member_keys,
    units_for_roots,
    units_under_prefix,
)
from app.service import holdings_search, holdings_source, search_core, search_scopes
from app.service.holdings_search import HoldingsSearchError
from app.service.intake_discovery import capabilities

router = APIRouter(prefix="/api/intake/discovery", tags=["intake-discovery"])


class HoldingsBrowseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str = Field(min_length=1, max_length=1024)
    account: str = Field(min_length=1, max_length=1024)
    root: str = Field(min_length=1, max_length=1024)
    directory: list[str] = Field(default_factory=list, max_length=32)


class HoldingsReadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    occurrence_id: str = Field(min_length=1, max_length=1024)
    observation_id: str = Field(min_length=1, max_length=1024)
    offset: int = Field(ge=0, lt=2**64)
    length: int = Field(ge=1, le=65536)


@router.post("/holdings/browse")
async def holdings_browse_endpoint(request: Request, body: HoldingsBrowseRequest):
    try:
        return await holdings_search.request_operation(
            "browse", subject=getattr(request.state, "subject_uid", ""), payload=body.model_dump(),
        )
    except holdings_search.HoldingsSearchError as error:
        raise HTTPException(error.status, {"code": error.code}) from None


@router.post("/holdings/read")
async def holdings_read_endpoint(request: Request, body: HoldingsReadRequest):
    try:
        pin = await holdings_source.pinned_source(getattr(request.state, "subject_uid", ""),
                                                   body.occurrence_id, body.observation_id)
        length = min(body.length, pin["size"] - body.offset)
        data = await holdings_source.read_range(pin, body.offset, length)
    except holdings_search.HoldingsSearchError as error:
        raise HTTPException(error.status, {"code": error.code}) from None
    return Response(data, status_code=206, media_type="application/octet-stream", headers={
        "Content-Range": f"bytes {body.offset}-{body.offset + length - 1}/{pin['size']}",
        "Cache-Control": "no-store", "Content-Disposition": "attachment",
        "X-Content-Type-Options": "nosniff", "X-Holdings-Range-Sha256": hashlib.sha256(data).hexdigest(),
    })


def _source_range(value: str | None, size: int) -> tuple[int, int]:
    if value is None:
        return 0, size
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", value)
    if match is None:
        raise HoldingsSearchError(416, "invalid_range")
    start, end = match.groups()
    if not start:
        if not end or not int(end):
            raise HoldingsSearchError(416, "invalid_range")
        return max(0, size - int(end)), size
    offset = int(start)
    stop = min(size, int(end) + 1) if end else size
    if offset >= stop:
        raise HoldingsSearchError(416, "invalid_range")
    return offset, stop


@router.get("/holdings/read")
async def holdings_open_endpoint(request: Request,
                                 occurrence_id: str = Query(..., min_length=1, max_length=1024),
                                 observation_id: str = Query(..., min_length=1, max_length=1024)):
    """Open an exact Holdings observation with the caller's existing root grant."""
    try:
        pin = await holdings_source.pinned_source(getattr(request.state, "subject_uid", ""),
                                                   occurrence_id, observation_id)
        requested_range = request.headers.get("range")
        start, stop = _source_range(requested_range, pin["size"])
        first = await holdings_source.read_range(pin, start, min(stop - start, holdings_source.MAX_RANGE))
    except holdings_search.HoldingsSearchError as error:
        headers = {"Content-Range": f"bytes */{pin['size']}"} if error.status == 416 else None
        raise HTTPException(error.status, {"code": error.code}, headers=headers) from None
    status = 206 if requested_range is not None else 200
    headers = {"Accept-Ranges": "bytes", "Content-Length": str(stop - start), "Cache-Control": "no-store",
               "Content-Disposition": f"attachment; filename*=UTF-8''{quote(pin['key'].rsplit('/', 1)[-1], safe='')}",
               "X-Content-Type-Options": "nosniff"}
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{stop - 1}/{pin['size']}"
    if len(first) == stop - start:
        headers["X-Holdings-Range-Sha256"] = hashlib.sha256(first).hexdigest()
        return Response(first, status_code=status, media_type="application/octet-stream", headers=headers)

    async def chunks():
        yield first
        for position in range(start + len(first), stop, holdings_source.MAX_RANGE):
            yield await holdings_source.read_range(pin, position, min(stop - position, holdings_source.MAX_RANGE))

    return StreamingResponse(chunks(), status_code=status, media_type="application/octet-stream", headers=headers)



class UnitLookupRequest(BaseModel):
    """One page of folder prefixes and object keys, asked about together."""

    model_config = ConfigDict(extra="forbid")
    roots: list[str] = Field(default_factory=list, max_length=200)
    keys: list[str] = Field(default_factory=list, max_length=400)


@router.post("/unit-lookup")
async def unit_lookup_endpoint(body: UnitLookupRequest):
    """Which of these folders are catalog units, and which keys are members."""
    try:
        roots = await run_in_threadpool(units_for_roots, body.roots)
        members = await run_in_threadpool(units_for_member_keys, body.keys)
        return {"units": roots["items"], "members": members["items"],
                "backend": "casebible_atomic_units", "source_links_verified": False,
                "members_truncated": members.get("items_truncated", False)}
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/units/under-prefix")
async def units_under_prefix_endpoint(prefix: str = Query(..., min_length=1, max_length=4096)):
    """Which recorded units the files under ONE vault folder belong to."""
    try:
        return await run_in_threadpool(units_under_prefix, prefix)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/catalog/by-vault-key")
async def catalog_by_vault_key_endpoint(vault_key: str = Query(..., min_length=1, max_length=4096)):
    """Catalog provenance for one vault object: original source, scope, path, occurrences."""
    try:
        return await run_in_threadpool(catalog_by_vault_key, vault_key)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/units")
async def units_endpoint(unit_type: str | None = Query(None, max_length=100), after_id: int = Query(-1, ge=-1), limit: int = Query(100, ge=1, le=200)):
    try:
        return await run_in_threadpool(atomic_units, unit_type=unit_type, after_id=after_id, limit=limit)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/units/{unit_id}")
async def unit_endpoint(unit_id: int):
    """Read one exact recorded catalog unit for Sources navigation.

    Input: nonnegative legacy catalog unit ID. Output: recorded metadata or its
    distinct 404/dependency error. Effects: read-only catalog lookup; choose over
    `/units` when following a unit or parent link rather than scanning a page.
    """
    try:
        if unit_id < 0:
            raise DiscoveryError("Invalid atomic unit", 422)
        return await run_in_threadpool(atomic_unit, unit_id)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/units/{unit_id}/members")
async def members_endpoint(unit_id: int, limit: int = Query(100, ge=1, le=200), cursor: str | None = Query(None, max_length=8192)):
    try:
        if unit_id < 0:
            raise DiscoveryError("Invalid atomic unit", 422)
        return await run_in_threadpool(atomic_members, unit_id, limit=limit, cursor=cursor)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/capabilities")
async def capabilities_endpoint():
    try:
        return await run_in_threadpool(capabilities)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/tree")
async def tree_endpoint(parent: str = Query("", max_length=4096), limit: int = Query(100, ge=1, le=200), cursor: str | None = Query(None, max_length=8192)):
    try:
        return await run_in_threadpool(catalog_page, parent=parent, limit=limit, cursor=cursor)
    except DiscoveryError as error:
        raise HTTPException(error.status, error.message) from None


@router.get("/copies")
async def copies_endpoint(
    sha1: str | None = Query(None, min_length=8, max_length=64),
    md5: str | None = Query(None, min_length=8, max_length=64),
    limit: int = Query(200, ge=1, le=1000),
    include_bad: bool = Query(False, description="Also return scrambled, zero-filled and empty copies"),
):
    """Every recorded copy of one content, by hash, from the Unity file list (Find-7's inspector).

    Inputs: sha1 and/or md5 (at least one), a cap and ``include_bad``. Output: ``{items, count, omitted_bad,
    copy_quality, good_copy_sha1, intact_twin}``. Rows carry ``copy_quality``, ``quality_basis`` and
    ``good_copy_sha1``; scrambled, zero-filled and empty copies are left out (counted in ``omitted_bad``) unless
    ``include_bad``; when the content is scrambled and its intact twin is known, ``intact_twin`` is ``{sha1, items}``
    (the twin's copies, marked ``twin_of``; never in ``items``, so older callers cannot mistake them for copies)
    (Matt 2026-11-23, docs/planning/copy-quality-20261123/PROPOSAL.md §4). Side effects: a cache or Delta read of
    the file list. A missing hash never matches; rows with no hash are never grouped with anything.
    """
    if not sha1 and not md5:
        raise HTTPException(422, "Pass sha1 or md5")
    try:
        answer = await search_core.copies(sha1=sha1, md5=md5, limit=limit, include_bad=include_bad)
    except RuntimeError as error:
        raise HTTPException(502, str(error)) from None
    return {**answer, "count": len(answer["items"])}


class QualityRequest(BaseModel):
    """B2 keys whose copy quality is wanted (at most 5,000 per call)."""

    model_config = ConfigDict(extra="forbid")
    bucket: str = Field(
        default_factory=primary_storage_bucket,
        min_length=1,
        max_length=200,
    )
    keys: list[str] = Field(..., max_length=5000)


@router.post("/quality")
async def quality_endpoint(request: QualityRequest):
    """Copy quality of the catalog files at these B2 keys (Container Studio's mount scan marks members with it).

    Input: ``{bucket, keys}``. Output: ``{items: [{key, copy_quality, quality_basis, good_copy_sha1}], count}``; a
    key the catalog does not hold is absent, and ``copy_quality`` None means unchecked, not proven good. Read-only.
    Byline: Claude Code · Opus 5.5 · 2026-11-24
    """
    try:
        rows = await search_core.quality_by_key(request.bucket, request.keys)
    except RuntimeError as error:
        raise HTTPException(502, str(error)) from None
    return {"items": rows, "count": len(rows)}


# Old UI modes, mapped onto the Find-5 kinds while the Search screen is rebuilt (Find-7).
_MODE_TO_KIND = {"filename_prefix": "names", "filename_substring": "names", "contents": "vectors", "hybrid": "both"}


@router.get("/search")
async def search_endpoint(
    request: Request,
    q: str = Query(..., min_length=1, max_length=4096),
    kind: Literal["vectors", "names", "both", "hybrid"] = "both",
    mode: Literal["filename_prefix", "filename_substring", "contents", "hybrid"] | None = None,
    parent: str = Query("", max_length=4096),
    limit: int = Query(20, ge=1, le=100),
    cursor: str | None = Query(None, max_length=8192),
    atomic_unit: str | None = None,
    file_type: str | None = None,
    scope: Literal["file_system", "external", "platform", "cells", "analysis", "evidence", "code"] = "file_system",
    quality: Literal["good", "bad", "all"] = Query(
        "good", description="Copy quality: good hides scrambled, zero-filled and empty copies; bad shows only them; all"),
):
    """Search the Unity index by meaning, by file name, or both, in one of the four stage scopes.

    The platform-wide search module (Matt 2026-11-16: "Everybody can call it"): the Workbench calls it here and
    every module and agent calls the same function at ``GET /v1/search`` (tailnet, no identity). Inputs: the words,
    a kind (or a legacy ``mode``, mapped), a per-side row cap and ``scope``: file_system (every file, default),
    platform (files container placement registered; rows carry container_id), analysis and evidence (501 until their stage records
    exist), code (the platform code index, Unity platform_bldr.code.entries; rows carry code_kind, summary, commit). Output: rows in the one search shape plus legacy aliases (``id``/``rel``/``name``), the scope and a
    ``scope_note`` on what a scoped result can leave out. Side effects: read-only calls to LiteLLM, SurrealDB, Unity
    and the Delta table on B2. No read of the Superindex service, PostgreSQL ``si`` or a vector store. Folder, cursor,
    unit and type filters are not supported yet. Byline: Find-6 2026-11-10; scopes Claude Code · Opus 5.5 · 2026-11-16
    """
    if not q.strip():
        raise HTTPException(422, "Enter a search term")
    if atomic_unit is not None or file_type is not None:
        raise HTTPException(422, "Atomic-unit and file-type filters are not supported yet")
    if mode is not None:
        kind = _MODE_TO_KIND[mode]
    if parent or (cursor and scope != "external"):
        raise HTTPException(422, "Folder filters are unavailable; only external search accepts a cursor")
    return await search_for_request(request, q, kind, limit, scope, quality=quality, cursor=cursor)


async def search_for_request(request: Request, q: str, kind: str, limit: int, scope: str, *,
                             quality: str = "good", cursor: str | None = None) -> dict:
    """Search from Workbench or the mounted Studio with the same caller identity."""
    if not q.strip():
        raise HTTPException(422, "Enter a search term")
    if scope in ("file_system", "platform", "cells", "analysis"):
        from server.api.unified_search import search

        return await search(request, getattr(request.state, "subject_uid", ""), q, kind, limit, scope, quality)
    if scope != "external":
        return await search_stage(q, kind, limit, scope, quality)
    try:
        return await holdings_search.search(
            subject=getattr(request.state, "subject_uid", ""),
            query=q, kind=kind, limit=limit, quality=quality, cursor=cursor,
        )
    except holdings_search.HoldingsSearchError as error:
        raise HTTPException(error.status, {"code": error.code}) from None


async def search_stage(q: str, kind: str, limit: int, scope: str, quality: str = "good") -> dict:
    """Run stage search and shape its existing API response for in-process callers."""
    if not q.strip():
        raise HTTPException(422, "Enter a search term")
    try:
        rows = await search_core.search(q, kind, limit, scope, quality)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    except search_scopes.ScopeNotAvailable as error:
        raise HTTPException(501, str(error)) from None
    except RuntimeError as error:
        raise HTTPException(502, str(error)) from None
    items = [{**row, "id": row["path"], "rel": row["path"], "name": row["filename"],
              "kind": "content_hit" if row["match"] == "vector" else "file", "source_ref": None} for row in rows]
    note = search_scopes.note(scope, kind)
    if scope in ("file_system", "platform") and kind in ("vectors", "both") and not search_core.catalog_available():
        coverage = "Only vector matches are available. Recorded paths and copy quality have not been verified against current files."
        note = f"{note} {coverage}" if note else coverage
    return {"backend": "find5_search", "items": items, "count": len(items), "scope": scope, "quality": quality,
            "scope_note": note, "coverage": "unknown", "complete": False,
            "has_more": False, "next_cursor": None,
            "query_scope": {"kind": kind, "query": q, "parent": None, "scope": scope}}
