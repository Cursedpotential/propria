"""Run retained ELT templates on dedicated DuckDB and persist native rows in Surreal.

Inputs: exact registered original refs, template and output generation. Outputs: compact
verified receipts. Effects: pinned B2 reads, dedicated ELT request, immutable hosted
context writes. No parser rewrite, PG DuckDB execution or sidecars beside originals.

Nothing here caps the size of an original or of its output (owner, ADR-0101 section 10):
the pinned B2 response streams straight into the duckdb-elt request body, the NDJSON
answer streams into a scratch file on disk, and rows are published and read back in
bounded batches and pages. The only waits are liveness ones: a heartbeat every few
seconds, and a stall timeout on the network. Disk is the only size bound.
"""

import asyncio
import hashlib
import json
import os
import re
import tempfile
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import IO

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.models import ContextBatch, ContextRecord, Generation
from ..context.sources import PinnedSourceReader
from ..context.store import generation_key
from .synapse import canonical, operation_key
from .synapse_activity import graph_session

ACTIVITIES = []
ELT_MAJOR = "2"  # any DuckDB 2.x extraction server is accepted
AI_CHAT_TEMPLATES = frozenset(
    {"chatgpt_json_array", "chatgpt_json_array_legacy", "claude_ai_export_json"}
)
HEARTBEAT_SECONDS = 15
# A network read or write that makes no progress for this long fails the attempt. This is a
# stall timeout, not a size or duration cap: a healthy transfer or extraction of any size resets it.
STALL_SECONDS = 3600
WRITE_STALL_SECONDS = 120
# Records go to Surreal in batches of at most this many rows or about this many bytes of source row,
# whichever comes first. This bounds memory per batch, never the number of batches.
BATCH_RECORDS = 500
BATCH_BYTES = 16 * 1024 * 1024
UPLOAD_CHUNK = 1024 * 1024


def _raw_time(value: object) -> str | None:
    """Return the template's native timestamp text unchanged, or None when absent."""
    return value if isinstance(value, str) and value else None


def _occurred_at(value: object) -> datetime | None:
    """Parse an explicit timezone-aware ISO timestamp; unknown or naive values stay None."""
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


class RecordsDigest:
    """Digest stored row envelopes one at a time, byte-identical to hashing the whole list.

    Inputs: record envelopes in source order via add(). Output: the same SHA-256 that
    records_digest(list) gives (the canonical JSON array of all rows). Effects: none; holds one
    running hash, never the rows, so a generation of any size digests in constant memory.
    """

    def __init__(self) -> None:
        self._hash = hashlib.sha256(b"[")
        self.count = 0

    def add(self, record: dict) -> None:
        """Fold one envelope into the digest; call in source order."""
        if self.count:
            self._hash.update(b",")
        self._hash.update(canonical(record).encode())
        self.count += 1

    def hexdigest(self) -> str:
        """Return the digest of everything added so far without ending the stream."""
        closing = self._hash.copy()
        closing.update(b"]")
        return closing.hexdigest()


def records_digest(records: list[dict]) -> str:
    """Digest exact stored row envelopes in source order; no I/O or source-admission gate."""
    digest = RecordsDigest()
    for record in records:
        digest.add(record)
    return digest.hexdigest()


def _beat(progress: dict) -> None:
    """Report progress to Temporal when running inside an Activity; do nothing otherwise."""
    if activity.in_activity():
        activity.heartbeat(dict(progress))


@asynccontextmanager
async def _heartbeating(progress: dict) -> AsyncIterator[None]:
    """Heartbeat every HEARTBEAT_SECONDS while the body runs, even during a silent server-side wait.

    Inputs: a mutable progress mapping. Effects: one background task, cancelled on exit. The
    duckdb-elt server sends nothing while DuckDB works, so the loop must not depend on I/O.
    """

    async def loop() -> None:
        while True:
            _beat(progress)
            await asyncio.sleep(HEARTBEAT_SECONDS)

    task = asyncio.create_task(loop())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


async def _spool_original(response: httpx.Response, progress: dict) -> tuple[IO[bytes], int]:
    """Copy an original with no Content-Length to a scratch file so its size is known.

    Inputs: the pinned B2 response. Outputs: the rewound file and its size. Effects: disk only.
    """
    scratch = tempfile.TemporaryFile()  # noqa: SIM115 - closed by the caller
    size = 0
    async for chunk in response.aiter_raw():
        scratch.write(chunk)
        size += len(chunk)
        progress["spooled_bytes"] = size
    scratch.seek(0)
    return scratch, size


async def post_extract(
    http: httpx.AsyncClient,
    endpoint: str,
    token: str,
    template: str,
    locator: str,
    original: httpx.Response,
    rows: IO[bytes],
    progress: dict,
) -> dict:
    """Stream an original into the dedicated ELT server and its NDJSON rows into a scratch file.

    Inputs: a client, the server endpoint and token, the template, the source locator, the open
    pinned original and a writable binary file. Output: the server's completion record, extended
    with rows_received, sent_bytes and sent_sha256 computed locally over exactly the bytes sent.
    Effects: one POST whose body is the original, chunk by chunk, with the original's
    Content-Length (the server requires one); response rows are appended to `rows` as they arrive.
    Raises a retryable error on HTTP 429 (all extraction slots busy) or any other non-200, and a
    non-retryable one when the server reports an incomplete extraction.
    """
    sent = hashlib.sha256()
    sent_bytes = 0
    spooled: IO[bytes] | None = None
    length = original.headers.get("content-length")
    if length is None:
        spooled, size = await _spool_original(original, progress)
        length = str(size)

    async def body() -> AsyncIterator[bytes]:
        nonlocal sent_bytes
        chunks = original.aiter_raw() if spooled is None else _file_chunks(spooled)
        async for chunk in chunks:
            sent.update(chunk)
            sent_bytes += len(chunk)
            progress["uploaded_bytes"] = sent_bytes
            yield chunk

    headers = {
        "Authorization": "Bearer " + token,
        "X-Propria-Template": template,
        "X-Propria-Source-Locator": locator,
        "Content-Type": "application/octet-stream",
        "Content-Length": length,
    }
    complete, count = None, 0
    try:
        async with http.stream(
            "POST", endpoint + "/extract", content=body(), headers=headers
        ) as response:
            if response.status_code == 429:
                raise ApplicationError(
                    "Dedicated DuckDB has no free extraction slot",
                    next_retry_delay=timedelta(seconds=30),
                )
            if response.status_code != 200:
                raise ApplicationError(
                    f"Dedicated retained-template execution failed: HTTP {response.status_code}"
                )
            async for line in response.aiter_lines():
                if not line:
                    continue
                item = json.loads(line)
                if "record" in item:
                    rows.write(line.encode() + b"\n")
                    count += 1
                    progress["rows_received"] = count
                else:
                    complete = item
    finally:
        if spooled is not None:
            spooled.close()
    if not complete or complete.get("complete") is not True or complete.get("count") != count:
        raise ApplicationError("Incomplete extraction; no result published")
    if sent_bytes != int(length):
        raise ApplicationError("Original transfer was incomplete; no result published")
    return {
        **complete,
        "rows_received": count,
        "sent_bytes": sent_bytes,
        "sent_sha256": sent.hexdigest(),
    }


async def _file_chunks(file: IO[bytes]) -> AsyncIterator[bytes]:
    """Yield a scratch file in UPLOAD_CHUNK pieces."""
    while chunk := file.read(UPLOAD_CHUNK):
        yield chunk


def iter_rows(rows: IO[bytes]) -> Iterator[tuple[dict, int]]:
    """Read the spooled NDJSON back one row at a time with its encoded size.

    Inputs: the rewound scratch file. Output: (row, bytes) pairs in server order. Effects:
    reads the file; holds one row. The row is the server's `record` object, unchanged.
    """
    rows.seek(0)
    for line in rows:
        yield json.loads(line)["record"], len(line)


def conversation_index(source, template: str) -> int | None:
    """Validate the catalog's exact conversation selector before reading original bytes.

    Inputs: registered source and retained template. Output: zero-based index, or None for an
    entire source. Effects: none. Unsupported pointers fail closed instead of publishing every
    conversation into a package intended for one. Archive selectors need an archive-aware path.
    """
    pointer = source.metadata.get("record_pointer")
    if pointer is None or pointer == "":
        return None
    if (
        source.source_kind != "ai_conversation"
        or template not in {"chatgpt_json_array", "claude_ai_export_json"}
        or not isinstance(pointer, str)
    ):
        raise ApplicationError("Unsupported conversation record pointer", non_retryable=True)
    match = re.fullmatch(r"json:/\[(0|[1-9][0-9]*)\]", pointer)
    if match is None:
        raise ApplicationError("Unsupported conversation record pointer", non_retryable=True)
    try:
        return int(match.group(1))
    except ValueError:
        raise ApplicationError("Invalid conversation record index", non_retryable=True) from None


def select_conversation(rows: IO[bytes], selected: IO[bytes], index: int) -> int:
    """Copy every native row for one conversation from the complete retained ELT output.

    Inputs: complete NDJSON spool, empty destination spool and exact conversation index. Output:
    selected row count. Effects: scratch reads/writes only, one row in memory at a time. Original
    row bytes, branches, empty messages, tool records and native metadata remain unchanged.
    Malformed selectors, missing index metadata and absent conversations fail before any publish.
    """
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise ApplicationError("Invalid conversation record index", non_retryable=True)
    rows.seek(0)
    selected.seek(0)
    selected.truncate()
    count = 0
    for ordinal, line in enumerate(rows):
        try:
            row = json.loads(line)["record"]
            metadata = json.loads(row["native_metadata"])
            native_index = metadata["conversation_index"]
        except (ValueError, KeyError, TypeError):
            raise ApplicationError(
                "Retained template omitted conversation index metadata",
                non_retryable=True,
            ) from None
        if isinstance(native_index, bool) or not isinstance(native_index, int) or native_index < 0:
            raise ApplicationError(
                "Retained template emitted an invalid conversation index",
                non_retryable=True,
            )
        if native_index == index:
            selected.write(line)
            count += 1
        if ordinal % 1000 == 0:
            _beat({"selection_rows_scanned": ordinal, "selected_rows": count})
    if count == 0:
        raise ApplicationError(
            "Selected conversation is absent from retained template output",
            non_retryable=True,
        )
    selected.seek(0)
    return count


def context_record(ordinal: int, row: dict, complete: dict) -> ContextRecord:
    """Project one native ELT row into a context record, keeping every native column.

    Inputs: the row's ordinal and `record` object, and the server completion record. Output:
    the context record. Effects: none. Fields and metadata stay verbatim in `native`.
    """
    fields, metadata = json.loads(row["native_fields"]), json.loads(row["native_metadata"])
    native_time = fields.get("occurred_at")
    occurred = _occurred_at(native_time)
    raw_time = _raw_time(native_time)
    if "source_created_at" in fields:
        native_time = fields["source_created_at"]
        raw_time = str(native_time) if native_time is not None else None
        if type(native_time) in {int, float}:
            try:
                occurred = datetime.fromtimestamp(native_time, UTC)
            except (OverflowError, OSError, ValueError):
                occurred = None
        else:
            occurred = _occurred_at(native_time)
        if exact_time := row.get("native_number_lexemes", {}).get("/message/create_time"):
            raw_time = exact_time
    role_key = "role" if metadata.get("duckdb_template") == "claude_ai_export_json_v1" else "source_role"
    role = fields.get(role_key)
    return ContextRecord(
        native_id=f"/@duckdb/records/{ordinal}",
        ordinal=ordinal,
        locator={
            "kind": "derived_native_row",
            "record_ordinal": ordinal,
            "template_sha256": complete["template_sha256"],
            "native_metadata": metadata,
        },
        kind="duckdb." + str(fields.get("record_kind", "object")),
        content=fields.get("doc_text", fields.get("body")),
        role=role if isinstance(role, str) else None,
        # The retained templates emit the source's own timestamp as occurred_at.
        # Keep the raw value verbatim; parse it only when it is a valid ISO time.
        raw_time=raw_time,
        occurred_at=occurred,
        native={"elt_row": row, "identity_kind": "derived_row", "fields": fields},
    )


def digest_spool(rows: IO[bytes], complete: dict) -> tuple[str, int]:
    """Compute the generation digest and count from the spooled rows without keeping them.

    Inputs: the scratch file and completion record. Output: (sha256, count). Effects: one pass
    over the file, one row in memory at a time.
    """
    digest = RecordsDigest()
    for ordinal, (row, _) in enumerate(iter_rows(rows)):
        digest.add(context_record(ordinal, row, complete).model_dump(mode="json"))
        if ordinal % 1000 == 0:
            _beat({"digested_rows": ordinal})
    return digest.hexdigest(), digest.count


async def publish_spool(
    store, source, generation: Generation, rows: IO[bytes], complete: dict, progress: dict
) -> int:
    """Publish the spooled rows to Surreal in bounded immutable batches.

    Inputs: the store, source, generation and spool. Output: rows published. Effects: one
    ContextBatch write per BATCH_RECORDS rows or BATCH_BYTES of source rows. An empty successful
    extraction still records its generation; failures never do. Safe to retry: identical
    batches are idempotent.
    """
    batch: list[ContextRecord] = []
    batch_bytes = published = 0

    async def flush() -> None:
        nonlocal batch, batch_bytes, published
        await store.ingest_batch(ContextBatch(source=source, generation=generation, records=batch))
        published += len(batch)
        progress["published_rows"] = published
        batch, batch_bytes = [], 0

    for ordinal, (row, size) in enumerate(iter_rows(rows)):
        batch.append(context_record(ordinal, row, complete))
        batch_bytes += size
        if len(batch) >= BATCH_RECORDS or batch_bytes >= BATCH_BYTES:
            await flush()
    if batch or published == 0:
        await flush()
    return published


@activity.defn(name="duckdb_extract_context_activity")
async def extract_context(request: dict) -> dict:
    """Stream a pinned original through its retained template into Surreal, all columns kept.

    Inputs: source/template/generation refs. Outputs: generation/count/digest receipt.
    Effects: a version-pinned B2 GET streamed into one duckdb-elt POST (no size cap, no whole-file
    read), the NDJSON answer spooled to local disk, then immutable Surreal batches; heartbeats
    throughout. Never publishes a partial result: nothing reaches Surreal until the server's
    completion record and the local source SHA-256 agree. Choose the dedicated ELT path for any
    text extraction the orchestrator routes to a retained DuckDB template.
    """
    operation_key(request)
    endpoint = os.environ.get("PROPRIA_DUCKDB_ELT_URL", "").rstrip("/")
    token_file = os.environ.get("PROPRIA_DUCKDB_ELT_TOKEN_FILE", "")
    if not endpoint or not token_file:
        raise ApplicationError("Dedicated DuckDB is not configured", non_retryable=True)
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    progress: dict = {"stage": "extracting"}
    async with (
        graph_session(request["subject"]) as (store, _, _),
        _heartbeating(progress),
    ):
        source = await store.get_source(*args)
        if source is None or source.unit_id != request["unit_id"]:
            raise ApplicationError("Exact source/unit unavailable", non_retryable=True)
        if source.source_kind == "ai_conversation" and request["format"] not in AI_CHAT_TEMPLATES:
            raise ApplicationError(
                "AI source requires its retained native template", non_retryable=True
            )
        selected_index = conversation_index(source, request["format"])
        timeout = httpx.Timeout(
            connect=30.0, read=STALL_SECONDS, write=WRITE_STALL_SECONDS, pool=30.0
        )
        if source.source_kind == "ai_conversation" and (
            request["format"] == "chatgpt_json_array"
            or (request["format"] == "claude_ai_export_json" and source.metadata.get("archive_member"))
        ):
            from .native_elt import extract_native

            async with httpx.AsyncClient(timeout=timeout) as http:
                return await extract_native(
                    request,
                    store,
                    source,
                    http,
                    endpoint,
                    Path(token_file).read_text().strip(),
                    progress,
                )
        with (
            tempfile.TemporaryFile() as rows,
            tempfile.TemporaryFile() as selected_rows,
        ):
            async with httpx.AsyncClient(timeout=timeout) as http:
                server_token = Path(token_file).read_text().strip()
                async with PinnedSourceReader.configured(http).open(source) as original:
                    complete = await post_extract(
                        http,
                        endpoint,
                        server_token,
                        request["format"],
                        source.source_ref,
                        original,
                        rows,
                        progress,
                    )
            version = str(complete.get("duckdb_version", ""))
            if version.split(".", 1)[0] != ELT_MAJOR:
                raise ApplicationError(
                    f"Extraction server reports DuckDB {version or 'no version'}; "
                    f"this backend accepts any {ELT_MAJOR}.x. "
                    "Point PROPRIA_DUCKDB_ELT_URL at a 2.x server",
                    non_retryable=True,
                )
            if complete.get("source_sha256") != complete["sent_sha256"]:
                raise ApplicationError(
                    "Extraction source readback differs: server saw "
                    f"{complete.get('source_sha256')} but {complete['sent_sha256']} was sent",
                    non_retryable=True,
                )
            publish_rows = rows
            selection_metadata = {}
            if selected_index is not None:
                progress["stage"] = "selecting_conversation"
                select_conversation(rows, selected_rows, selected_index)
                publish_rows = selected_rows
                selection_metadata = {
                    "record_pointer": source.metadata["record_pointer"],
                    "conversation_index": selected_index,
                    "original_record_count": complete["rows_received"],
                }
            progress["stage"] = "digesting"
            digest, count = digest_spool(publish_rows, complete)
            generation = Generation(
                generation_id=request["generation_id"],
                parser_id="duckdb_structured_elt",
                parser_version="1.1.0" if selected_index is not None else "1.0.0",
                metadata={
                    "duckdb_version": version,
                    "template": request["format"],
                    "template_sha256": complete["template_sha256"],
                    "record_count": count,
                    "records_sha256": digest,
                    "source_sha256": complete["source_sha256"],
                    "source_bytes": complete["sent_bytes"],
                    "destination": "hosted_surreal",
                    "all_native_columns_preserved": True,
                    **selection_metadata,
                },
            )
            progress["stage"] = "publishing"
            await publish_spool(store, source, generation, publish_rows, complete, progress)
        return {
            "status": "verified",
            "generation_key": generation_key(*args, request["generation_id"]),
            "record_count": count,
            "sha256": digest,
            "duckdb_version": version,
        }


@activity.defn(name="duckdb_verify_context_activity")
async def verify_context(request: dict) -> dict:
    """Independently read every retained extraction row from a new Surreal connection.

    Inputs: exact source/output generation refs. Outputs: independently computed receipt with
    status "verified", or status "mismatch" and a message such as "verify mismatch: stored N vs
    extracted M". Effects: paged hosted reads only, folded into a running digest so a generation
    of any size verifies in constant memory (no row or byte cap); heartbeats per page. A mismatch
    does not raise: the stored rows stay readable and the caller records the message as a visible
    error. Choose after ELT persistence, never trust count alone.
    """
    operation_key(request)
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    async with graph_session(request["subject"]) as (store, _, _):
        source = await store.get_source(*args)
        generation = await store.get_generation(*args, request["generation_id"])
        if source is None or source.unit_id != request["unit_id"] or generation is None:
            return {
                "status": "mismatch",
                "message": "verify mismatch: the stored source, unit or generation for this "
                "selection is missing; re-run extraction",
            }
        digest, after = RecordsDigest(), -1
        while True:
            page = await store.list_records(
                *args, request["generation_id"], after_ordinal=after, limit=BATCH_RECORDS
            )
            for item in page["items"]:
                digest.add(item)
            _beat({"stage": "verifying", "verified_rows": digest.count})
            after = page["next_after_ordinal"]
            if after is None:
                break
        base = {
            "generation_key": generation_key(*args, request["generation_id"]),
            "record_count": digest.count,
            "sha256": digest.hexdigest(),
            "duckdb_version": generation.metadata.get("duckdb_version"),
        }
        stored_count = generation.metadata.get("record_count")
        if digest.count != stored_count:
            return {
                **base,
                "status": "mismatch",
                "message": (
                    f"verify mismatch: stored {stored_count} vs extracted {digest.count} records"
                ),
            }
        if digest.hexdigest() != generation.metadata.get("records_sha256"):
            return {
                **base,
                "status": "mismatch",
                "message": "verify mismatch: stored hash "
                f"{str(generation.metadata.get('records_sha256'))[:12]} "
                f"vs extracted {digest.hexdigest()[:12]}",
            }
        return {**base, "status": "verified"}


ACTIVITIES.extend([extract_context, verify_context])
