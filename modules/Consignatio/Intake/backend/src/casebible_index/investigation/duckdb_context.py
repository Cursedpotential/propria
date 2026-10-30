"""Run retained ELT templates on dedicated DuckDB and persist native rows in Surreal.

Inputs: exact registered original refs, template and output generation. Outputs: compact
verified receipts. Effects: pinned B2 reads, dedicated ELT request, immutable hosted
context writes. No parser rewrite, PG DuckDB execution or sidecars beside originals.
"""

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.models import ContextBatch, ContextRecord, Generation
from ..context.sources import PinnedSourceReader
from ..context.store import generation_key
from .synapse import canonical, operation_key
from .synapse_activity import graph_session

ACTIVITIES = []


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


def records_digest(records: list[dict]) -> str:
    """Digest exact stored row envelopes in source order; no I/O or source-admission gate."""
    return hashlib.sha256(canonical(records).encode()).hexdigest()


@activity.defn(name="duckdb_extract_context_activity")
async def extract_context(request: dict) -> dict:
    """Extract a pinned original remotely and retain every native output column in Surreal.

    Inputs: LIVE source/template/generation refs. Outputs: generation/count/digest receipt.
    Effects: network reads/extraction and immutable batches; never publish partial queries.
    Choose the dedicated ELT path while existing parser selection remains unchanged.
    """
    operation_key(request)
    if request.get("mode") != "LIVE":
        raise ApplicationError("LIVE extraction required", non_retryable=True)
    endpoint = os.environ.get("PROPRIA_DUCKDB_ELT_URL", "").rstrip("/")
    token_file = os.environ.get("PROPRIA_DUCKDB_ELT_TOKEN_FILE", "")
    if not endpoint or not token_file:
        raise ApplicationError("Dedicated DuckDB is not configured", non_retryable=True)
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    async with graph_session(request["subject"]) as (store, _, _):
        source = await store.get_source(*args)
        if source is None or source.unit_id != request["unit_id"]:
            raise ApplicationError("Exact source/unit unavailable", non_retryable=True)
        if source.source_kind == "ai_conversation" and request["format"] not in {
            "chatgpt_json_array",
            "chatgpt_json_array_legacy",
            "claude_ai_export_json",
        }:
            raise ApplicationError(
                "AI source requires its retained native template", non_retryable=True
            )
        async with httpx.AsyncClient(timeout=240) as http:
            raw = await PinnedSourceReader.configured(http).read(
                source, maximum_bytes=16 * 1024 * 1024
            )
            token = Path(token_file).read_text().strip()
            headers = {
                "Authorization": "Bearer " + token,
                "X-Propria-Template": request["format"],
                "X-Propria-Source-Locator": source.source_ref,
                "Content-Type": "application/octet-stream",
            }
            rows, complete, received = [], None, 0
            async with http.stream(
                "POST", endpoint + "/extract", content=raw, headers=headers
            ) as response:
                if response.status_code != 200:
                    raise ApplicationError(
                        f"Dedicated retained-template execution failed: HTTP {response.status_code}"
                    )
                async for line in response.aiter_lines():
                    received += len(line.encode())
                    if received > 32 * 1024 * 1024:
                        raise ApplicationError(
                            "Extraction output exceeds bound", non_retryable=True
                        )
                    item = json.loads(line)
                    if "record" in item:
                        rows.append(item["record"])
                    else:
                        complete = item
            if (
                not complete
                or complete.get("complete") is not True
                or complete.get("count") != len(rows)
            ):
                raise ApplicationError("Incomplete extraction; no result published")
            if (
                complete.get("duckdb_version") != "2.0.0"
                or complete.get("source_sha256") != hashlib.sha256(raw).hexdigest()
            ):
                raise ApplicationError(
                    "Extraction engine/source readback differs", non_retryable=True
                )
        records = []
        for ordinal, row in enumerate(rows):
            fields, metadata = json.loads(row["native_fields"]), json.loads(row["native_metadata"])
            record = ContextRecord(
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
                # The retained templates emit the source's own timestamp as occurred_at.
                # Keep the raw value verbatim; parse it only when it is a valid ISO time.
                raw_time=_raw_time(fields.get("occurred_at")),
                occurred_at=_occurred_at(fields.get("occurred_at")),
                native={"elt_row": row, "identity_kind": "derived_row", "fields": fields},
            )
            records.append(record)
        payloads = [r.model_dump(mode="json") for r in records]
        digest = records_digest(payloads)
        generation = Generation(
            generation_id=request["generation_id"],
            parser_id="duckdb_structured_elt",
            parser_version="1.0.0",
            metadata={
                "duckdb_version": "2.0.0",
                "template": request["format"],
                "template_sha256": complete["template_sha256"],
                "record_count": len(records),
                "records_sha256": digest,
                "source_sha256": complete["source_sha256"],
                "destination": "hosted_surreal",
                "all_native_columns_preserved": True,
            },
        )
        # Empty successful extraction still records its generation; failures never do.
        for start in range(0, max(1, len(records)), 500):
            await store.ingest_batch(
                ContextBatch(
                    source=source, generation=generation, records=records[start : start + 500]
                )
            )
        return {
            "status": "verified",
            "generation_key": generation_key(*args, request["generation_id"]),
            "record_count": len(records),
            "sha256": digest,
            "duckdb_version": "2.0.0",
        }


@activity.defn(name="duckdb_verify_context_activity")
async def verify_context(request: dict) -> dict:
    """Independently read every retained extraction row from a new Surreal connection.

    Inputs: exact source/output generation refs. Outputs: independently computed receipt.
    Effects: paged hosted reads only; choose after ELT persistence, never trust count alone.
    """
    operation_key(request)
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    async with graph_session(request["subject"]) as (store, _, _):
        source = await store.get_source(*args)
        generation = await store.get_generation(*args, request["generation_id"])
        if source is None or source.unit_id != request["unit_id"] or generation is None:
            raise ApplicationError("Stored extraction selection differs", non_retryable=True)
        rows, after = [], -1
        while True:
            page = await store.list_records(
                *args, request["generation_id"], after_ordinal=after, limit=500
            )
            rows.extend(page["items"])
            if len(rows) > 50000 or len(canonical(rows).encode()) > 64 * 1024 * 1024:
                raise ApplicationError(
                    "Stored extraction exceeds verification bound", non_retryable=True
                )
            after = page["next_after_ordinal"]
            if after is None:
                break
        digest = records_digest(rows)
        if digest != generation.metadata.get("records_sha256") or len(
            rows
        ) != generation.metadata.get("record_count"):
            raise ApplicationError("Stored native extraction rows differ", non_retryable=True)
        return {
            "status": "verified",
            "generation_key": generation_key(*args, request["generation_id"]),
            "record_count": len(rows),
            "sha256": digest,
            "duckdb_version": generation.metadata["duckdb_version"],
        }


ACTIVITIES.extend([extract_context, verify_context])
