"""Extract one adopted native export into its Cell's configured primary storage.

Inputs: registered source/generation references from Go/Temporal. Outputs: exact
manifest and native-member read pins. Effects: ranged original reads and streamed
artifact writes; no server files, new membership, recursive extraction or evidence step.
Before intake, the existing archive reader continues to provide previews only.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import struct
import zipfile
from collections import Counter
from unicodedata import normalize
from urllib.parse import unquote, urlsplit

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from ..archive_members import RangedObjectFile
from ..gdrive_reader import DriveReader
from ..object_store import ObjectStore, configured_credentials
from .duckdb_context import _heartbeating
from .elt_rows_artifact import B2ContainerArtifact, existing_b2_client
from .studio_membership import package_members
from .synapse import operation_key
from .synapse_activity import graph_session

READ_BYTES = 1024 * 1024
DIRECTORY_BYTES = 64 * 1024 * 1024
MANIFEST_BYTES = 64 * 1024 * 1024
CONTRACT = "container-studio.extracted-package/v1"


def check_zip_directory(raw: io.RawIOBase) -> None:
    """Bound ZIP directory allocation before the standard reader indexes members.

    Input: pinned range reader. Output: none. Effects: one bounded tail read.
    The existing Go directory guard runs at detection too. Unsupported multi-disk
    and ZIP64 exports fail explicitly instead of allocating an unbounded index.
    """
    raw.seek(0, 2)
    size = raw.tell()
    raw.seek(max(0, size - 65557))
    tail = raw.read(65557)
    offset = tail.rfind(b"PK\x05\x06")
    if offset < 0 or offset + 22 > len(tail):
        raise ValueError("ZIP directory terminator is unavailable")
    disk, directory_disk, disk_count, count, length, start, comment = struct.unpack_from(
        "<4H2IH", tail, offset + 4
    )
    if offset + 22 + comment != len(tail):
        raise ValueError("ZIP directory terminator or comment is invalid")
    if (
        disk
        or directory_disk
        or disk_count != count
        or count == 65535
        or length == 0xFFFFFFFF
        or start == 0xFFFFFFFF
    ):
        raise ValueError("ZIP64 or multi-disk export needs its supported streaming reader")
    if length > DIRECTORY_BYTES or start + length > size - len(tail) + offset:
        raise ValueError("ZIP central directory exceeds its allocation budget or original bounds")


def member_plan(archive: zipfile.ZipFile, selected: str, expected_size: int) -> list:
    """Validate all member paths before any B2 write, without changing package membership.

    Inputs: opened ZIP and detected native-member locator. Output: original entries
    in directory order. Effects: none. Duplicate names retain distinct ordinals;
    the selected native member must be unambiguous and have its detected size.
    """
    from propria_containerkit.paths import safe_key

    entries = archive.infolist()
    chosen = []
    for entry in entries:
        name = entry.filename[:-1] if entry.is_dir() else entry.filename
        safe_key(name)
        if "\\" in name or any(ord(c) < 32 for c in name):
            raise ValueError("Archive member requires a canonical relative path")
        if entry.flag_bits & 1:
            raise ValueError("Encrypted archive member requires an explicit supported reader")
        if not entry.is_dir() and entry.filename == selected:
            chosen.append(entry)
    if len(chosen) != 1 or chosen[0].file_size != expected_size:
        raise ValueError("Native archive member differs from the detected exact selection")
    return entries


def extraction_member_paths(entries: list[zipfile.ZipInfo]) -> dict[int, str]:
    """Keep native names; retain exact duplicate and file/directory variants separately."""
    files = [(ordinal, entry.filename) for ordinal, entry in enumerate(entries) if not entry.is_dir()]
    keys = {ordinal: normalize("NFC", path).casefold() for ordinal, path in files}
    counts = Counter(keys.values())
    directories = set()
    for entry in entries:
        segments = normalize("NFC", entry.filename).casefold().split("/")
        directories.update("/".join(segments[:i]) for i in range(1, len(segments)))
    return {
        ordinal: (
            f"Extracted/.variants/{ordinal}/{path}"
            if counts[keys[ordinal]] > 1 or keys[ordinal] in directories
            or keys[ordinal].split("/", 1)[0] == ".variants"
            else f"Extracted/{path}"
        )
        for ordinal, path in files
    }


async def read_manifest(
    writer: B2ContainerArtifact, expected: dict, *, package_layout: bool = False,
    pinned_version: str | None = None,
) -> dict | None:
    """Reopen a completed extraction manifest for idempotent retries; never read member bodies.

    Inputs: manifest destination and immutable original selection. Output: existing
    reference-only receipt or None. Effects: bounded B2 metadata/manifest reads and
    exact-version HEADs. Missing or differing output fails explicitly.
    """
    from propria_containerkit.locations import primary_storage_scheme

    pin = {"VersionId": pinned_version} if pinned_version else {}
    try:
        head = await asyncio.to_thread(
            writer.client.head_object, Bucket=writer.bucket, Key=writer.key, **pin
        )
    except FileNotFoundError:
        return None
    except Exception as error:
        if str(getattr(error, "response", {}).get("Error", {}).get("Code")) in {
            "404",
            "NoSuchKey",
            "NotFound",
        }:
            return None
        raise
    version, size = head.get("VersionId"), head.get("ContentLength")
    if (
        not version or (pinned_version and pinned_version != version)
        or type(size) is not int or not 0 <= size <= MANIFEST_BYTES
    ):
        raise ValueError("Extracted package manifest has no bounded exact version")
    answer = await writer.call(
        "get_object", Bucket=writer.bucket, Key=writer.key, VersionId=version
    )
    body = answer["Body"]
    try:
        data = await asyncio.to_thread(body.read, size + 1)
    finally:
        await asyncio.to_thread(body.close)
    if answer.get("VersionId") != version or len(data) != size:
        raise ValueError("Extracted package manifest readback differs")
    manifest = json.loads(data)
    selection = manifest.get("selection")
    if package_layout and isinstance(selection, dict):
        # The same immutable archive can feed multiple processing generations.
        selection = {**selection, "generation_id": expected["generation_id"]}
    if manifest.get("contract") != CONTRACT or selection != expected:
        raise ValueError(
            "Existing extraction manifest belongs to a different immutable source selection"
        )
    for entry in manifest["members"]:
        if entry["directory"]:
            continue
        ref = entry["output"]
        destination = await writer.call(
            "head_object",
            Bucket=ref["bucket"],
            Key=ref["key"],
            VersionId=ref["provider_version_id"],
        )
        if (
            destination.get("VersionId") != ref["provider_version_id"]
            or destination.get("ContentLength") != ref["byte_length"]
        ):
            raise ValueError("Extracted member version or size differs from the manifest")
    return extraction_receipt(
        manifest,
        {
            "source_ref": f"{primary_storage_scheme()}://{writer.bucket}/{writer.key}",
            "bucket": writer.bucket,
            "key": writer.key,
            "provider_version_id": version,
            "byte_length": size,
            "sha256": hashlib.sha256(data).hexdigest(),
        },
    )


def extraction_receipt(manifest: dict, ref: dict) -> dict:
    """Return only exact read references and counts to Temporal, excluding extracted text."""
    chosen = next(
        e
        for e in manifest["members"]
        if not e["directory"] and e["path"] == manifest["selection"]["archive_member"]
    )
    return {
        "contract": CONTRACT,
        "manifest_ref": ref,
        "input_ref": chosen["output"],
        "archive_member": chosen["path"],
        "file_count": sum(not e["directory"] for e in manifest["members"]),
        "disk_staging": False,
    }


def manifest_destination(client, container_id: str, source, request: dict, *, package_folder=None):
    """Derive a retry-stable manifest locator from immutable original and generation refs."""
    selection = {
        k: request[k]
        for k in ("matter_id", "unit_id", "occurrence_id", "version_id", "generation_id")
    }
    selection.update(
        source_ref=source.source_ref,
        provider_version_id=source.provider_version_id,
        byte_length=source.metadata["byte_length"],
        archive_member=source.metadata["archive_member"],
        archive_member_bytes=source.metadata["archive_member_bytes"],
    )
    operation = hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest()
    writer = B2ContainerArtifact(
        client,
        container_id,
        source.unit_id,
        request["generation_id"],
        area="extracted",
        operation_ref=operation,
        package_folder=package_folder,
        relative_name=".PACK/extraction.json" if package_folder is not None else "manifest.json",
        content_type="application/json",
    )
    return writer, selection, operation


async def verify_prepared(client, source, request: dict, prepared: dict) -> None:
    """Independently read a completed extraction manifest, with no extraction side effect.

    Inputs: original/generation refs and the prior Activity's compact receipt.
    Output: none. Effects: B2 manifest/version metadata reads. Pick in ELT before
    opening its materialized input; extraction remains its own Temporal Activity.
    """
    from .elt_rows_artifact import resolve_home_folder

    await resolve_home_folder(source.metadata["container_id"])
    writer, selection, _ = manifest_destination(
        client, source.metadata["container_id"], source, request
    )
    ref = (prepared.get("manifest_ref") if isinstance(prepared, dict) else None) or {}
    package_layout = ref.get("key") != writer.key
    if package_layout:
        listing = await package_members(source.unit_id)
        if listing and listing["container_id"] == source.metadata["container_id"] and listing.get("package_folder"):
            writer, selection, _ = manifest_destination(
                client, listing["container_id"], source, request,
                package_folder=listing["package_folder"],
            )
    version = ref.get("provider_version_id")
    if (
        not version or ref.get("key") != writer.key or ref.get("bucket") != writer.bucket
        or await read_manifest(writer, selection, package_layout=package_layout, pinned_version=version) != prepared
    ):
        raise ApplicationError(
            "Prepared native input differs from its extraction manifest", non_retryable=True
        )


async def _materialize_archive(request: dict) -> dict:
    """Stream every member of one adopted export ZIP to its existing B2 container home.

    Inputs: authenticated source/generation references from the Go child workflow.
    Output: manifest/native-input pins, never bodies. Effects: immutable output
    objects under that container only. Keeps the complete original ZIP and one
    adopted package; retries reuse a verified completed manifest. Choose after
    native archive detection and source registration, before retained DuckDB ELT.
    """
    operation_key(request)
    progress = {"stage": "extracting_selected_package", "files": 0, "bytes": 0}
    async with graph_session(request["subject"]) as (store, _, _), _heartbeating(progress):
        source = await store.get_source(
            *(request[k] for k in ("matter_id", "occurrence_id", "version_id"))
        )
        if (
            source is None
            or source.unit_id != request["unit_id"]
            or source.source_kind != "ai_conversation"
        ):
            raise ApplicationError(
                "Exact adopted AI export source is unavailable", non_retryable=True
            )
        listing = await package_members(source.unit_id)
        if not listing or listing["container_id"] != source.metadata.get("container_id"):
            raise ApplicationError(
                "Package is no longer adopted by this container", non_retryable=True
            )
        if not any(
            member["path"] == source.metadata.get("path")
            and member["source_ref"] == source.source_ref
            and member["b2_version"] == source.provider_version_id
            for member in listing["members"]
        ):
            raise ApplicationError(
                "The saved archive location differs from the current Studio placement. Open a new run from the Package.",
                non_retryable=True,
            )
        selected, selected_size = (
            source.metadata.get("archive_member"),
            source.metadata.get("archive_member_bytes"),
        )
        if not isinstance(selected, str) or type(selected_size) is not int or selected_size < 0:
            raise ApplicationError(
                "Detected native archive member and size are required", non_retryable=True
            )
        size = source.metadata.get("byte_length")
        if type(size) is not int or size < 0:
            raise ApplicationError(
                "Original ZIP requires its exact byte length", non_retryable=True
            )
        from .elt_rows_artifact import resolve_home_folder

        await resolve_home_folder(listing["container_id"], listing.get("home_folder"))
        client = existing_b2_client()
        manifest_writer, selection, operation = manifest_destination(
            client, listing["container_id"], source, request
        )
        writer_args = (client, listing["container_id"], source.unit_id, request["generation_id"])
        if existing := await read_manifest(manifest_writer, selection):
            return existing
        package_folder = listing.get("package_folder")
        if package_folder is not None:
            manifest_writer, selection, operation = manifest_destination(
                client, listing["container_id"], source, request, package_folder=package_folder,
            )
            if existing := await read_manifest(manifest_writer, selection, package_layout=True):
                return existing
        # The exact URI and immutable version above already matched Studio's current placement.
        # Discovery roots describe incoming files and do not authorize reads of placed archives.
        location = urlsplit(source.source_ref)
        scheme, bucket = location.scheme, location.netloc
        key = unquote(location.path.removeprefix("/"))
        version = source.provider_version_id
        if not version or version == "null":
            raise ValueError("The placed archive requires an exact provider revision")
        with httpx.Client(timeout=httpx.Timeout(120, connect=20), follow_redirects=False) as http:
            credentials = configured_credentials(scheme)
            if scheme == "gdrive":
                pinned = await asyncio.to_thread(
                    DriveReader(credentials).get_object,
                    Bucket=bucket, Key=key, VersionId=version,
                )
                original = pinned["Body"]
                if pinned["VersionId"] != version or pinned["ContentLength"] != size:
                    original.close()
                    raise ValueError("The Drive archive differs from its saved revision or size")
            else:
                original = RangedObjectFile(
                    ObjectStore(credentials, bucket, http), key, size, http, version_id=version,
                )
            try:
                await asyncio.to_thread(check_zip_directory, original)
                archive = await asyncio.to_thread(zipfile.ZipFile, original)
            except BaseException:
                original.close()
                raise
            try:
                entries = member_plan(archive, selected, selected_size)
                output_paths = extraction_member_paths(entries) if package_folder is not None else {}
                members = []
                for ordinal, entry in enumerate(entries):
                    record = {
                        "ordinal": ordinal,
                        "path": entry.filename,
                        "directory": entry.is_dir(),
                        "expanded_bytes": entry.file_size,
                        "crc32": entry.CRC,
                    }
                    if not entry.is_dir():
                        writer = B2ContainerArtifact(
                            *writer_args,
                            area="extracted",
                            operation_ref=operation,
                            package_folder=package_folder,
                            relative_name=output_paths.get(ordinal, f"members/{ordinal}/{entry.filename}"),
                        )
                        handle = await asyncio.to_thread(archive.open, entry)
                        try:
                            while piece := await asyncio.to_thread(handle.read, READ_BYTES):
                                await writer.write(piece)
                                progress["bytes"] += len(piece)
                        finally:
                            await asyncio.to_thread(handle.close)
                        if writer.byte_length != entry.file_size:
                            raise ValueError("Expanded member size differs from its ZIP directory")
                        record["output"] = await writer.finish()
                        progress["files"] += 1
                    members.append(record)
                manifest = {
                    "contract": CONTRACT,
                    "selection": selection,
                    "members": members,
                    "original_retained": True,
                    "disk_staging": False,
                }
                for piece in json.JSONEncoder(ensure_ascii=False, allow_nan=False).iterencode(
                    manifest
                ):
                    await manifest_writer.write(piece.encode())
                await manifest_writer.finish()
                receipt = await read_manifest(manifest_writer, selection)
                if receipt is None:
                    raise ApplicationError(
                        "Completed extraction manifest is not visible; retry its exact selection"
                    )
                return receipt
            finally:
                await asyncio.to_thread(archive.close)
                original.close()


@activity.defn(name="package_materialize_archive_activity")
async def materialize_archive(request: dict) -> dict:
    """Extract an adopted ZIP to primary storage and return exact manifest/native input refs.

    Inputs: authenticated original/generation refs from the existing Go workflow.
    Output: compact version-pinned receipt, never bodies. Effects: ranged source reads
    and artifact writes, with no disk, membership or evidence change.
    Choose after native detection/registration; invalid archives fail explicitly
    without retrying them as network failures or discarding their originals.
    """
    try:
        return await _materialize_archive(request)
    except (ValueError, zipfile.BadZipFile, NotImplementedError) as error:
        raise ApplicationError(
            f"Selected export extraction failed: {error}", non_retryable=True
        ) from None
