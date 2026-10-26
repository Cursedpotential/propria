"""Workbench BFF routes for the mobile Imported view. Read-only: there is no write route here.

Byline: Claude Code · Sonnet · 2026-10-02

    GET /api/imported/summary                       totals for the live case
    GET /api/imported/sources                       imported files (exports), newest first
    GET /api/imported/sources/{source_id}/threads   the conversations inside one source
    GET /api/imported/threads/{thread_id}/messages  one page of a thread, chat order
    GET /api/imported/calls                         calls (working.call_log when filled, else normalized records)
    GET /api/imported/search?q=                     message search (Weaviate)
    GET /api/imported/identity                      named people a number can be merged into
    GET /api/imported/unknown-numbers?kind=         who still needs naming, most frequent first, as ONE list: numbers with no
                                                    person (no_person) and people still unconfirmed (unconfirmed)
    GET /api/imported/number-records?number=       every message and call carrying one number, with its source file and thread
    GET /api/imported/review-queue                  previews waiting for a decision (decide on the Review routes)

Always the live case (the configured live matter); there is no matter or mode parameter. The
decision on a preview stays on the existing Review routes.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query

from app.runtime.document_passage_search import router as document_search_router
from app.runtime.imported_units import router as unit_router
from app.service import ai_topic_search
from app.service import imported as service

router = APIRouter(prefix="/api/imported", tags=["imported"])
router.include_router(unit_router)
router.include_router(document_search_router)

Opaque = Annotated[str, Path(min_length=1, max_length=2048, pattern=r"^[A-Za-z0-9_-]+$")]


def _translate(error: service.ImportedError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.message)


@router.get("/summary")
async def summary_endpoint():
    try:
        return await service.summary()
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/sources")
async def sources_endpoint(
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
    format: Annotated[Literal["SMS", "Calls", "Facebook", "Other"] | None, Query()] = None,
    status: Annotated[Literal["committed", "awaiting_review", "running", "failed", "parked", "not_finished", "skipped"] | None, Query()] = None,
    owner: Annotated[Literal["recorded", "unrecorded"] | None, Query()] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
):
    """Filter the complete recorded import list before applying result pagination.
    Inputs: optional format, status, ownership and bounded filename/path query.
    Outputs: exact recorded import summaries with honest filtered totals.
    Effects: read-only; this route never invents source categories or lineage.
    """
    try:
        extras = {name: value for name, value in (("status", status), ("owner", owner), ("q", q)) if value}
        return await service.sources(limit=limit, offset=offset, fmt=format, **extras)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/sources/{source_id}/history")
async def source_history_endpoint(
    source_id: Opaque,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    """Show the selected export's retained versions and associated derived source keys.
    Inputs: existing opaque export ID and bounded pagination. Output: recorded versions.
    Effects: read-only; selection and approval stay outside this endpoint.
    """
    try:
        return await service.source_history(source_id, limit=limit, offset=offset)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/sources/{source_id}/threads")
async def threads_endpoint(
    source_id: Opaque,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
):
    try:
        return await service.source_threads(source_id, limit=limit, offset=offset)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/threads/{thread_id}/messages")
async def messages_endpoint(
    thread_id: Opaque,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    direction: Annotated[Literal["before", "after"], Query()] = "before",
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
    around: Annotated[str | None, Query(max_length=40)] = None,
):
    try:
        return await service.thread_messages(thread_id, cursor=cursor, direction=direction, limit=limit, around=around)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/calls")
async def calls_endpoint(
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
):
    try:
        return await service.calls(cursor=cursor, limit=limit)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/search")
async def search_endpoint(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=1000)] = 0,
    corpus: Annotated[Literal["all", "human"], Query()] = "all",
):
    """Search indexed conversations, optionally restricted to independent human sources.

    Inputs: keyword, page and corpus. Output: cited snippets and source links.
    Effects: bounded read-only search. Use ai-topics/search for retained AI topics;
    human scope excludes AI-derived passages before ranking and checks readback.
    """
    try:
        if corpus == "human":
            return await service.search(q, limit=limit, offset=offset, human_only=True)
        return await service.search(q, limit=limit, offset=offset)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/ai-topics/search")
async def ai_topic_search_endpoint(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    service_filter: Annotated[Literal["chatgpt", "claude", "gemini", "perplexity", "chat_memo"] | None,
                              Query(alias="service")] = None,
    source_version_id: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    cursor: Annotated[str | None, Query(max_length=4096)] = None,
):
    """Return read-only AI topic snippets and index-native source ranges.

    Inputs: keyword, optional service/version filters and bounded continuation.
    Outputs: one page or an explicit unavailable response. Effects: one Weaviate
    read, no PG body access or processing. Choose human /search for independent
    messages; this route cannot establish exact master/branch correspondence.
    """
    try:
        return await ai_topic_search.search(q, service=service_filter, source_version_id=source_version_id,
                                          limit=limit, cursor=cursor)
    except service.ImportedError as error:
        raise _translate(error) from None


# Read-only vector inspector routes. Source filters and unit history above stay.
# Grok Build · Grok 4.6 · 2026-10-22
@router.get("/ai-topics/{object_id}/inspect")
async def ai_topic_inspect_endpoint(
    object_id: Annotated[str, Path(min_length=36, max_length=36)],
    source_version_id: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    index_conversation_digest: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
):
    """Return an exact scoped index object's properties and actual numeric vectors.

    Inputs: UUID and optional source/index bindings. Output: read-only inspection.
    Effects: bounded Weaviate GET only. Choose after the user requests inspection;
    this cannot create embeddings or upgrade indexed ranges to master identities.
    """
    try:
        return await ai_topic_search.inspect_object(
            object_id,
            source_version_id=source_version_id,
            index_conversation_digest=index_conversation_digest,
        )
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/ai-topics/{object_id}/neighbors")
async def ai_topic_neighbors_endpoint(
    object_id: Annotated[str, Path(min_length=36, max_length=36)],
    vector_name: Annotated[str, Query(min_length=1, max_length=128)],
    source_version_id: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    index_conversation_digest: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
):
    """Return same-matter AI neighbors from a selected stored vector space.

    Inputs: bound object and actual vector name. Output: at most ten hits/distances.
    Effects: bounded Weaviate reads only, no provider or writes. Choose for numeric
    neighborhood navigation; this route performs no cross-format consolidation.
    """
    try:
        return await ai_topic_search.neighbors(
            object_id,
            vector_name,
            source_version_id=source_version_id,
            index_conversation_digest=index_conversation_digest,
        )
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/ai-topics/{object_id}/map")
async def ai_topic_map_endpoint(
    object_id: Annotated[str, Path(min_length=36, max_length=36)],
    vector_name: Annotated[str, Query(min_length=1, max_length=128)],
    source_version_id: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    index_conversation_digest: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
):
    """Return a bounded projected neighborhood with exact per-point source references.

    Inputs: anchor UUID, actual vector space and optional source/index bindings.
    Output: 2D PCA coordinates and at most eleven AI objects. Effects: Weaviate
    reads and local projection only; no provider/PG/canonical mutation. Choose
    for visual exploration; similarity does not consolidate source identities.
    """
    try:
        return await ai_topic_search.vector_map(object_id, vector_name, source_version_id=source_version_id,
                                                index_conversation_digest=index_conversation_digest)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/review-queue")
async def review_queue_endpoint():
    try:
        return await service.review_queue()
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/identity")
async def identity_endpoint():
    try:
        return await service.identity()
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/unknown-numbers")
async def unknown_numbers_endpoint(
    kind: Annotated[Literal["all", "no_person", "unconfirmed"], Query()] = "all",
    limit: Annotated[int, Query(ge=1, le=1000)] = 30,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
    q: Annotated[str | None, Query(max_length=40)] = None,
):
    try:
        return await service.unknown_numbers(kind=kind, limit=limit, offset=offset, q=q)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/number-records")
async def number_records_endpoint(
    number: Annotated[str, Query(min_length=7, max_length=20)],
    cursor: Annotated[str | None, Query(max_length=512)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 25,
):
    try:
        return await service.number_records(number, cursor=cursor, limit=limit)
    except service.ImportedError as error:
        raise _translate(error) from None


@router.get("/number-status")
async def number_status_endpoint(numbers: Annotated[list[str], Query(max_length=50)]):
    try:
        return await service.number_status([value[:40] for value in numbers])
    except service.ImportedError as error:
        raise _translate(error) from None
