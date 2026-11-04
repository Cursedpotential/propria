"""Run native dataset operations as independent reference-only Temporal Activities.

Inputs: trusted dataset/source/run references. Outputs: compact stage receipts.
Effects: exact source reads, explicit native parser/Chonkie/NIM calls and canonical
SurrealFS publication; Go owns ordering, retry policy, cancellation and durability.
"""

import asyncio
import hashlib

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.models import SourceVersion
from .compilation import compile_content
from .processing import chunk_document, parse_document
from .runtime import dataset_session
from .store import MAX_ARTIFACTS, MAX_CHUNKS, DatasetError, canonical, now


def _key(request: dict, kind: str) -> str:
    return (
        kind
        + "_"
        + hashlib.sha256(
            canonical(
                [request["dataset_id"], request.get("document_id", ""), request["request_id"]]
            ).encode()
        ).hexdigest()
    )


def _receipt(
    request: dict,
    stage: str,
    reference: str,
    *,
    status="complete",
    chunks=0,
    documents=1,
    written=0,
    verified=0,
) -> dict:
    return {
        "contract_version": "datasets-v1",
        "stage": stage,
        "status": status,
        "bundle_ref": reference,
        "dataset_id": request["dataset_id"],
        "document_id": request.get("document_id", ""),
        "request_id": request["request_id"],
        "generation_id": _key(request, "generation"),
        "documents": documents,
        "chunks": chunks,
        "objects_written": written,
        "objects_verified": verified,
    }


def _selection(store, value: dict, request: dict, *, owned=True) -> dict:
    if request.get("contract_version") != "datasets-v1" or value.get("matter_id") != request.get(
        "matter_id"
    ):
        raise DatasetError("Dataset Activity scope differs from its stored authority", 403)
    row = store._row(value, "documents", request["document_id"])
    source = row["source"]
    if any(source.get(key) != request.get(key) for key in ("matter_id", "source_ref")):
        raise DatasetError("Dataset Activity original source differs", 403)
    if (source.get("provider_version_id") or "") != request.get("provider_version_id", ""):
        raise DatasetError("Dataset Activity provider version differs", 409)
    if owned and request["request_id"] not in {row.get("active_run"), row.get("last_run")}:
        raise DatasetError("Dataset Activity is no longer the selected document run", 409)
    return row


def _artifact(value: dict, key: str) -> dict:
    row = value["artifacts"].get(key)
    if not row or row.get("status") == "deleted":
        raise DatasetError("Required dataset stage artifact is unavailable", 409)
    if row["content_sha256"] != hashlib.sha256(canonical(row["content"]).encode()).hexdigest():
        raise DatasetError("Dataset stage artifact digest differs", 503)
    return row["content"]


def _put(value: dict, request: dict, key: str, kind: str, content, pins: list[dict]) -> None:
    digest = hashlib.sha256(canonical(content).encode()).hexdigest()
    old = value["artifacts"].get(key)
    if old:
        if old["content_sha256"] != digest:
            raise DatasetError("Retried stage artifact conflicts with its existing generation")
        return
    if len(value["artifacts"]) >= MAX_ARTIFACTS:
        raise DatasetError("Dataset artifact bound reached", 413)
    value["artifacts"][key] = {
        "id": key,
        "document_id": request.get("document_id") or None,
        "kind": kind,
        "name": kind,
        "revision": 1,
        "status": "active",
        "created_at": now(),
        "source_pins": pins,
        "content": content,
        "content_sha256": digest,
        "metadata": {
            "request_id": request["request_id"],
            "generation_id": _key(request, "generation"),
            "template_id": kind + "-v1",
        },
    }


def _failure(exc: Exception):
    if isinstance(exc, DatasetError):
        return ApplicationError(str(exc), type="DatasetOperation", non_retryable=exc.status < 500)
    if isinstance(exc, (ValueError, UnicodeError, ImportError)):
        return ApplicationError(
            "Dataset native operation failed: " + type(exc).__name__,
            type="DatasetNativeOperation",
            non_retryable=True,
        )
    return ApplicationError(
        "Dataset storage/provider operation failed: " + type(exc).__name__,
        type="DatasetInfrastructure",
        non_retryable=False,
    )


async def _session(request: dict):
    # Kept as a factory helper rather than an owned connection hidden in a unit.
    return dataset_session(request["actor_subject_uid"], request["matter_id"])


@activity.defn(name="dataset_parse_activity")
async def dataset_parse_activity(request: dict) -> dict:
    """Read one exact original, parse its selected native format and retain records.

    Inputs: actor/dataset/document/source/run pins and capacity. Outputs: artifact
    reference/counts only. Effects: pinned object GET, CPU parser and canonical
    SurrealFS write; no original byte copy or parsed payload in Temporal history.
    """
    try:
        key = _key(request, "parsed")
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            row = _selection(store, value, request, owned=False)
            if key in value["artifacts"]:
                _selection(store, value, request)
                _artifact(value, key)
                return _receipt(request, "parsed", key, written=1)
            if row.get("active_run") not in {None, request["request_id"]}:
                raise DatasetError("Another run owns this dataset document")
            if row.get("active_run") != request["request_id"]:
                expected = request.get("expected_revision") or value["revision"]

                def reserve(snapshot):
                    document = _selection(store, snapshot, request, owned=False)
                    document.update(
                        active_run=request["request_id"],
                        last_run=request["request_id"],
                        status="processing",
                        last_error=None,
                        updated_at=now(),
                    )

                value = await store.mutate(
                    request["dataset_id"], expected, "processing.start", row["id"], reserve
                )
                row = value["documents"][row["id"]]
            if row["parser_config"]:
                raise DatasetError(
                    "Selected parser options are retained but not executable by this native parser",
                    422,
                )
            source = SourceVersion.model_validate(row["source"])
            from ..context.sources import PinnedSourceReader

            activity.heartbeat("reading_original")
            async with httpx.AsyncClient(timeout=90) as client:
                raw = await PinnedSourceReader.configured(client).read(
                    source, maximum_bytes=min(request.get("max_source_bytes") or 32 << 20, 32 << 20)
                )
            activity.heartbeat("parsing")
            parsed = await asyncio.to_thread(
                parse_document, row["source"], row["parser_id"], raw, _key(request, "generation")
            )
            maximum_text = min(request.get("max_text_bytes") or 4 << 20, 4 << 20)
            if (
                sum(len((record.get("content") or "").encode()) for record in parsed["records"])
                > maximum_text
            ):
                raise DatasetError(
                    "Parser text exceeds the explicit workflow generation bound", 413
                )
            current = await store._load(request["dataset_id"])

            def retain(snapshot):
                _selection(store, snapshot, request)
                _put(snapshot, request, key, "parser_records", parsed, [row["source"]])
                snapshot["documents"][row["id"]]["parsed_ref"] = key

            await store.mutate(
                request["dataset_id"], current["revision"], "processing.parsed", row["id"], retain
            )
        return _receipt(request, "parsed", key, written=1)
    except Exception as exc:
        raise _failure(exc) from exc


def ai_records(parsed: dict) -> list[dict]:
    """Adapt native AI records to the retained source-located scan/split contract.

    Inputs: retained complete parser records. Outputs: attributed body records and
    original locators. Effects: none; conversation and branch identities remain
    separate and individual AI messages are never directly published to retrieval.
    """
    groups, output = {}, []
    for record in parsed["records"]:
        body = record.get("content")
        if not isinstance(body, str) or not body:
            continue
        locator = record["locator"]
        group = (
            locator.get("conversation_id") or locator.get("conversation_locator"),
            record.get("branch_id"),
        )
        if group not in groups:
            groups[group] = len(groups)
        output.append(
            {
                "conversation_index": groups[group],
                "conversation_id": str(group[0]),
                "record_id": record["native_id"],
                "role": record.get("role"),
                "body": body,
                "native_locator": locator,
                "branch_id": record.get("branch_id"),
                "occurred_at": record.get("occurred_at"),
                "kind": record["kind"],
            }
        )
    if not output:
        raise DatasetError("Native conversation contains no text records", 422)
    return output


async def _ai_stage(request: dict, stage: str) -> dict:
    async with await _session(request) as store:
        value = await store._load(request["dataset_id"])
        row = _selection(store, value, request)
        if row["source"]["source_kind"] != "ai_conversation":
            return _receipt(request, stage, request["parsed_ref"], status="skipped")
        key = _key(request, stage)
        if key not in value["artifacts"]:
            from server.analysis.ai_context_segments import scan_tag_records, split_records

            parsed = _artifact(value, request["parsed_ref"])
            records = ai_records(parsed)
            activity.heartbeat(stage)
            if stage == "tagged":
                # No segmentation provider is silently activated. Retain explicit
                # untagged full-conversation exchange boundaries, then split/chunk.
                content = await asyncio.to_thread(scan_tag_records, records, segmenter=False)
            else:
                tagged = _artifact(value, request["tagged_ref"])
                content = await asyncio.to_thread(split_records, records, row["source"], tagged)
            current = await store._load(request["dataset_id"])

            def retain(snapshot):
                _selection(store, snapshot, request)
                _put(snapshot, request, key, "ai_" + stage, content, [row["source"]])

            await store.mutate(
                request["dataset_id"], current["revision"], "processing." + stage, row["id"], retain
            )
        else:
            _artifact(value, key)
    return _receipt(request, stage, key, written=1)


@activity.defn(name="dataset_scan_tag_activity")
async def dataset_scan_tag_activity(request: dict) -> dict:
    """Scan/tag complete native AI conversations using the retained standalone unit.

    Inputs: parser artifact/run refs. Outputs: stored plan reference or explicit
    skipped receipt for documents. Effects: canonical plan write; no implicit model
    activation, and absent tagging leaves explicitly untagged conversation windows.
    """
    try:
        return await _ai_stage(request, "tagged")
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_split_activity")
async def dataset_split_activity(request: dict) -> dict:
    """Split full AI bodies at retained exchange boundaries as a separate operation.

    Inputs: parser/tag plan refs. Outputs: exact split artifact reference. Effects:
    canonical split write only; non-AI documents explicitly skip this operation.
    """
    try:
        return await _ai_stage(request, "split")
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_chunk_activity")
async def dataset_chunk_activity(request: dict) -> dict:
    """Chunk retained parsed/split content with Chonkie and publish exact source spans.

    Inputs: parser/split artifact refs and chunk bounds. Outputs: generation reference
    and actual count. Effects: local Chonkie CPU and canonical derived chunk write;
    chunk content is not duplicated in a second derivative payload store.
    """
    try:
        generation = _key(request, "generation")
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            row = _selection(store, value, request)
            old = [
                chunk
                for chunk in value["chunks"].values()
                if chunk["generation_id"] == generation
                and chunk["document_id"] == row["id"]
                and chunk["status"] != "deleted"
            ]
            if old:
                return _receipt(request, "chunked", generation, chunks=len(old), written=len(old))
            parsed = _artifact(value, request["parsed_ref"])
            activity.heartbeat("chunking")
            maximum = min(request.get("max_chunks") or 4096, 4096)
            if row["source"]["source_kind"] == "ai_conversation":
                from server.analysis.ai_context_segments import chunk_split_records

                splits = _artifact(value, request["split_ref"])
                generated, index = await asyncio.to_thread(chunk_split_records, splits)
                chunks = [
                    {
                        "content": item["text"],
                        "ordinal": index,
                        "locator": {
                            "parse_artifact_id": request["parsed_ref"],
                            "span_unit": "unicode_codepoint",
                            "char_start": item["text_start"],
                            "char_end": item["text_end"],
                            "records": item["segments"],
                        },
                        "metadata": {
                            key: field
                            for key, field in item.items()
                            if key not in {"text", "segments"}
                        },
                        "keywords": [],
                    }
                    for index, item in enumerate(generated)
                ]
            else:
                generated = await asyncio.to_thread(
                    chunk_document,
                    parsed,
                    request["parsed_ref"],
                    value["config"],
                    maximum_chunks=maximum,
                )
                chunks = generated["chunks"]
            if not chunks or len(chunks) > maximum:
                raise DatasetError("Chunk generation is empty or exceeds its explicit bound", 413)
            current = await store._load(request["dataset_id"])

            def retain(snapshot):
                document = _selection(store, snapshot, request)
                if len(snapshot["chunks"]) + len(chunks) > MAX_CHUNKS:
                    raise DatasetError("Dataset chunk capacity exceeded", 413)
                timestamp = now()
                for chunk in chunks:
                    key = hashlib.sha256(
                        canonical([generation, chunk["ordinal"]]).encode()
                    ).hexdigest()
                    snapshot["chunks"][key] = chunk | {
                        "id": key,
                        "document_id": row["id"],
                        "source": row["source"],
                        "generation_id": generation,
                        "revision": 1,
                        "status": "staged",
                        "enabled": True,
                        "origin": "activity",
                        "created_at": timestamp,
                        "updated_at": timestamp,
                    }
                document.update(
                    pending_generation_id=generation,
                    pending_chunk_count=len(chunks),
                    updated_at=timestamp,
                )

            await store.mutate(
                request["dataset_id"], current["revision"], "processing.chunked", row["id"], retain
            )
        return _receipt(request, "chunked", generation, chunks=len(chunks), written=len(chunks))
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_embed_activity")
async def dataset_embed_activity(request: dict) -> dict:
    """Embed this exact generated chunk revision using the existing configured NIM route.

    Inputs: generation/run references. Outputs: model-scoped generation receipt.
    Effects: bounded existing free-route NIM calls and canonical vectors; stale
    text/revisions reject publication and no alternate provider is selected.
    """
    try:
        from .providers import embed_texts

        generation = _key(request, "generation")
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            row = _selection(store, value, request)
            chunks = [
                chunk
                for chunk in value["chunks"].values()
                if chunk["generation_id"] == generation
                and chunk["document_id"] == row["id"]
                and chunk["status"] != "deleted"
            ]
            chunks.sort(key=lambda chunk: chunk["ordinal"])
            if not chunks:
                raise DatasetError("No retained generation chunks are available for embedding")
            if all(chunk.get("embedding") for chunk in chunks):
                return _receipt(
                    request, "embedded", generation, chunks=len(chunks), written=len(chunks)
                )
            activity.heartbeat("embedding")
            vectors, model = await embed_texts(
                [chunk["content"] for chunk in chunks], value["config"].get("embedding_model_id")
            )
            current = await store._load(request["dataset_id"])

            def retain(snapshot):
                _selection(store, snapshot, request)
                for chunk, vector in zip(chunks, vectors, strict=True):
                    stored = store._row(snapshot, "chunks", chunk["id"])
                    if (
                        stored["revision"] != chunk["revision"]
                        or stored["content"] != chunk["content"]
                    ):
                        raise DatasetError(
                            "Chunk revision changed while embedding; retry explicit processing"
                        )
                    stored["embedding"] = {
                        "model_id": model,
                        "dimensions": len(vector),
                        "vector": vector,
                        "content_sha256": hashlib.sha256(chunk["content"].encode()).hexdigest(),
                    }

            await store.mutate(
                request["dataset_id"], current["revision"], "processing.embedded", row["id"], retain
            )
        return _receipt(request, "embedded", generation, chunks=len(chunks), written=len(chunks))
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_enrich_activity")
async def dataset_enrich_activity(request: dict) -> dict:
    """Report optional enrichment honestly without activating an unselected model.

    Inputs: actual retained generation reference. Outputs: explicit not_run receipt.
    Effects: generation existence read only; choose compilation for deterministic
    source-backed artifacts, which does not invent extracted assertions.
    """
    try:
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            _selection(store, value, request)
            generation = _key(request, "generation")
            chunks = sum(
                chunk["generation_id"] == generation and chunk["status"] != "deleted"
                for chunk in value["chunks"].values()
            )
            return _receipt(request, "enriched", generation, status="not_run", chunks=chunks)
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_publish_activity")
async def dataset_publish_activity(request: dict) -> dict:
    """Publish a manifest of actual chunks/model identity and complete document status.

    Inputs: retained generation refs. Outputs: manifest reference/counts. Effects:
    canonical manifest and document status revision; manifests contain references,
    never a second copy of chunk bodies or original bytes.
    """
    try:
        key, generation = _key(request, "publication"), _key(request, "generation")
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            row = _selection(store, value, request)
            chunks = [
                chunk
                for chunk in value["chunks"].values()
                if chunk["generation_id"] == generation
                and chunk["document_id"] == row["id"]
                and chunk["status"] != "deleted"
            ]
            if not chunks or any(not chunk.get("embedding") for chunk in chunks):
                raise DatasetError(
                    "Publication requires actual embedded chunks for this generation"
                )
            manifest = {
                "generation_id": generation,
                "document_id": row["id"],
                "source": row["source"],
                "parsed_ref": request["parsed_ref"],
                "chunk_ids": [chunk["id"] for chunk in chunks],
                "models": sorted({chunk["embedding"]["model_id"] for chunk in chunks}),
                "enrichment_status": "not_run",
                "request_id": request["request_id"],
            }
            if key not in value["artifacts"]:

                def retain(snapshot):
                    document = _selection(store, snapshot, request)
                    _put(snapshot, request, key, "generation_manifest", manifest, [row["source"]])
                    for chunk in snapshot["chunks"].values():
                        if chunk["document_id"] != row["id"] or chunk.get("origin") != "activity":
                            continue
                        if chunk["generation_id"] == generation:
                            chunk["status"] = "active"
                        else:
                            chunk["status"] = "deleted"
                            chunk["enabled"] = False
                    document.update(
                        status="ready",
                        active_run=None,
                        last_run=request["request_id"],
                        publication_ref=key,
                        generation_id=generation,
                        pending_generation_id=None,
                        pending_chunk_count=None,
                        chunk_count=len(chunks),
                        updated_at=now(),
                        last_error=None,
                    )

                await store.mutate(
                    request["dataset_id"],
                    value["revision"],
                    "processing.published",
                    row["id"],
                    retain,
                )
            else:
                _artifact(value, key)
        return _receipt(request, "published", key, chunks=len(chunks), written=len(chunks) + 1)
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_compile_activity")
async def dataset_compile_activity(request: dict) -> dict:
    """Compile one dataset's published sources into cited wiki/tree/graph/mindmap/timeline.

    Inputs: dataset/matter/actor/run refs and optional document filter. Outputs:
    manifest artifact reference/counts only. Effects: five canonical source-backed
    template artifacts plus a reference manifest; no model, ontology replacement,
    fabricated source times or original modifications.
    """
    try:
        key = _key(request, "compiled")
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            if value["matter_id"] != request["matter_id"]:
                raise DatasetError("Compilation case scope differs", 403)
            if key in value["artifacts"]:
                manifest = _artifact(value, key)
                return _receipt(
                    request,
                    "compiled",
                    key,
                    chunks=manifest["chunks"],
                    documents=manifest["documents"],
                    written=6,
                )
            if (
                request.get("expected_revision")
                and request["expected_revision"] != value["revision"]
            ):
                raise DatasetError("Dataset changed before compilation; reload")
            bodies, pins, count, documents = await asyncio.to_thread(
                compile_content, value, request
            )
            refs = {kind: _key(request, "compiled_" + kind) for kind in bodies}
            manifest = {
                "artifact_ids": refs,
                "chunks": count,
                "documents": documents,
                "source_dataset_revision": value["revision"],
                "request_id": request["request_id"],
            }

            def retain(snapshot):
                for kind, content in bodies.items():
                    _put(snapshot, request, refs[kind], "compilation_" + kind, content, pins)
                _put(snapshot, request, key, "compilation_manifest", manifest, pins)
                snapshot["last_compilation"] = {
                    "workflow_id": request["request_id"],
                    "artifact_id": key,
                }

            await store.mutate(
                request["dataset_id"],
                value["revision"],
                "compilation.published",
                value["id"],
                retain,
            )
        return _receipt(request, "compiled", key, chunks=count, documents=documents, written=6)
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_verify_activity")
async def dataset_verify_activity(request: dict) -> dict:
    """Cold-reopen canonical published payloads and validate exact generation/source pins.

    Inputs: compilation/publication reference. Outputs: independently verified
    object counts and refs. Effects: new hosted read connection only; no repair or
    local export is substituted for the persisted canonical payload.
    """
    try:
        async with await _session(request) as store:
            value = await store._load(request["dataset_id"])
            if request.get("compiled_ref"):
                manifest = _artifact(value, request["compiled_ref"])
                for ref in manifest["artifact_ids"].values():
                    _artifact(value, ref)
                return _receipt(
                    request,
                    "verified",
                    request["compiled_ref"],
                    chunks=manifest["chunks"],
                    documents=manifest["documents"],
                    verified=6,
                )
            row = _selection(store, value, request)
            manifest = _artifact(value, request["publication_ref"])
            if (
                row["generation_id"] != manifest["generation_id"]
                or row["source"] != manifest["source"]
            ):
                raise DatasetError("Published document generation/source differs")
            for key in manifest["chunk_ids"]:
                chunk = store._row(value, "chunks", key)
                if (
                    chunk["generation_id"] != manifest["generation_id"]
                    or chunk["source"] != row["source"]
                ):
                    raise DatasetError("Published chunk source/generation differs")
                embedding = chunk.get("embedding", {})
                if (
                    embedding.get("content_sha256")
                    != hashlib.sha256(chunk["content"].encode()).hexdigest()
                ):
                    raise DatasetError("Published embedding content revision differs")
            count = len(manifest["chunk_ids"])
        return _receipt(
            request, "verified", request["publication_ref"], chunks=count, verified=count + 1
        )
    except Exception as exc:
        raise _failure(exc) from exc


async def _finish(request: dict, status: str) -> dict:
    async with await _session(request) as store:
        value = await store._load(request["dataset_id"])
        if not request.get("document_id"):
            # Failed/cancelled compilation never rewrites its source documents.
            return {"status": status, "dataset_id": request["dataset_id"]}
        row = _selection(store, value, request, owned=False)
        if row.get("active_run") != request["request_id"]:
            return {"status": "superseded", "document_id": row["id"]}

        def retain(snapshot):
            document = _selection(store, snapshot, request)
            document.update(
                active_run=None,
                last_run=request["request_id"],
                status=status,
                last_error=request.get("reason", status),
                updated_at=now(),
            )

        await store.mutate(
            request["dataset_id"], value["revision"], "processing." + status, row["id"], retain
        )
        return {"status": status, "document_id": row["id"]}


@activity.defn(name="dataset_cancel_activity")
async def dataset_cancel_activity(request: dict) -> dict:
    """Record cancellation only when this workflow still owns the active document run.

    Inputs: exact run refs. Outputs: cancellation/superseded receipt. Effects:
    derived status revision only; compilation cancellation leaves documents intact.
    """
    try:
        return await _finish(request, "cancelled")
    except Exception as exc:
        raise _failure(exc) from exc


@activity.defn(name="dataset_fail_activity")
async def dataset_fail_activity(request: dict) -> dict:
    """Record a failed run without masking the workflow failure or modifying originals.

    Inputs: run refs and bounded stage reason. Outputs: failed/superseded receipt.
    Effects: current owner's derived status revision; later runs remain untouched.
    """
    try:
        return await _finish(request, "failed")
    except Exception as exc:
        raise _failure(exc) from exc


DATASET_ACTIVITIES = [
    dataset_parse_activity,
    dataset_scan_tag_activity,
    dataset_split_activity,
    dataset_chunk_activity,
    dataset_embed_activity,
    dataset_enrich_activity,
    dataset_publish_activity,
    dataset_compile_activity,
    dataset_verify_activity,
    dataset_cancel_activity,
    dataset_fail_activity,
]
