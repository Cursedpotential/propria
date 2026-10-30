"""Expose the complete native dataset management surface within existing Intake.

Inputs: existing service authentication, actor identity and typed native requests.
Outputs: real canonical revisions or concrete failures. Effects: explicit derived
app writes and Go workflow dispatch; originals/catalog are never rewritten.
"""

import os
from contextlib import AsyncExitStack
from typing import Annotated
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from ..context.api import require_context_service, require_live_context
from ..shared_placement import _service_headers
from .models import (
    ArtifactCreate,
    ChunkCreate,
    ChunkUpdate,
    DatasetCreate,
    DatasetUpdate,
    DocumentCreate,
    DocumentUpdate,
    MetadataUpdate,
    ProcessRequest,
    RetrievalTest,
    Revision,
)
from .runtime import dataset_session
from .store import DatasetError, DatasetStore

router = APIRouter(
    prefix="/datasets", tags=["datasets"], dependencies=[Depends(require_context_service)]
)
PageLimit = Annotated[int, Query(ge=1, le=200)]
Cursor = Annotated[str | None, Query(max_length=4096)]


def subject(request: Request) -> str:
    """Read the authenticated subject propagated by the trusted BFF.

    Inputs: service-authenticated request. Outputs: exact subject. Effects:
    none; missing identity is rejected before connecting to private datasets.
    """
    value = request.headers.get("X-Propria-Subject") or request.headers.get("X-authentik-uid", "")
    if not value.strip() or len(value) > 512:
        raise HTTPException(401, "Authenticated dataset subject is required")
    return value


async def repository(request: Request):
    """Provide one actual actor-scoped repository, with explicit test injection only.

    Inputs: request and trusted application bindings. Outputs: connected store.
    Effects: hosted connection; storage faults become errors, never empty success.
    """
    actor = subject(request)
    matter = request.headers.get("X-Propria-Matter-Id", "")
    if not matter.strip() or len(matter) > 512:
        raise HTTPException(403, "Server-approved dataset matter is required")
    factory = getattr(request.app.state, "dataset_session_factory", None) or dataset_session
    try:
        async with factory(actor, matter) as store:
            if not isinstance(store, DatasetStore):
                raise DatasetError("Invalid dataset repository binding", 503)
            yield store
    except DatasetError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, "Hosted dataset storage is unavailable") from exc


Store = Annotated[DatasetStore, Depends(repository)]


@router.get("/capabilities")
async def capabilities(request: Request):
    """Describe actual native operations and explicit provider prerequisites.

    Inputs: authenticated request. Outputs: operation/parser declarations.
    Effects: environment read only; availability never claims processing occurred.
    """
    subject(request)
    workflow = bool(os.getenv("PROFFER_PLACEMENT_URL", "").strip())
    embeddings = bool(os.getenv("NIM_EMBED_MODEL", "").strip())
    return {
        "contract": "datasets-v1",
        "operations": [
            {"operation": name, "available": True}
            for name in (
                "datasets",
                "documents",
                "chunks",
                "metadata",
                "keyword_retrieval",
                "artifacts",
                "logs",
            )
        ]
        + [
            {
                "operation": "processing",
                "available": workflow,
                "reason": None
                if workflow
                else "Existing Go dataset workflow endpoint is not configured",
            },
            {
                "operation": "vector_retrieval",
                "available": embeddings,
                "reason": None if embeddings else "Existing NIM embedding model is not configured",
            },
            {
                "operation": "compilation",
                "available": workflow,
                "reason": None
                if workflow
                else "Existing dataset workflow service is not configured",
            },
        ],
        "parsers": [
            {"id": key}
            for key in (
                "plain_text",
                "markdown",
                "pdf",
                "docx",
                "chatgpt-official-json",
                "claude-ai-json",
                "gemini-json",
                "claude-code-jsonl",
                "smsbackuprestore-xml",
            )
        ],
        "storage": {"namespace": "intake", "database": "workspaces", "canonical": "surrealfs"},
        "retrieval_modes": [
            {"id": "keyword", "available": True},
            {"id": "vector", "available": embeddings},
            {"id": "hybrid", "available": embeddings},
        ],
        "compilation_templates": ["wiki", "tree", "graph", "mindmap", "timeline"],
        "chunkers": [
            {
                "id": "chonkie",
                "implementation": "RecursiveChunker",
                "settings": {"chunk_size": "64..12000 Unicode characters"},
            }
        ],
    }


@router.get("")
async def list_datasets(store: Store, cursor: Cursor = None, limit: PageLimit = 50):
    """List explicitly created fresh datasets; input cursor/limit, output page, read-only.

    Legacy catalogs and historical processing rows are never consulted.
    """
    return await store.list_datasets(cursor, limit)


@router.post("", status_code=201)
async def create_dataset(body: DatasetCreate, request: Request, store: Store):
    """Create an empty native dataset; input labels/config, output persisted revision.

    Effects: explicit SurrealFS derived write; choose before adding original members.
    """
    require_live_context(request)
    return await store.create(body)


@router.get("/{dataset_id}")
async def get_dataset(dataset_id: str, store: Store):
    """Read settings/counts for one exact dataset; input ID, output summary, read-only.

    Missing dataset and storage failure remain distinct concrete errors.
    """
    return await store.get(dataset_id)


@router.patch("/{dataset_id}")
async def update_dataset(dataset_id: str, body: DatasetUpdate, request: Request, store: Store):
    """Update dataset configuration with CAS; input patch/revision, output saved dataset.

    Effects: derived revision only; configuration does not dispatch processing.
    """
    require_live_context(request)
    return await store.update(dataset_id, body)


@router.delete("/{dataset_id}")
async def delete_dataset(
    dataset_id: str, request: Request, store: Store, expected_revision: int = Query(ge=1)
):
    """Remove a dataset from active use; input revision, output recoverable tombstone.

    Effects: derived app revision only; originals and source catalog remain intact.
    """
    require_live_context(request)
    return await store.delete(dataset_id, expected_revision)


@router.get("/{dataset_id}/documents")
async def list_documents(
    dataset_id: str, store: Store, cursor: Cursor = None, limit: PageLimit = 50
):
    """Page explicit dataset documents; input exact selection, output lossless members.

    Effects: reads only; no implicit imports from original/catalog search.
    """
    return await store.page(dataset_id, "documents", cursor=cursor, limit=limit)


@router.post("/{dataset_id}/documents", status_code=201)
async def add_document(dataset_id: str, body: DocumentCreate, request: Request, store: Store):
    """Attach one exact original version; input source pin, output registered document.

    Effects: membership write only; choose processing separately after registration.
    """
    require_live_context(request)
    from ..investigation.context_reader import canonical_selection
    source = body.source
    if source.matter_id != store.matter_id:
        raise HTTPException(403, "Document source differs from the server-approved matter")
    async with canonical_selection(subject(request), store.matter_id, source.unit_id,
                                   source.occurrence_id, source.version_id) as (_, canonical_source, _, _):
        if canonical_source.model_dump(mode="json") != source.model_dump(mode="json"):
            raise HTTPException(409, "Dataset membership must retain the canonical Intake source unchanged")
    return await store.add_document(dataset_id, body)


@router.get("/{dataset_id}/documents/{document_id}")
async def get_document(dataset_id: str, document_id: str, store: Store):
    """Read one dataset member and its immutable source pin; no source-byte side effect.

    Inputs: dataset/member IDs. Output: document and dataset revision.
    """
    value = await store._load(dataset_id)
    return {
        "dataset_revision": value["revision"],
        "document": store._row(value, "documents", document_id),
    }


@router.patch("/{dataset_id}/documents/{document_id}")
async def update_document(
    dataset_id: str, document_id: str, body: DocumentUpdate, request: Request, store: Store
):
    """Rename, enable or configure a member; input revision/patch, output saved document.

    Effects: derived options/metadata only; immutable source pins cannot be patched.
    """
    require_live_context(request)
    return await store.update_document(dataset_id, document_id, body)


@router.get("/{dataset_id}/documents/{document_id}/original")
async def original_document(dataset_id: str, document_id: str, request: Request, store: Store):
    """Stream the exact registered original through the existing version-pinned reader.

    Inputs: dataset/member IDs and optional byte Range. Outputs: provider bytes
    and verified range headers. Effects: signed read only; credentials never leave
    the server and parsing is not required to reopen the original.
    """
    from ..context.models import SourceVersion
    from ..context.sources import PinnedSourceReader, SourceReadError

    value = await store._load(dataset_id)
    row = store._row(value, "documents", document_id)
    source = SourceVersion.model_validate(row["source"])
    stack = AsyncExitStack()
    client = await stack.enter_async_context(httpx.AsyncClient(timeout=60))
    reader = PinnedSourceReader.configured(client)
    ranges = request.headers.getlist("range")
    byte_range = ranges[0] if len(ranges) == 1 else ",".join(ranges) or None
    try:
        response = await stack.enter_async_context(reader.open(source, byte_range=byte_range))
    except SourceReadError as exc:
        await stack.aclose()
        raise HTTPException(exc.status, str(exc), headers=exc.headers) from None

    async def chunks():
        """Yield verified provider bytes and close connections on completion/disconnect.

        Inputs: already pinned provider response. Outputs: raw byte windows.
        Effects: transport read/close only; no source or derivative writes.
        """
        try:
            async for chunk in response.aiter_raw():
                yield chunk
        finally:
            await stack.aclose()

    headers = {
        key: response.headers[key]
        for key in ("content-length", "etag", "x-amz-version-id", "content-range")
        if key in response.headers
    }
    headers.update(
        {
            "Accept-Ranges": "bytes",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["name"], safe=""),
        }
    )
    media_type = source.metadata.get("media_type", "application/octet-stream")
    if not isinstance(media_type, str) or "\r" in media_type or "\n" in media_type:
        media_type = "application/octet-stream"
    return StreamingResponse(
        chunks(), status_code=response.status_code, headers=headers, media_type=media_type
    )


@router.delete("/{dataset_id}/documents/{document_id}")
async def delete_document(
    dataset_id: str,
    document_id: str,
    request: Request,
    store: Store,
    expected_revision: int = Query(ge=1),
):
    """Remove document membership and derived results; original storage is untouched.

    Inputs: selected IDs/revision. Output: saved removal receipt. Effects: tombstones.
    """
    require_live_context(request)
    return await store.delete_document(dataset_id, document_id, expected_revision)


@router.get("/{dataset_id}/chunks")
async def list_chunks(
    dataset_id: str,
    store: Store,
    cursor: Cursor = None,
    limit: PageLimit = 50,
    document_id: str | None = None,
):
    """Page generation/source-pinned chunks; input selection/cursor, output complete rows.

    Effects: reads only; choose document_id for exact document filtering.
    """
    return await store.page(
        dataset_id, "chunks", cursor=cursor, limit=limit, document_id=document_id
    )


@router.post("/{dataset_id}/chunks", status_code=201)
async def add_chunk(dataset_id: str, body: ChunkCreate, request: Request, store: Store):
    """Add a manually supplied derived chunk with explicit generation/source locator.

    Inputs: chunk/revision. Output: saved chunk. Effects: derived revision only.
    """
    require_live_context(request)
    return await store.add_chunk(dataset_id, body)


@router.get("/{dataset_id}/chunks/{chunk_id}")
async def read_chunk(
    dataset_id: str,
    chunk_id: str,
    store: Store,
    generation_id: str | None = None,
    revision: int | None = Query(default=None, ge=1),
):
    """Open an exact chunk from a retrieval result without an unbounded page walk.

    Inputs: dataset/chunk and optional generation/revision. Outputs: complete
    stored chunk. Effects: reads only; stale edited hits fail instead of opening
    different text at the same source location.
    """
    value = await store._load(dataset_id)
    row = store._row(value, "chunks", chunk_id)
    store._row(value, "documents", row["document_id"])
    if generation_id is not None and generation_id != row["generation_id"]:
        raise DatasetError("Chunk generation differs from this retrieval result")
    if revision is not None and revision != row["revision"]:
        raise DatasetError("Chunk revision differs from this retrieval result")
    return row


@router.patch("/{dataset_id}/chunks/{chunk_id}")
async def update_chunk(
    dataset_id: str, chunk_id: str, body: ChunkUpdate, request: Request, store: Store
):
    """Revise or enable one chunk; input exact generation/revision, output saved chunk.

    Effects: new recoverable derived version; originals and prior revisions persist.
    """
    require_live_context(request)
    return await store.update_chunk(dataset_id, chunk_id, body)


@router.delete("/{dataset_id}/chunks/{chunk_id}")
async def delete_chunk(
    dataset_id: str,
    chunk_id: str,
    request: Request,
    store: Store,
    generation_id: str,
    expected_revision: int = Query(ge=1),
):
    """Remove one exact generated chunk from retrieval without touching original bytes.

    Inputs: generation and dataset revision. Output: tombstone. Effects: derived write.
    """
    require_live_context(request)
    return await store.delete_chunk(dataset_id, chunk_id, expected_revision, generation_id)


@router.get("/{dataset_id}/metadata")
async def read_metadata(dataset_id: str, store: Store):
    """Read metadata field definitions and document values; input dataset, output schema.

    Effects: reads only; native original metadata remains independently preserved.
    """
    return await store.metadata(dataset_id)


@router.put("/{dataset_id}/metadata")
async def update_metadata(dataset_id: str, body: MetadataUpdate, request: Request, store: Store):
    """Replace the typed metadata schema after validating all retained document values.

    Inputs: fields/revision. Output: saved schema/values. Effects: derived revision.
    """
    require_live_context(request)
    return await store.update_metadata(dataset_id, body)


@router.post("/{dataset_id}/retrieval")
async def test_retrieval(dataset_id: str, body: RetrievalTest, store: Store):
    """Test retrieval against enabled chunks belonging only to this dataset revision.

    Inputs: query/scope/mode. Output: scored hits and exact pins. Effects: reads only.
    """
    return await store.retrieve(dataset_id, body)


@router.get("/{dataset_id}/artifacts")
async def list_artifacts(
    dataset_id: str,
    store: Store,
    cursor: Cursor = None,
    limit: PageLimit = 50,
    document_id: str | None = None,
):
    """Page source-pinned artifact descriptors; input selection, output bounded records.

    Effects: reads only; select an artifact for its actual canonical content.
    """
    return await store.page(
        dataset_id, "artifacts", cursor=cursor, limit=limit, document_id=document_id
    )


@router.post("/{dataset_id}/artifacts", status_code=201)
async def create_artifact(dataset_id: str, body: ArtifactCreate, request: Request, store: Store):
    """Publish an actual source-pinned artifact; input bounded content, output saved record.

    Effects: canonical SurrealFS revision; no duplicate derivative storage or external URLs.
    """
    require_live_context(request)
    return await store.add_artifact(dataset_id, body)


@router.get("/{dataset_id}/artifacts/{artifact_id}")
async def read_artifact(dataset_id: str, artifact_id: str, store: Store):
    """Read actual stored artifact content and verify its digest; input IDs, read-only.

    Output includes exact source pins; unavailable content never becomes empty success.
    """
    return await store.artifact(dataset_id, artifact_id)


@router.get("/{dataset_id}/logs")
async def read_logs(dataset_id: str, store: Store, cursor: Cursor = None, limit: PageLimit = 50):
    """Page the bounded actual operation journal; input revision cursor, output log rows.

    Effects: reads only; older dataset revisions retain earlier operation records.
    """
    return await store.page(dataset_id, "logs", cursor=cursor, limit=limit)


async def engine(request: Request, method: str, path: str, body: dict | None = None) -> dict:
    """Relay one named operation to the existing Go dataset workflow service.

    Inputs: trusted request actor and server-selected endpoint/body. Outputs:
    actual engine response. Effects: bounded HTTP; never processes source inline.
    """
    base = os.getenv("PROFFER_PLACEMENT_URL", "").strip()
    if not base:
        raise DatasetError("Existing Go dataset workflow service is not configured", 503)
    headers = _service_headers(os.getenv("PROFFER_PLACEMENT_SERVICE_TOKEN_FILE", ""))
    headers.update(
        {
            "X-authentik-uid": subject(request),
            "X-authentik-username": request.headers.get("X-authentik-username") or subject(request),
            "Idempotency-Key": request.headers.get("Idempotency-Key", ""),
        }
    )
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(
                method,
                base.rstrip("/") + "/reference-import/datasets/workflows" + path,
                headers=headers,
                **({"json": body} if body is not None else {}),
            )
        value = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise DatasetError("Dataset workflow service is unavailable", 503) from exc
    if response.status_code >= 400:
        raise DatasetError(
            str(value.get("detail", value))
            if isinstance(value, dict)
            else "Dataset workflow failed",
            response.status_code,
        )
    if not isinstance(value, dict):
        raise DatasetError("Dataset workflow returned an invalid response", 502)
    return value


@router.post("/{dataset_id}/documents/{document_id}/process", status_code=202)
async def process_document(
    dataset_id: str, document_id: str, body: ProcessRequest, request: Request, store: Store
):
    """Start the Go-owned parse/chunk/publish workflow for one exact dataset member.

    Inputs: dataset revision, operation and idempotency key. Output: real workflow/run.
    Effects: workflow start only; each processing stage runs as a server Activity.
    """
    require_live_context(request)
    value = await store._load(dataset_id)
    if value["revision"] != body.expected_revision:
        raise DatasetError("Dataset changed; reload before processing")
    row = store._row(value, "documents", document_id)
    if not row["enabled"]:
        raise DatasetError("Enable this document before processing")
    if body.operation not in {"parse", "chunk", "compile"}:
        raise DatasetError("This independent operation has no registered dataset workflow", 503)
    if not request.headers.get("Idempotency-Key"):
        raise DatasetError("An idempotency key is required for processing", 422)
    pin = row["source"]
    result = await engine(
        request,
        "POST",
        "",
        {
            "contract_version": "datasets-v1",
            "operation": "compile" if body.operation == "compile" else "process",
            "dataset_id": dataset_id,
            "document_id": document_id,
            "source_ref": pin["source_ref"],
            "provider_version_id": pin.get("provider_version_id") or "",
            "matter_id": pin["matter_id"],
            "expected_revision": value["revision"],
        },
    )
    if not result.get("workflow_id") or not result.get("run_id"):
        raise DatasetError("Dataset workflow service returned no execution IDs", 502)
    return result | {"status": "started_or_existing"}


@router.post("/{dataset_id}/compile", status_code=202)
async def compile_dataset(dataset_id: str, body: Revision, request: Request, store: Store):
    """Start source-backed compilation over the dataset's enabled published generations.

    Inputs: current dataset revision and idempotency key. Outputs: real workflow/run
    IDs. Effects: existing Go workflow dispatch only; no reparse, paid provider,
    source mutation or invented event time is performed by this request handler.
    """
    require_live_context(request)
    value = await store._load(dataset_id)
    if value["revision"] != body.expected_revision:
        raise DatasetError("Dataset changed; reload before compilation")
    if not request.headers.get("Idempotency-Key"):
        raise DatasetError("An idempotency key is required for compilation", 422)
    return await engine(
        request,
        "POST",
        "",
        {
            "contract_version": "datasets-v1",
            "operation": "compile",
            "dataset_id": dataset_id,
            "document_id": "",
            "source_ref": "",
            "provider_version_id": "",
            "matter_id": store.matter_id,
            "expected_revision": value["revision"],
        },
    )


@router.get("/{dataset_id}/compilations/{workflow_id}")
async def compilation_status(dataset_id: str, workflow_id: str, request: Request, store: Store):
    """Read actual dataset compilation workflow status with exact dataset authorization.

    Inputs: dataset and returned workflow ID. Outputs: real Temporal progress.
    Effects: engine GET only; mismatched dataset/operation status is rejected.
    """
    await store.get(dataset_id)
    result = await engine(
        request,
        "GET",
        "/" + quote(workflow_id, safe="") + "?matter_id=" + quote(store.matter_id, safe=""),
    )
    if result.get("dataset_id") != dataset_id or result.get("operation") != "compile":
        raise DatasetError("Compilation workflow does not belong to this dataset", 403)
    return result


@router.get("/{dataset_id}/documents/{document_id}/processing")
async def processing_status(
    dataset_id: str,
    document_id: str,
    request: Request,
    store: Store,
    workflow_id: str | None = None,
):
    """Read the actual Go/Temporal run for a dataset member, without inference.

    Inputs: dataset/document and optional returned workflow ID. Output: execution
    status. Effects: authenticated engine GET only; original processing is not rerun.
    """
    value = await store._load(dataset_id)
    row = store._row(value, "documents", document_id)
    selected = row.get("active_run") or row.get("last_run")
    if workflow_id and selected and workflow_id != selected:
        raise DatasetError("Requested workflow differs from this document's stored run")
    selected = selected or workflow_id
    if not selected:
        return {
            "status": "not_run",
            "document_id": document_id,
            "dataset_revision": value["revision"],
        }
    result = await engine(
        request,
        "GET",
        "/" + quote(selected, safe="") + "?matter_id=" + quote(row["source"]["matter_id"], safe=""),
    )
    if result.get("dataset_id") != dataset_id or result.get("document_id") != document_id:
        raise DatasetError("Processing workflow does not belong to this dataset document", 403)
    return result


@router.post("/{dataset_id}/documents/{document_id}/cancel", status_code=202)
async def cancel_processing(
    dataset_id: str,
    document_id: str,
    body: Revision,
    request: Request,
    store: Store,
    workflow_id: str | None = None,
):
    """Request native Temporal cancellation for the member's stored processing run.

    Inputs: dataset revision and selected workflow. Output: actual cancellation
    acknowledgment. Effects: engine cancel; cleanup Activity records final state.
    """
    require_live_context(request)
    value = await store._load(dataset_id)
    if value["revision"] != body.expected_revision:
        raise DatasetError("Dataset changed; reload before cancellation")
    row = store._row(value, "documents", document_id)
    selected = row.get("active_run")
    if workflow_id and selected and selected != workflow_id:
        raise DatasetError("Cancellation selection differs from this document's active run")
    selected = selected or workflow_id
    if not selected:
        raise DatasetError("This document has no active processing run")
    progress = await engine(
        request,
        "GET",
        "/" + quote(selected, safe="") + "?matter_id=" + quote(row["source"]["matter_id"], safe=""),
    )
    if progress.get("dataset_id") != dataset_id or progress.get("document_id") != document_id:
        raise DatasetError("Cancellation workflow does not belong to this dataset document", 403)
    return await engine(
        request,
        "POST",
        "/" + quote(selected, safe="") + "/cancel",
        {"matter_id": row["source"]["matter_id"]},
    )
