"""Actual normalized-context routes inside the existing Intake application."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

from .imports import ImportInvalid, NativeImport, import_source
from .models import ContextBatch
from .runtime import connect_context_store
from .sources import PinnedSourceReader, SourceReadError
from .store import ContextConflict, ContextStore, ContextStoreError

router = APIRouter(prefix="/context", tags=["context"])


async def context_store(request: Request) -> AsyncIterator[ContextStore]:
    """Use an injected dedicated store or the real configured server, never invented local state."""
    try:
        existing = getattr(request.app.state, "context_store", None)
        if existing is not None:
            if not isinstance(existing, ContextStore):
                raise HTTPException(503, "Invalid context store binding")
            yield existing
        else:
            async with connect_context_store() as repository:
                yield repository
    except (HTTPException, RequestValidationError):
        raise
    except Exception as exc:
        raise HTTPException(503, "Context database unavailable") from exc


Store = Annotated[ContextStore, Depends(context_store)]


def _store_error(exc: ContextStoreError) -> HTTPException:
    """Distinguish real conflicts from outages without exposing query or credential details."""
    if isinstance(exc, ContextConflict):
        return HTTPException(
            409, "Stored context identity has different content; use a new generation"
        )
    return HTTPException(503, "Context database operation failed")


@router.post("/batches")
async def ingest_context_batch(batch: ContextBatch, store: Store) -> dict:
    """Persist one parsed batch; this does not claim whole-import completion or promote evidence."""
    try:
        return await store.ingest_batch(batch)
    except ContextStoreError as exc:
        raise _store_error(exc) from exc


@router.get("/source")
async def read_context_source(
    store: Store, matter_id: str, occurrence_id: str, version_id: str
) -> dict:
    """Read exact source metadata for one matter/occurrence/version."""
    try:
        source = await store.get_source(matter_id, occurrence_id, version_id)
    except ContextStoreError as exc:
        raise _store_error(exc) from exc
    if source is None:
        raise HTTPException(404, "Context source not found")
    return source.model_dump(mode="json")


@router.get("/sources")
async def list_context_sources(
    store: Store,
    matter_id: str,
    after_key: Annotated[str | None, Query(max_length=4096)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict:
    """List retained source versions for a matter with deterministic bounded pagination.

    Scoped strictly to the given matter_id. Returns source versions with their exact
    occurrence/version locators and a cursor for the next page.
    """
    try:
        return await store.list_sources(matter_id, after_key=after_key, limit=limit)
    except ValueError as exc:
        raise HTTPException(422, "Invalid source cursor") from exc
    except ContextStoreError as exc:
        raise _store_error(exc) from exc


@router.get("/generation")
async def read_context_generation(
    store: Store, matter_id: str, occurrence_id: str, version_id: str, generation_id: str
) -> dict:
    """Read a pinned parser generation without substituting a guessed latest version."""
    try:
        generation = await store.get_generation(matter_id, occurrence_id, version_id, generation_id)
    except ContextStoreError as exc:
        raise _store_error(exc) from exc
    if generation is None:
        raise HTTPException(404, "Context generation not found")
    return generation.model_dump(mode="json")


@router.get("/records")
async def read_context_records(
    store: Store,
    matter_id: str,
    occurrence_id: str,
    version_id: str,
    generation_id: str,
    after_ordinal: Annotated[int, Query(ge=-1)] = -1,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> dict:
    """Page actual normalized records in source order within an exact generation."""
    try:
        generation = await store.get_generation(matter_id, occurrence_id, version_id, generation_id)
        if generation is None:
            raise HTTPException(404, "Context generation not found")
        return await store.list_records(
            matter_id,
            occurrence_id,
            version_id,
            generation_id,
            after_ordinal=after_ordinal,
            limit=limit,
        )
    except ContextStoreError as exc:
        raise _store_error(exc) from exc


async def context_source_reader(request: Request) -> AsyncIterator[PinnedSourceReader]:
    """Bind the existing configured source store; injection is only an explicit app binding."""
    reader = getattr(request.app.state, "context_source_reader", None)
    if reader is not None:
        if not isinstance(reader, PinnedSourceReader):
            raise HTTPException(503, "Invalid original-source reader binding")
        yield reader
        return
    async with httpx.AsyncClient(timeout=60) as client:
        yield PinnedSourceReader.configured(client)


Reader = Annotated[PinnedSourceReader, Depends(context_source_reader)]


@router.post("/imports")
async def import_native_context(payload: NativeImport, store: Store, reader: Reader) -> dict:
    """Import a retained original through a real parser into the new context database."""
    try:
        return await import_source(payload, store, reader)
    except SourceReadError as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    except ImportInvalid as exc:
        raise HTTPException(422, str(exc)) from exc
    except ContextStoreError as exc:
        raise _store_error(exc) from exc
    except ImportError as exc:
        raise HTTPException(503, "The retained native decoder is unavailable") from exc


@router.get("/original")
async def open_context_original(
    request: Request,
    store: Store,
    reader: Reader,
    matter_id: str,
    occurrence_id: str,
    version_id: str,
) -> StreamingResponse:
    """Stream the exact original attached to the retained occurrence, without copying it."""
    try:
        source = await store.get_source(matter_id, occurrence_id, version_id)
    except ContextStoreError as exc:
        raise _store_error(exc) from exc
    if source is None:
        raise HTTPException(404, "Context source not found")
    stack = AsyncExitStack()
    range_values = request.headers.getlist("range")
    byte_range = range_values[0] if len(range_values) == 1 else ",".join(range_values) or None
    try:
        response = await stack.enter_async_context(reader.open(source, byte_range=byte_range))
    except SourceReadError as exc:
        await stack.aclose()
        raise HTTPException(exc.status, str(exc), headers=exc.headers) from exc

    async def chunks():
        """Yield provider bytes and close the connection on completion or disconnect."""
        try:
            async for chunk in response.aiter_raw():
                yield chunk
        finally:
            await stack.aclose()

    headers = {
        key: response.headers[key]
        for key in ("content-length", "etag", "x-amz-version-id")
        if key in response.headers
    }
    headers["Accept-Ranges"] = "bytes"
    if response.status_code == 206:
        headers["Content-Range"] = response.headers["content-range"]
    headers["Content-Disposition"] = "attachment"
    return StreamingResponse(
        chunks(),
        media_type="application/octet-stream",
        headers=headers,
        status_code=response.status_code,
        background=BackgroundTask(stack.aclose),
    )
