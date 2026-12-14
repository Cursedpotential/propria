"""Process an adopted image and its Takeout companion through Intake Context."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path, PurePosixPath

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..context.models import ContextBatch, ContextRecord, Generation, SourceVersion
from ..context.sources import PinnedSourceReader
from ..gdrive_store import GDriveCredentials, GoogleDriveStore, parse_version_id
from ..photo_metadata import read_photo_metadata
from .duckdb_context import _heartbeating, records_digest
from .package_process import member_occurrence_id
from .synapse_activity import graph_session

PARSER_ID = "intake.photo_metadata"
PARSER_VERSION = "1"
IMAGE_LIMIT = 32 * 1024 * 1024
SIDECAR_LIMIT = 1024 * 1024


def _fail(message: str) -> ApplicationError:
    return ApplicationError(message, non_retryable=True, type="PhotoMetadataInput")


def _pin(member: dict) -> dict:
    return {
        "member_id": member["member_id"],
        "path": member["path"],
        "source_ref": member["source_ref"],
        "provider_version_id": member["b2_version"],
        "byte_length": member["byte_length"],
    }


async def _read_member(reader: PinnedSourceReader, source: SourceVersion, member: dict, write, limit: int) -> None:
    size = member["byte_length"]
    if type(size) is not int or not 0 < size <= limit:
        raise _fail("Image or sidecar is empty or exceeds the photo metadata read budget")
    scheme, bucket, key, version, _ = reader.validate(source)
    if not version:
        raise _fail("Photo metadata requires an exact provider version")
    received = 0

    async def copy(windows):
        nonlocal received
        async for window in windows:
            received += len(window)
            if received > size:
                raise _fail("Photo source read exceeds the pinned member length")
            write(window)

    credentials = reader.credentials(scheme)
    if isinstance(credentials, GDriveCredentials):
        _, revision = parse_version_id(version)
        if not revision:
            raise _fail("Photo metadata requires a native Drive revision")
        objects = GoogleDriveStore(credentials, bucket, reader.client)
        await copy(objects.stream(key, version_id=version, window_bytes=65536))
    else:
        async with reader.open(source) as response:
            await copy(response.aiter_raw(65536))
    if received != size:
        raise _fail("Photo source read differs from the pinned member length")


async def _extract(request: dict, source: SourceVersion) -> tuple[ContextRecord, str]:
    image = request["member"]
    registered = source.metadata.get("package_member_metadata") or {}
    if (
        image["membership_revision"] != registered.get("membership_revision")
        or image["path"] != source.metadata.get("path")
        or image["source_ref"] != source.source_ref
        or image["b2_version"] != source.provider_version_id
        or source.metadata.get("record_pointer")
        or source.metadata.get("archive_member")
        or source.metadata.get("byte_length") != image["byte_length"]
    ):
        raise _fail("Photo must be the pinned whole member in the adopted Package")
    sidecars = image.get("photo_sidecars") or []
    sidecar_status = "ambiguous" if len(sidecars) > 1 else "missing"
    path = PurePosixPath(image["path"])
    sidecar_bytes = None
    async with httpx.AsyncClient(timeout=60) as client:
        reader = PinnedSourceReader.configured(client)
        if len(sidecars) == 1:
            companion = sidecars[0]
            if companion.get("record_pointer"):
                raise _fail("The discovered sidecar is not a whole Package member")
            sidecar_source = SourceVersion(
                matter_id=source.matter_id,
                unit_id=source.unit_id,
                occurrence_id=member_occurrence_id(source.unit_id, companion["path"]),
                version_id=companion["b2_version"],
                source_ref=companion["source_ref"],
                provider_version_id=companion["b2_version"],
                source_kind="document",
                attribution="unknown",
            )
            buffer = bytearray()
            await _read_member(reader, sidecar_source, companion, buffer.extend, SIDECAR_LIMIT)
            sidecar_bytes = bytes(buffer)
            sidecar_status = "read"
        with tempfile.TemporaryDirectory(prefix="intake-photo-", dir="/dev/shm") as scratch:
            local_image = Path(scratch) / ("original" + path.suffix)
            with local_image.open("wb") as output:
                await _read_member(reader, source, image, output.write, IMAGE_LIMIT)
            metadata = await asyncio.to_thread(read_photo_metadata, local_image, path.name, sidecar_bytes)

    if sidecar_status == "ambiguous":
        metadata["notes"].append("Multiple companion JSON members match the image")
    capture = metadata["capture_time"]
    preferred = capture["preferred"]
    summary = f"Capture time: {capture['status']}"
    if preferred is not None:
        summary = f"Capture time: {preferred['value']} ({preferred['field']})"
    record = ContextRecord(
        native_id="photo-metadata",
        ordinal=0,
        locator={"kind": "whole_file", "path": image["path"]},
        kind="image_metadata",
        content=summary,
        native={
            "image": _pin(image),
            "sidecars": [_pin(m) for m in sidecars],
            "sidecar_status": sidecar_status,
            "metadata": metadata,
        },
    )
    needs_review = (
        metadata["notes"]
        or capture["status"] == "unresolved"
        or metadata["location"]["status"] == "unresolved"
    )
    return record, "partial" if needs_review else "complete"


@activity.defn(name="package_photo_metadata_activity")
async def extract_photo_context(request: dict) -> dict:
    """Read the exact image and companion. Save one immutable Context record."""
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    generation_id = request["generation_id"]
    async with graph_session(request["subject"]) as (store, _, _), _heartbeating({"stage": "photo_metadata"}):
        source = await store.get_source(*args)
        if source is None or source.unit_id != request["unit_id"] or source.source_kind != "image":
            raise _fail("Exact registered image source is unavailable")
        existing = await store.get_generation(*args, generation_id)
        if existing is not None:
            if (
                existing.parser_id != PARSER_ID
                or existing.parser_version != PARSER_VERSION
                or existing.metadata.get("membership_revision") != request["membership_revision"]
            ):
                raise _fail("Saved photo generation belongs to a different processing contract")
            return {"record_count": 1}
        record, coverage = await _extract(request, source)
        generation = Generation(
            generation_id=generation_id,
            parser_id=PARSER_ID,
            parser_version=PARSER_VERSION,
            metadata={
                "membership_revision": request["membership_revision"],
                "coverage": coverage,
                "records_sha256": records_digest([record.model_dump(mode="json")]),
            },
        )
        await store.ingest_batch(ContextBatch(source=source, generation=generation, records=[record]))
    return {"record_count": 1}


@activity.defn(name="package_verify_photo_metadata_activity")
async def verify_photo_context(request: dict) -> dict:
    """Read back the stored generation independently before the worker serves it."""
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id", "generation_id")]
    async with graph_session(request["subject"]) as (store, _, _):
        generation = await store.get_generation(*args)
        if (
            generation is None
            or generation.parser_id != PARSER_ID
            or generation.parser_version != PARSER_VERSION
            or generation.metadata.get("membership_revision") != request["membership_revision"]
        ):
            raise _fail("Photo metadata generation could not be read back")
        result = await store.list_records(*args, after_ordinal=-1, limit=2)
        items = result["items"]
        if len(items) != 1 or records_digest(items) != generation.metadata.get("records_sha256"):
            raise _fail("Photo metadata generation differs from its stored readback digest")
        partial = generation.metadata["coverage"] == "partial"
    return {
        "record_count": 1,
        "status": "partial" if partial else "verified",
        "message": "See the metadata record for the incomplete fields" if partial else "",
    }
