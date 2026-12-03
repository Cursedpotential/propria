"""Stream selected native exports through retained DuckDB SQL without server files.

Inputs: registered original and optional B2 extraction manifest. Outputs: the
existing context generation/records. Effects: exact-version B2 reads, memory-only
DuckDB requests, B2 provisional rows and bounded Surreal writes. No alternate parser
field map, loss of branches, adoption changes or evidence promotion.
"""

from __future__ import annotations

import asyncio
import codecs
import hashlib
import json
from datetime import timedelta

from temporalio.exceptions import ApplicationError

from ..context.models import ContextBatch, Generation
from ..streaming import iter_raw_json_array
from .elt_rows_artifact import B2ContainerArtifact, existing_b2_client

NATIVE_OPERATIONS = {
    "chatgpt_json_array": "native-chatgpt",
    "claude_ai_export_json": "native-claude",
}


def raw_conversations(body, progress: dict):
    """Yield unchanged JSON array values from bounded source reads, tracking exact bytes.

    Inputs: pinned streaming provider body. Output: native value lexemes. Effects:
    source reads only; one conversation per DuckDB operation, never a full export.
    Unknown values and numeric precision reach the retained SQL unchanged.
    """
    decoder = codecs.getincrementaldecoder("utf-8-sig")(errors="strict")
    digest, size = hashlib.sha256(), 0

    def pieces():
        nonlocal size
        while chunk := body.read(65536):
            digest.update(chunk)
            size += len(chunk)
            progress["input_bytes"] = size
            yield decoder.decode(chunk)
        yield decoder.decode(b"", final=True)

    yield from iter_raw_json_array(pieces())
    progress["input_sha256"] = digest.hexdigest()


async def post_conversation(
    http,
    endpoint: str,
    operation: str,
    token: str,
    native: str | None,
    index: int,
    artifact,
    progress: dict,
) -> dict:
    """Execute the retained template for one native value and retain every result column.

    Inputs: raw JSON value and its export ordinal. Output: verified terminal metadata.
    Effects: one authenticated memory-only operation; streamed NDJSON to B2. An
    incomplete RPC produces no context generation. Choose over disk-staged /extract.
    """
    payload = json.dumps(
        {
            "native_document": "[]" if native is None else "[" + native + "]",
            "conversation_offset": index,
        },
        ensure_ascii=False,
        allow_nan=False,
    ).encode()
    complete, count = None, 0
    async with http.stream(
        "POST",
        endpoint + "/operations/" + operation,
        content=payload,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    ) as response:
        if response.status_code == 429:
            raise ApplicationError(
                "Dedicated DuckDB has no free extraction slot",
                next_retry_delay=timedelta(seconds=30),
            )
        if response.status_code != 200:
            raise ApplicationError(f"Native DuckDB operation failed: HTTP {response.status_code}")
        async for line in response.aiter_lines():
            if not line:
                continue
            item = json.loads(line)
            if "record" in item:
                if complete is not None:
                    raise ApplicationError(
                        "Native DuckDB emitted rows after its terminal record", non_retryable=True
                    )
                await artifact.write(line.encode() + b"\n")
                count += 1
                progress["rows_received"] = progress.get("rows_received", 0) + 1
            else:
                if complete is not None:
                    raise ApplicationError(
                        "Native DuckDB emitted multiple terminal records", non_retryable=True
                    )
                complete = item
    if (
        not complete
        or complete.get("complete") is not True
        or complete.get("count") != count
        or complete.get("input_sha256") != hashlib.sha256(payload).hexdigest()
        or complete.get("disk_staging") is not False
        or complete.get("native_number_contract") != "decimal-lexeme/v1"
    ):
        raise ApplicationError(
            "Native DuckDB operation is incomplete or its input readback differs",
            non_retryable=True,
        )
    return complete


async def digest_artifact(artifact, complete: dict) -> tuple[str, int]:
    """Independently reopen B2 rows and digest the existing context envelopes before publishing."""
    from .duckdb_context import RecordsDigest, context_record

    digest = RecordsDigest()
    async for row, _ in artifact.records():
        digest.add(context_record(digest.count, row, complete).model_dump(mode="json"))
    return digest.hexdigest(), digest.count


async def publish_artifact(
    store, source, generation, artifact, complete: dict, progress: dict
) -> None:
    """Reopen the exact B2 artifact and publish idempotent context batches with bounded memory."""
    from .duckdb_context import BATCH_BYTES, BATCH_RECORDS, context_record

    batch, size, ordinal = [], 0, 0
    async for row, length in artifact.records():
        batch.append(context_record(ordinal, row, complete))
        ordinal += 1
        size += length
        if len(batch) >= BATCH_RECORDS or size >= BATCH_BYTES:
            await store.ingest_batch(
                ContextBatch(source=source, generation=generation, records=batch)
            )
            progress["published_rows"] = ordinal
            batch, size = [], 0
    if batch or ordinal == 0:
        await store.ingest_batch(ContextBatch(source=source, generation=generation, records=batch))
    progress["published_rows"] = ordinal


async def extract_native(
    request: dict, store, source, http, endpoint: str, token: str, progress: dict
) -> dict:
    """Parse a selected export representation, retaining its original source and exact generation.

    Inputs: trusted Activity refs, registered source and existing connections. Output:
    the standard extraction receipt. Effects: selected B2 reads/output and context
    publication only. Retries reopen the first saved generation's immutable artifact.
    """
    from ..context.store import generation_key
    from .duckdb_context import ELT_MAJOR, conversation_index

    from .elt_rows_artifact import resolve_home_folder

    client = existing_b2_client()
    container = source.metadata.get("container_id")
    await resolve_home_folder(container)
    generation_id = request["generation_id"]
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    previous = await store.get_generation(*args, generation_id)
    if previous is not None:
        if (
            previous.metadata.get("template") != request["format"]
            or previous.metadata.get("disk_staging") is not False
        ):
            raise ApplicationError(
                "Existing generation uses a different parser contract", non_retryable=True
            )
        complete = {"template_sha256": previous.metadata["template_sha256"]}
        artifact = B2ContainerArtifact.reopen(
            client, container, source.unit_id, generation_id, previous.metadata["rows_artifact"]
        )
        digest, count = await digest_artifact(artifact, complete)
        if (
            digest != previous.metadata["records_sha256"]
            or count != previous.metadata["record_count"]
        ):
            raise ApplicationError(
                "Saved native rows differ from their generation receipt", non_retryable=True
            )
        generation = previous
    else:
        prepared = request.get("prepared_archive")
        if source.metadata.get("archive_member"):
            # Re-read the exact B2 manifest independently; history contains references only.
            from .archive_materialization import verify_prepared

            await verify_prepared(client, source, request, prepared)
            input_ref = prepared["input_ref"]
        else:
            from urllib.parse import unquote, urlsplit

            from ..context.sources import PinnedSourceReader

            _, bucket, key, version, _ = PinnedSourceReader.configured(http).validate(source)
            location = urlsplit(source.source_ref)
            input_ref = {
                "source_ref": source.source_ref,
                "bucket": bucket,
                "key": unquote(location.path.lstrip("/")),
                "provider_version_id": version,
                "byte_length": source.metadata["byte_length"],
            }
        answer = await asyncio.to_thread(
            client.get_object,
            Bucket=input_ref["bucket"],
            Key=input_ref["key"],
            VersionId=input_ref["provider_version_id"],
        )
        body = answer["Body"]
        if (
            answer.get("VersionId") != input_ref["provider_version_id"]
            or answer.get("ContentLength") != input_ref["byte_length"]
        ):
            body.close()
            raise ApplicationError(
                "Native input version or byte length differs", non_retryable=True
            )
        artifact = B2ContainerArtifact(client, container, source.unit_id, generation_id)
        iterator = raw_conversations(body, progress)
        chosen = conversation_index(source, request["format"])
        operation = NATIVE_OPERATIONS[request["format"]]
        index, count, template_hash, canonical_hash, version = 0, 0, None, None, None
        try:
            while (native := await asyncio.to_thread(next, iterator, None)) is not None:
                if chosen is None or chosen == index:
                    complete = await post_conversation(
                        http, endpoint, operation, token, native, index, artifact, progress
                    )
                    identity = (
                        complete.get("template_sha256"),
                        complete.get("canonical_template_sha256"),
                        complete.get("duckdb_version"),
                    )
                    if template_hash is not None and identity != (
                        template_hash,
                        canonical_hash,
                        version,
                    ):
                        raise ApplicationError(
                            "DuckDB parser/version changed during one generation",
                            non_retryable=True,
                        )
                    template_hash, canonical_hash, version = identity
                    count += complete["count"]
                index += 1
                progress["conversations_read"] = index
            if index == 0 and chosen is None:
                # Verify an actual empty array through the same SQL; invent no row.
                complete = await post_conversation(
                    http, endpoint, operation, token, None, 0, artifact, progress
                )
                template_hash = complete.get("template_sha256")
                canonical_hash = complete.get("canonical_template_sha256")
                version = complete.get("duckdb_version")
                count = complete["count"]
            if chosen is not None and chosen >= index:
                raise ApplicationError(
                    "Native export has no selected conversation; original remains available",
                    non_retryable=True,
                )
            if progress.get("input_bytes") != input_ref["byte_length"] or (
                input_ref.get("sha256") and progress.get("input_sha256") != input_ref["sha256"]
            ):
                raise ApplicationError(
                    "Native input stream is incomplete or its digest differs", non_retryable=True
                )
            if not isinstance(version, str) or version.split(".", 1)[0] != ELT_MAJOR:
                raise ApplicationError(
                    "Native ELT requires the existing DuckDB 2.x server", non_retryable=True
                )
        finally:
            await asyncio.to_thread(body.close)
        ref = await artifact.finish()
        complete = {"template_sha256": template_hash}
        digest, actual_count = await digest_artifact(artifact, complete)
        if actual_count != count:
            raise ApplicationError(
                "Native B2 row count differs from completed DuckDB operations", non_retryable=True
            )
        generation = Generation(
            generation_id=generation_id,
            parser_id="duckdb_structured_elt",
            parser_version="2.0.0",
            metadata={
                "duckdb_version": version,
                "template": request["format"],
                "template_sha256": template_hash,
                "canonical_template_sha256": canonical_hash,
                "native_number_contract": "decimal-lexeme/v1",
                "record_count": count,
                "records_sha256": digest,
                "processing_input": input_ref,
                "extraction_manifest": prepared["manifest_ref"] if prepared else None,
                # A materialized JSON member is distinct from its original ZIP.
                "source_sha256": None if prepared else progress["input_sha256"],
                "source_bytes": source.metadata["byte_length"],
                "processing_input_sha256": progress["input_sha256"],
                "processing_input_bytes": progress["input_bytes"],
                "rows_artifact": ref,
                "destination": "hosted_surreal",
                "all_native_columns_preserved": True,
                "disk_staging": False,
                "conversation_index": chosen,
                "input_array_values": index,
            },
        )
    await publish_artifact(store, source, generation, artifact, complete, progress)
    return {
        "status": "verified",
        "generation_key": generation_key(*args, generation_id),
        "record_count": count,
        "sha256": digest,
        "duckdb_version": generation.metadata["duckdb_version"],
    }
