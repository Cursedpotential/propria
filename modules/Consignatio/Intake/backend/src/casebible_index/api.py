from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from .catalog_source import catalog_dsn
from .chunk_search import (
    ChunkHit,
    ChunkSearchError,
    ChunkSearchRequest,
    ChunkSearchResponse,
    search_chunks,
)
from .config import Settings
from .filesystem_search import (
    FilesystemSearchError,
    FilesystemSearchRequest,
    FilesystemSearchResponse,
    WeaviateFilesystemSearcher,
    WeaviateSearchConfig,
)
from .image_search import ImageSearchError
from .image_search_api import ImageSearchRequest, ImageSearchResponse, search_images
from .intake_selection import IntakeSelectionPreviewRequest, intake_selection_preview
from .investigation.container_api import router as container_router
from .investigation.synapse_activity import prepare_schemas
from .ledger import last_commit, read_stage_receipts
from .message_search import (
    MessageSearchError,
    MessageSearchRequest,
    MessageSearchResponse,
    parse_collections,
    search_messages,
    search_messages_pg,
)
from .models import LakeQueryRequest, SearchRequest, SearchResponse
from .nim import NimClient, NimError
from .pg_search import CHUNKS as PG_CHUNKS
from .pg_search import PgSearchError, search_chunks_pg
from .projections.runtime import connect_graph
from .projections.surreal import (
    GraphOccurrenceProjectionError,
    GraphRecordRef,
)
from .run_status import latest_run_status
from .search import (
    DuckDbQueryError,
    SemanticSearcher,
    list_documents,
    lookup_document,
    run_lake_query,
)
from .secrets import get_secret
from .shared_placement import router as placement_router
from .snapshots import newest_snapshot
from .surrealfs_api import router as workspace_router
from .surrealfs_webdav import router as filesystem_browser_router


class GraphOccurrenceResolveRequest(BaseModel):
    """Identify an Intake occurrence from exact indexed source identity.

    Inputs: required source and document IDs plus an optional exact version ID.
    Output: validated request values. Side effects: none. Pick this contract when resolving a
    search result to graph records; omitting version intentionally allows multiple versions.
    """

    source_id: str = Field(min_length=1, max_length=255)
    document_id: str = Field(min_length=1, max_length=255)
    version_id: str | None = Field(default=None, min_length=1, max_length=255)

    @field_validator("source_id", "document_id", "version_id")
    @classmethod
    def identity_has_non_whitespace(cls, value: str | None) -> str | None:
        """Reject blank identity fields while preserving their exact indexed values.

        Inputs: a source, document, or optional version ID. Output: the unchanged value.
        Side effects: none. Pick this validation over trimming IDs that must match source data.
        """
        if value is not None and not value.strip():
            raise ValueError("Identity values must contain non-whitespace text")
        return value


class GraphOccurrenceReference(BaseModel):
    """Carry a typed occurrence ID and its immutable projection provenance.

    Inputs: one validated graph match. Output: safe identity and completion fields only.
    Side effects: none. Pick this model for graph resolution responses instead of exposing a
    stored record or source body.
    """

    table: Literal["occurrence"]
    key: str
    record_id: str
    snapshot_id: str
    snapshot_key: str
    manifest_sha256: str
    version_id: str | None
    completion_run_id: str
    completion_tool_version: str | None


class GraphOccurrenceResolveResponse(BaseModel):
    """Report every bounded exact-identity match without selecting a latest snapshot.

    Inputs: echoed request identity, validated match references, and ambiguity/overflow flags.
    Output: a bounded response suitable for a caller to choose among exact versions.
    Side effects: none. Pick this over neighborhood output when resolving a filesystem hit.
    """

    source_id: str
    document_id: str
    version_id: str | None
    matches: list[GraphOccurrenceReference]
    ambiguous: bool
    overflow: bool


log = logging.getLogger(__name__)


async def _chunks_search_postgres(
    config: Settings, dsn: str, request: ChunkSearchRequest
) -> ChunkSearchResponse:
    """Serve /chunks/search from Postgres: keyword lists, plus the vector list in hybrid mode.

    Inputs: settings, catalog DSN, the validated request (hybrid needs slot text_nim, the only
    vectors stored in Postgres; ``record_kind`` filters on the chunk kind). Output:
    ChunkSearchResponse whose ``collection`` names the Postgres table. Side effects: one query
    embedding (hybrid) and one read-only query.
    """
    vector = None
    if request.mode == "hybrid":
        if request.slot != "text_nim":
            raise ValueError("Only the text_nim slot is stored in Postgres; use mode=keyword")
        api_key = get_secret("NVIDIA_API_KEY")
        if not api_key:
            raise ValueError("NVIDIA_API_KEY is not configured")
        async with NimClient(
            api_key=api_key,
            base_url=config.nim_base_url,
            embed_model=config.embed_model,
            summary_model=config.summary_model,
            dimensions=config.embed_dimensions,
            timeout_seconds=config.timeout_seconds,
            max_retries=config.max_retries,
            max_concurrency=config.max_concurrency,
        ) as client:
            vector = await client.embed_query(request.query)
    kind = {"conversation_chunk": "conversation", "document_chunk": "document"}.get(
        request.record_kind or ""
    )
    hits = await asyncio.to_thread(
        search_chunks_pg,
        dsn,
        request.query,
        vector,
        limit=request.limit,
        path_prefix=request.path_prefix,
        chunk_kind=kind,
    )
    return ChunkSearchResponse(
        query=request.query,
        collection=PG_CHUNKS,
        slot="text_nim" if vector is not None else None,
        hits=[
            ChunkHit(
                object_id=str(hit.row["chunk_id"]),
                score=hit.score,
                text=str(hit.row.get("text") or ""),
                record_kind=str(hit.row.get("chunk_kind") or ""),
                vault_key=str(hit.row.get("vault_key") or ""),
                catalog_path=str(hit.row.get("relative_path") or ""),
                filename=str(hit.row.get("filename") or ""),
                document_id=str(hit.row.get("document_id") or ""),
                content_hash=str(hit.row.get("content_hash") or ""),
                chunk_index=int(hit.row.get("chunk_ordinal") or 0),
                resolution=str(hit.row.get("resolution") or ""),
                source_id=str(hit.row.get("source_id") or ""),
                version_id=str(hit.row.get("version_id") or ""),
                sha1=str(hit.row.get("sha1") or ""),
                char_start=hit.row.get("char_start"),
                char_end=hit.row.get("char_end"),
            )
            for hit in hits
        ],
    )


@asynccontextmanager
async def _lifespan(_: FastAPI):
    """Run the one-time schema DDL at startup; a database that is down does not stop the app."""
    try:
        await prepare_schemas()
    except Exception as exc:
        log.error(
            "Schema DDL did not run at startup (%s: %s). Fix the PROPRIA_WORKSPACE_* settings or "
            "the database; the next request retries it.",
            type(exc).__name__,
            exc,
        )
    yield


def create_api(settings: Settings | None = None) -> FastAPI:
    """Build the Intake API; lake settings are checked by the routes that use them, not here."""
    api = FastAPI(
        title="Case Bible Text Index",
        version="0.1.0",
        description="Review-only semantic search over derived Parquet artifacts.",
        lifespan=_lifespan,
    )
    lake_cache: list[Settings] = []

    def lake() -> Settings:
        """Return the validated legacy lake settings, or answer 503 naming the bad setting.

        Inputs: environment (or the settings given to create_api). Output: Settings. Effects:
        one validation on first use. Only the legacy lake routes call it, so a bad lake value
        never stops /context/*.
        """
        if not lake_cache:
            try:
                resolved = (settings or Settings.from_env()).resolved()
                resolved.validate(require_source=False)
            except (ValueError, OSError) as exc:
                raise HTTPException(
                    status_code=503, detail=f"Lake settings are invalid: {exc}"
                ) from exc
            lake_cache.append(resolved)
        return lake_cache[0]

    api.include_router(placement_router)
    # /workspaces stays until the Workbench unit_workspace relay (PROPRIA_WORKSPACE_URL) moves.
    api.include_router(workspace_router)
    # /surrealfs-dav stays until the Unity trial (unity-message-phase0) moves to the Platform API;
    # OpenList already reads it there.
    api.include_router(filesystem_browser_router)
    # /context/containers stays until C8 retires the old marks.
    api.include_router(container_router)
    # One Probata backend (CP step 3c, 2026-11-05): context, reader, unit-catalog, Synapse,
    # DuckDB, package processing, the SBV sink and attachments are served by the Probata Platform
    # API (server/intake/mount.py), which imports these same routers; every caller points there.

    @api.post("/intake/selection/preview")
    def preview_intake_selection(request: IntakeSelectionPreviewRequest) -> dict:
        """Review explicit external search hits; never dispatch processing or placement."""
        return intake_selection_preview(request)

    @api.get("/health")
    def health() -> dict[str, object]:
        """Report liveness; invalid lake settings are reported here, they do not fail the probe."""
        try:
            config = lake()
        except HTTPException as exc:
            return {"status": "lake_settings_invalid", "error": exc.detail}
        snapshot = newest_snapshot(config.output_dir)
        return {
            "status": "ok" if snapshot else "not_indexed",
            "snapshot": str(snapshot) if snapshot else None,
            "source_bytes_mutable": False,
            "authority": "derived review projection",
        }

    @api.get("/documents")
    def documents(limit: int = 100) -> list[dict[str, object]]:
        config = lake()
        return list_documents(config, limit=min(max(limit, 1), 1000))

    # Byline: Claude Code · Sonnet 5 · 2026-09-14 -- native metadata panel backing
    # endpoint: real catalog/fingerprint row for one selected file, never a guess.
    @api.get("/filesystem/lookup")
    def filesystem_lookup(path: str) -> dict[str, object]:
        config = lake()
        if not path or len(path) > 4096:
            raise HTTPException(status_code=422, detail="Invalid path")
        try:
            return lookup_document(config, path)
        except (OSError, ValueError):
            raise HTTPException(status_code=503, detail="Lookup unavailable") from None

    # Byline: Claude Code · Sonnet 5 · 2026-09-14 -- DuckDB SQL method for the
    # search surface, bounded to this backend's own `documents`/`chunks` views.
    @api.post("/filesystem/duckdb")
    def filesystem_duckdb(request: LakeQueryRequest) -> dict[str, object]:
        config = lake()
        try:
            return run_lake_query(config, request.sql, limit=request.limit)
        except DuckDbQueryError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @api.get("/filesystem/graph/status")
    async def graph_status() -> dict:
        try:
            async with await connect_graph() as graph:
                version = await graph.verify_health_and_schema()
                return {"status": "ready", "version": version}
        except Exception:
            raise HTTPException(status_code=503, detail="Intake graph unavailable") from None

    @api.get("/filesystem/graph/neighbors/{table}/{key}")
    async def graph_neighbors(table: str, key: str, edge_limit: int = 50) -> dict:
        root = GraphRecordRef(table, key)
        try:
            root.validate()
            if not 1 <= edge_limit <= 100:
                raise ValueError("Invalid edge limit")
        except ValueError:
            raise HTTPException(
                status_code=422, detail="Invalid graph reference or limit"
            ) from None
        try:
            async with await connect_graph() as graph:
                result = await graph.graph_neighborhood(root, edge_limit=edge_limit)
                # SDK RecordIDs are explicitly serialized, not exposed as Python internals.
                from fastapi.encoders import jsonable_encoder
                from surrealdb import RecordID

                return jsonable_encoder(
                    {"root": result.root, "edges": result.edges},
                    custom_encoder={RecordID: str},
                )
        except Exception:
            raise HTTPException(status_code=503, detail="Intake graph unavailable") from None

    @api.post(
        "/filesystem/graph/resolve",
        response_model=GraphOccurrenceResolveResponse,
    )
    async def graph_resolve_occurrences(
        request: GraphOccurrenceResolveRequest,
    ) -> GraphOccurrenceResolveResponse:
        """Resolve source/document identity to completed filesystem occurrence references.

        Inputs: exact source and document IDs, optionally constrained to one version.
        Output: bounded typed IDs and snapshot provenance, with ambiguity/overflow flags.
        Side effects: read-only Intake graph queries. Pick this before `/neighbors` when a
        search result has identity metadata but no Surreal record key; it never returns bodies.
        """
        try:
            async with await connect_graph() as graph:
                resolution = await graph.resolve_occurrences(
                    request.source_id,
                    request.document_id,
                    version_id=request.version_id,
                )
            return GraphOccurrenceResolveResponse(
                source_id=request.source_id,
                document_id=request.document_id,
                version_id=request.version_id,
                matches=[
                    GraphOccurrenceReference(
                        table="occurrence",
                        key=match.occurrence_key,
                        record_id=match.occurrence_id,
                        snapshot_id=match.snapshot_id,
                        snapshot_key=match.snapshot_key,
                        manifest_sha256=match.manifest_sha256,
                        version_id=match.version_id,
                        completion_run_id=match.completion_run_id,
                        completion_tool_version=match.completion_tool_version,
                    )
                    for match in resolution.matches
                ],
                ambiguous=resolution.ambiguous,
                overflow=resolution.overflow,
            )
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid graph identity request") from None
        except GraphOccurrenceProjectionError:
            raise HTTPException(
                status_code=503,
                detail="Intake graph projection is incomplete or inconsistent",
            ) from None
        except Exception:
            raise HTTPException(status_code=503, detail="Intake graph unavailable") from None

    @api.get("/filesystem/graph/projections/{snapshot_key}")
    async def graph_projection(snapshot_key: str) -> dict:
        try:
            if len(snapshot_key) > 255:
                raise ValueError("Invalid snapshot key")
            async with await connect_graph() as graph:
                result = await graph.projection_summary(snapshot_key)
                from fastapi.encoders import jsonable_encoder
                from surrealdb import RecordID

                return jsonable_encoder(result, custom_encoder={RecordID: str})
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid projection key") from None
        except Exception:
            raise HTTPException(status_code=503, detail="Intake graph unavailable") from None

    @api.get("/filesystem/status")
    def filesystem_status() -> dict:
        config = lake()
        try:
            return latest_run_status(config.output_dir)
        except (OSError, ValueError):
            raise HTTPException(
                status_code=503, detail="Filesystem run status unavailable"
            ) from None

    @api.post("/filesystem/search", response_model=FilesystemSearchResponse)
    async def filesystem_search(request: FilesystemSearchRequest) -> FilesystemSearchResponse:
        """Search indexed filesystem objects without scanning or mutating source paths.

        Inputs: a query, keyword/hybrid/vector mode, and an optional caller-supplied vector.
        Output: bounded source-preserving Weaviate hits. Side effects: read-only index requests;
        hybrid may embed through the existing NIM client. Pick vector mode to use an embedding
        already generated by the caller without starting an embedding provider here.
        """
        config = lake()
        try:
            search_config = WeaviateSearchConfig(
                url=os.getenv("INTAKE_WEAVIATE_URL", ""),
                collection=os.getenv("INTAKE_WEAVIATE_COLLECTION", ""),
                target_vector=os.getenv("INTAKE_WEAVIATE_TEXT_VECTOR", ""),
                dimensions=config.embed_dimensions,
                api_key=get_secret("INTAKE_WEAVIATE_API_KEY") or "",
            )
            searcher = WeaviateFilesystemSearcher(search_config)
            vector = request.vector if request.mode == "vector" else None
            if request.mode == "hybrid":
                # Defaults to the configured NIM model, as the indexer does; an explicit
                # mismatch is still refused (Claude Code · Opus 5 · 2026-09-22).
                if os.getenv("INTAKE_WEAVIATE_EMBED_MODEL", config.embed_model) != (
                    config.embed_model
                ):
                    raise ValueError(
                        "Filesystem collection embedding model is not configured to match NIM"
                    )
                api_key = get_secret("NVIDIA_API_KEY")
                if not api_key:
                    raise ValueError("NVIDIA_API_KEY is not configured")
                async with NimClient(
                    api_key=api_key,
                    base_url=config.nim_base_url,
                    embed_model=config.embed_model,
                    summary_model=config.summary_model,
                    dimensions=config.embed_dimensions,
                    timeout_seconds=config.timeout_seconds,
                    max_retries=config.max_retries,
                    max_concurrency=config.max_concurrency,
                ) as client:
                    vector = await client.embed_query(request.query)
            response = await searcher.search(request, vector=vector)
            return await _with_image_lane(request, response)
        except (FilesystemSearchError, ImageSearchError, NimError, ValueError) as exc:
            raise HTTPException(
                status_code=503,
                detail="Filesystem search unavailable; verify service and embedding configuration",
            ) from exc

    async def _with_image_lane(
        request: FilesystemSearchRequest, response: FilesystemSearchResponse
    ) -> FilesystemSearchResponse:
        """Add image hits using the same enabled vector slots as the image search route.

        Inputs: filesystem query and existing results. Output: results with image hits.
        Side effects: image search requests only. Pick this to compose the two search surfaces.
        """
        if request.mode == "vector":
            return response
        image_url = os.getenv("INTAKE_IMAGES_WEAVIATE_URL", "")
        if not image_url:
            return response
        image_response = await search_images(
            ImageSearchRequest(query=request.query, limit=request.limit, mode=request.mode)
        )
        return response.model_copy(
            update={
                "image_collection": image_response.collection,
                "image_hits": image_response.hits,
            }
        )

    @api.post("/search", response_model=SearchResponse)
    async def search(request: SearchRequest) -> SearchResponse:
        config = lake()
        api_key = get_secret("NVIDIA_API_KEY")
        if not api_key:
            raise HTTPException(status_code=503, detail="NVIDIA_API_KEY is not configured")
        try:
            async with NimClient(
                api_key=api_key,
                base_url=config.nim_base_url,
                embed_model=config.embed_model,
                summary_model=config.summary_model,
                dimensions=config.embed_dimensions,
                timeout_seconds=config.timeout_seconds,
                max_retries=config.max_retries,
                max_concurrency=config.max_concurrency,
            ) as client:
                return await SemanticSearcher(config, client).search(
                    request.query,
                    limit=request.limit,
                    document_type=request.document_type,
                    path_prefix=request.path_prefix,
                    hybrid=request.hybrid,
                )
        except (FileNotFoundError, NimError, ValueError) as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Case Bible chunk collection (Claude Code · Sonnet 5.5 · 2026-10-02): hybrid or keyword search
    # over the chunks the
    # scheduled cycle publishes, one named vector per slot.
    @api.post("/chunks/search", response_model=ChunkSearchResponse)
    async def chunks_search(request: ChunkSearchRequest) -> ChunkSearchResponse:
        """Search the chunks published by the automatic index cycle.

        Inputs: bounded query, mode and vector slot. Output: matching chunks or HTTP 503.
        Side effects: with the catalog DSN set, one query embedding (hybrid) and one read-only
        Postgres query (full-text plus pgvector, fused; owner 2026-11-05); otherwise the earlier
        Weaviate reads. Pick this for indexed text chunks.
        """
        config = lake()
        dsn = catalog_dsn()
        if dsn:
            try:
                return await _chunks_search_postgres(config, dsn, request)
            except (PgSearchError, NimError, ValueError) as exc:
                raise HTTPException(
                    status_code=503, detail="Chunk search unavailable: " + type(exc).__name__
                ) from None
        try:
            collection = (
                os.getenv("INTAKE_CHUNK_COLLECTION", "").strip() or "CaseBibleChunks20261002"
            )
            vector = None
            dimensions = None
            if request.mode == "hybrid":
                if request.slot != "text_nim":
                    raise ValueError(
                        f"Query embedding for slot {request.slot!r} is not configured; "
                        "use mode=keyword"
                    )
                api_key = get_secret("NVIDIA_API_KEY")
                if not api_key:
                    raise ValueError("NVIDIA_API_KEY is not configured")
                dimensions = config.embed_dimensions
                async with NimClient(
                    api_key=api_key,
                    base_url=config.nim_base_url,
                    embed_model=config.embed_model,
                    summary_model=config.summary_model,
                    dimensions=config.embed_dimensions,
                    timeout_seconds=config.timeout_seconds,
                    max_retries=config.max_retries,
                    max_concurrency=config.max_concurrency,
                ) as client:
                    vector = await client.embed_query(request.query)
            return await search_chunks(
                os.getenv("INTAKE_WEAVIATE_URL", ""),
                collection,
                request,
                vector=vector,
                dimensions=dimensions,
                api_key=get_secret("INTAKE_WEAVIATE_API_KEY") or "",
            )
        except (ChunkSearchError, NimError, ValueError) as exc:
            raise HTTPException(
                status_code=503, detail="Chunk search unavailable: " + type(exc).__name__
            ) from None

    # Message events (Claude Code · Opus 5.5 · 2026-10-26, owner option A): individual messages in
    # Proffer's message-event collections, which no other lane reads.
    @api.post("/messages/search", response_model=MessageSearchResponse)
    async def messages_search(request: MessageSearchRequest) -> MessageSearchResponse:
        """Search individual messages across the configured message-event collections.

        Inputs: bounded query, mode, and optional sender/platform/direction/date filters.
        Output: hits merged by score, each naming its collection and source locators, or HTTP 503.
        Side effects: one read-only catalog query (Postgres full-text search over
        si.si_comm_events_20260918) when the catalog DSN is set, otherwise the earlier query
        embedding and Weaviate reads. Pick this for texts, iMessages, calls and AI-chat events.
        """
        dsn = catalog_dsn()
        if dsn:
            # Owner 2026-11-05: full-text search on Postgres; the Weaviate message collections were
            # emptied 2026-10-30 (Claude Code · Opus 5.5).
            try:
                return await asyncio.to_thread(search_messages_pg, dsn, request)
            except (MessageSearchError, ValueError) as exc:
                raise HTTPException(
                    status_code=503, detail="Message search unavailable: " + type(exc).__name__
                ) from None
        config = lake()
        try:
            collections = parse_collections(os.getenv("INTAKE_MESSAGE_COLLECTIONS", ""))
            vector = None
            dimensions = None
            if request.mode == "hybrid":
                api_key = get_secret("NVIDIA_API_KEY")
                if not api_key:
                    raise ValueError("NVIDIA_API_KEY is not configured")
                dimensions = config.embed_dimensions
                async with NimClient(
                    api_key=api_key,
                    base_url=config.nim_base_url,
                    embed_model=config.embed_model,
                    summary_model=config.summary_model,
                    dimensions=config.embed_dimensions,
                    timeout_seconds=config.timeout_seconds,
                    max_retries=config.max_retries,
                    max_concurrency=config.max_concurrency,
                ) as client:
                    vector = await client.embed_query(request.query)
            return await search_messages(
                os.getenv("INTAKE_WEAVIATE_URL", ""),
                collections,
                request,
                vector=vector,
                dimensions=dimensions,
                api_key=get_secret("INTAKE_WEAVIATE_API_KEY") or "",
            )
        except (MessageSearchError, NimError, ValueError) as exc:
            raise HTTPException(
                status_code=503, detail="Message search unavailable: " + type(exc).__name__
            ) from None

    # Image index (Claude Code · Sonnet 5.5 · 2026-10-03): screenshots, photos and scanned pages by
    # a text question.
    @api.post("/images/search", response_model=ImageSearchResponse)
    async def images_search(request: ImageSearchRequest) -> ImageSearchResponse:
        """Search image OCR and the enabled image vector slots.

        Inputs: bounded query, mode and optional image kind. Output: image hits or HTTP 503.
        Side effects: query embedding and Weaviate reads. Pick this for images and scanned pages.
        """
        try:
            return await search_images(request)
        except (ImageSearchError, ValueError) as exc:
            raise HTTPException(
                status_code=503, detail="Image search unavailable: " + type(exc).__name__
            ) from None

    @api.get("/index/cycles")
    def index_cycles(limit: int = 20) -> dict[str, object]:
        """Inspect automatic index-cycle receipts, including unreadable or corrupt entries.

        A missing/denied stage receipt cannot make the entire status endpoint fail
        or be silently reported as a successful commit. Source receipts are never
        modified by inspection.
        """
        config = lake()
        root = config.output_dir / "si_cycles"
        recent: list[dict[str, object]] = []
        issues: list[dict[str, str]] = []
        selected: list[object] = []
        if root.is_dir():
            try:
                selected = sorted(root.glob("*"), reverse=True)[: min(max(limit, 1), 100)]
            except OSError as exc:
                issues.append({"cycle_id": "<cycle-directory>", "error_type": type(exc).__name__})
        for folder in selected:
            if not folder.is_dir():
                continue
            try:
                receipts = read_stage_receipts(config.output_dir, folder.name)
            except (OSError, ValueError) as exc:
                # A protected or damaged receipt is not an empty or successful cycle.
                kind = type(exc).__name__
                issues.append({"cycle_id": folder.name, "error_type": kind})
                recent.append(
                    {
                        "cycle_id": folder.name,
                        "stages": [],
                        "committed": None,
                        "changed": None,
                        "inspection": "unavailable",
                        "error_type": kind,
                    }
                )
                continue
            recent.append(
                {
                    "cycle_id": folder.name,
                    "stages": [r.get("stage") for r in receipts],
                    "committed": any(r.get("stage") == "commit" for r in receipts),
                    "changed": next(
                        (r.get("changed") for r in receipts if r.get("stage") == "discover"),
                        None,
                    ),
                    "inspection": "readable",
                }
            )
        try:
            committed = last_commit(config.output_dir)
        except (OSError, ValueError) as exc:
            committed = None
            issues.append({"cycle_id": "<latest-commit>", "error_type": type(exc).__name__})
        return {
            "last_commit": committed,
            "recent": recent,
            "inspection_status": "degraded" if issues else "ok",
            "inspection_errors": issues,
        }

    return api


app = create_api()
