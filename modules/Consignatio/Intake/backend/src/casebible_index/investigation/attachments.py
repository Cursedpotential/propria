"""Publish streamed SBV artifacts as verified binary chunks in hosted SurrealFS.

Inputs: authenticated source selection, artifact metadata and bounded binary chunks.
Outputs: immutable manifests and exact-byte/range streams; also verifies b2_beside_source locators.
Effects: existing hosted SurrealDB only; original B2 objects and source-adjacent folders are never modified.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from surrealdb import RecordID

from ..identity import Identity, caller
from .synapse import canonical
from .synapse_activity import graph_session
from .synapse_api import Selection
from .unit_catalog import SCOPE, identity

CHUNK_BYTES = 1024 * 1024
REPRESENTATION = "surrealfs-chunk-manifest-v1"
router = APIRouter(prefix="/context/attachments", tags=["context-attachments"])
Caller = Annotated[Identity, Depends(caller)]


class Begin(BaseModel):
    """Bind one decoded attachment or raw record to its exact source generation.

    Inputs: source refs and SBV part coordinates. Outputs: validated descriptor.
    Effects: none; names and MIME are source claims, not filesystem destinations.
    """

    model_config = ConfigDict(extra="forbid")
    selection: Selection
    kind: Literal["raw_record", "attachment"]
    parent_native_id: str = Field(min_length=1, max_length=4096)
    attachment_ordinal: int = Field(ge=0, strict=True)
    original_name: str = Field(default="", max_length=4096)
    mime: str = Field(default="", max_length=512)
    byte_count: int = Field(ge=0, strict=True)


class Complete(BaseModel):
    """Request publication only after the complete decoded stream was transferred.

    Inputs: binary digest, length and chunk count. Output: verification contract.
    Effects: none; the server independently reopens every binary chunk.
    """

    model_config = ConfigDict(extra="forbid")
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=0, strict=True)
    chunk_count: int = Field(ge=0, strict=True)


def root(binding, attachment_id: str) -> str:
    """Resolve an opaque attachment ID under the bound actor's own SurrealFS home.

    Inputs: binding and validated hex ID. Output: private path. Effects: none;
    original names never become write paths or allow traversal.
    """
    if not re.fullmatch(r"[a-f0-9]{64}", attachment_id):
        raise HTTPException(404, "Attachment unavailable")
    return f"/home/{binding.actor}/intake_attachments/{attachment_id}"


async def document(fs, path: str) -> dict:
    """Read one existing manifest, never silently repair a missing artifact.

    Inputs: subject-bound path. Output: JSON descriptor. Effects: hosted read only.
    Choose for retries and cold reopen; missing and invalid states remain failures.
    """
    if not await fs.exists(path):
        raise HTTPException(404, "Attachment publication is unavailable")
    return json.loads(await fs.read_text(path))


@asynccontextmanager
async def session(subject: str, selection: Selection | None = None):
    """Open real hosted storage and validate unit/source ownership for writes.

    Inputs: subject and optional exact selection. Outputs: store/fs/binding.
    Effects: scoped reads; no database creation, alternate storage or source mutation.
    """
    async with graph_session(subject) as (store, fs, binding):
        if selection is not None:
            key = identity([SCOPE, selection.matter_id, selection.unit_id])
            rows = await store._query("SELECT payload_json FROM ONLY $id;",
                                      {"id": RecordID("context_unit_catalog", key)})
            if not rows[0]:
                raise HTTPException(404, "Source unit is unavailable in the selected scope")
            unit = json.loads(rows[0]["payload_json"])
            sources = [v["source"] for v in unit.get("versions", {}).values()]
            sources += [m["source"] for m in (unit.get("declaration") or {}).get("members", [])
                        if m.get("source")]
            if not any(s.get("occurrence_id") == selection.occurrence_id and
                       s.get("version_id") == selection.version_id for s in sources):
                raise HTTPException(404, "Exact source version is outside this unit")
            source = await store.get_source(selection.matter_id, selection.occurrence_id,
                                            selection.version_id)
            if source is None or source.unit_id != selection.unit_id:
                raise HTTPException(404, "Registered source binding differs")
        yield store, fs, binding


@router.post("/begin")
async def begin(payload: Begin, who: Caller) -> dict:
    """Reserve one source-position artifact with deterministic retry identity.

    Inputs: SBV metadata and exact source refs. Output: ID and fixed transfer size.
    Effects: add-only private descriptor; no bytes are considered published yet.
    """
    subject = who.subject
    async with session(subject, payload.selection) as (_, fs, binding):
        key = identity([REPRESENTATION, binding.actor, canonical(payload.selection.model_dump()),
                        payload.kind, payload.parent_native_id, str(payload.attachment_ordinal)])
        path = root(binding, key) + "/descriptor.json"
        text = canonical(payload.model_dump())
        if await fs.exists(path):
            if await fs.read_text(path) != text:
                raise HTTPException(409, "Retried artifact metadata differs")
        else:
            await fs.write_text(path, text)
        if await fs.read_text(path) != text:
            raise HTTPException(503, "Artifact descriptor readback differs")
        return {"attachment_id": key, "chunk_bytes": CHUNK_BYTES}


@router.put("/{attachment_id}/chunks/{index}")
async def put_chunk(attachment_id: str, index: int, request: Request, who: Caller) -> dict:
    """Write one exact binary chunk and independently read its bytes back.

    Inputs: subject-bound ID/index and at most one MiB. Output: index/length/SHA.
    Effects: add-only SurrealFS binary write; conflicting retries never overwrite.
    """
    subject = who.subject
    raw = bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw) > CHUNK_BYTES:
            raise HTTPException(413, "Artifact chunk exceeds one MiB")
    data = bytes(raw)
    async with session(subject) as (_, fs, binding):
        directory = root(binding, attachment_id)
        descriptor = await document(fs, directory + "/descriptor.json")
        count = descriptor["byte_count"]
        if not 0 <= index < (count + CHUNK_BYTES - 1) // CHUNK_BYTES:
            raise HTTPException(422, "Artifact chunk index is outside the declared file")
        if len(data) != min(CHUNK_BYTES, count - index * CHUNK_BYTES):
            raise HTTPException(422, "Artifact chunk length differs")
        path = f"{directory}/chunks/{index:08d}.bin"
        if await fs.exists(path):
            if await fs.read_bytes(path) != data:
                raise HTTPException(409, "Retried artifact chunk differs")
        else:
            await fs.write_bytes(path, data)
        if await fs.read_bytes(path) != data:
            raise HTTPException(503, "Artifact chunk readback differs")
        return {"index": index, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


async def verify_chunks(fs, directory: str, expected: Complete) -> list[dict]:
    """Verify a complete binary stream in bounded memory from stored chunk bytes.

    Inputs: expected digest/length/count. Output: independently computed chunk index.
    Effects: hosted reads; choose before publication and for cold verification.
    """
    if expected.chunk_count != (expected.byte_count + CHUNK_BYTES - 1) // CHUNK_BYTES:
        raise HTTPException(409, "Artifact completion count differs")
    digest, size, chunks = hashlib.sha256(), 0, []
    for index in range(expected.chunk_count):
        path = f"{directory}/chunks/{index:08d}.bin"
        if not await fs.exists(path):
            raise HTTPException(409, "Artifact stream is incomplete")
        data = await fs.read_bytes(path)
        if len(data) != min(CHUNK_BYTES, expected.byte_count - size):
            raise HTTPException(409, "Stored artifact chunk length differs")
        digest.update(data)
        size += len(data)
        chunks.append({"index": index, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    if size != expected.byte_count or digest.hexdigest() != expected.sha256:
        raise HTTPException(409, "Stored decoded attachment digest differs")
    return chunks


SURREALFS_STORAGE_CLASS = "surrealfs_chunked"
BESIDE_SOURCE_STORAGE_CLASS = "b2_beside_source"  # Go: adapters/sbv/beside_source_sink.go BesideSourceStorageClass
from propria_containerkit.locations import primary_storage_bucket  # the one bucket declaration (TASK-263)
CONTAINER_HOME_PREFIX = "vault/propria-containers/"  # Go: sbv.ContainerHomePrefix
READ_CHUNK_BYTES = 1024 * 1024


class PinnedObject:
    """One B2 object version opened for a streamed read.

    Inputs: the version ID, byte length and an iterator of byte chunks. Output: the same
    three fields. Effects: none; the iterator reads from the store as it is consumed.
    """

    def __init__(self, version_id: str, size: int, chunks: Iterator[bytes]) -> None:
        self.version_id, self.size, self.chunks = version_id, size, chunks


def open_b2_object(bucket: str, key: str, version_id: str | None = None) -> PinnedObject:
    """Open one B2 object version with a version-pinned GET, streaming.

    Inputs: bucket, key and optionally the version the Go sink recorded. Output: a PinnedObject.
    With version_id one GET is pinned to that stored version; without it HEAD names the current
    version first (fallback), then GET pins it. Either way the answer must name the same version.
    Effects: one or two B2 requests on the existing credential binding; nothing is written to
    disk and the body is read 1 MiB at a time. This is the one function tests replace with a fake reader.
    """
    from .elt_rows_artifact import existing_b2_client

    client = existing_b2_client()
    if version_id:
        version = version_id
    else:
        head = client.head_object(Bucket=bucket, Key=key)
        version = head.get("VersionId")
        if not version or version == "null" or type(head.get("ContentLength")) is not int:
            raise HTTPException(409, "Beside-source attachment has no immutable B2 version")
    answer = client.get_object(Bucket=bucket, Key=key, VersionId=version)
    size = answer.get("ContentLength")
    if type(size) is not int:
        raise HTTPException(409, "Beside-source attachment has no byte length")
    if answer.get("VersionId") != version:
        raise HTTPException(409, "Beside-source attachment version changed during the read")

    def chunks() -> Iterator[bytes]:
        body = answer["Body"]
        try:
            yield from body.iter_chunks(READ_CHUNK_BYTES)
        finally:
            body.close()

    return PinnedObject(version, size, chunks())


def beside_source_parts(uri: str) -> tuple[str, str, str]:
    """Split and validate a beside-source locator into (bucket, key, relative path).

    Inputs: the URI the Go sink emitted, ``b2://<bucket>/<key>`` with the key written literally
    (the sink does not percent-encode). Output: bucket, key and the last three key segments
    (``attachments/<part name>``, shared by every XML in the package folder). Effects: none; raises HTTPException 409
    for any other bucket, any key outside ``vault/propria-containers/<ctr>/`` (archive prefixes
    included), any ``.``/``..``/empty segment, or a key without the attachments layout.
    """
    if not uri.startswith("b2://"):
        raise HTTPException(409, "Unsupported attachment locator")
    bucket, _, key = uri[len("b2://"):].partition("/")
    if bucket != primary_storage_bucket():
        raise HTTPException(409, f"Beside-source attachment must be in bucket {primary_storage_bucket()}")
    if not key.startswith(CONTAINER_HOME_PREFIX):
        raise HTTPException(409, f"Refused: beside-source attachments live only under {CONTAINER_HOME_PREFIX}<ctr_id>/ (archive and every other prefix are refused)")
    pieces = key.split("/")
    if any(p in ("", ".", "..") or "\\" in p or "\x00" in p for p in pieces) or len(pieces) < 5:
        raise HTTPException(409, "Beside-source attachment key is malformed")
    if pieces[-2] != "attachments":
        raise HTTPException(409, "Beside-source attachment is not under <package folder>/attachments/<part>")
    return bucket, key, "/".join(pieces[-2:])


async def verify_beside_source(uri: str, sha256: str, byte_count: int | None,
                               relative_path: str | None = None, reader=None,
                               version_id: str | None = None) -> dict:
    """Verify a b2_beside_source locator by a version-pinned streamed GET and SHA-256.

    Inputs: locator URI, DigestSHA256, ByteCount (required), optional relative_path the record
    carries, optional reader (default open_b2_object), and optional version_id the Go sink wrote.
    Output: proof with version, size, digest and relative path. Effects: one streamed B2 read, hashed
    in 1 MiB steps, no disk staging. With version_id the GET is pinned to that stored version (no
    HEAD); without it the current version is found by HEAD, then pinned (fallback). A size or digest
    mismatch, a version the store answers differently, or a relative_path that is not the key's own
    tail (attachments/<name>) raises HTTPException 409. Never splits a file and never separates an
    attachment from the package of the XMLs that reference it.
    """
    bucket, key, derived = beside_source_parts(uri)
    if byte_count is None or not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
        raise HTTPException(409, "Beside-source attachment needs DigestSHA256 and ByteCount")
    if relative_path is not None and relative_path != derived:
        raise HTTPException(409, "Attachment relative_path differs from its locator")
    if version_id is not None and (not isinstance(version_id, str) or not version_id or version_id == "null"):
        raise HTTPException(409, "Attachment version_id is not a B2 version")
    read = reader or open_b2_object
    opened = await asyncio.to_thread(read, bucket, key, version_id) if version_id else await asyncio.to_thread(read, bucket, key)
    if version_id and opened.version_id != version_id:
        raise HTTPException(409, "Beside-source attachment version differs from the stored version")
    if opened.size != byte_count:
        raise HTTPException(409, "Beside-source attachment length differs from the emitted ByteCount")

    def hash_stream() -> tuple[str, int]:
        digest, size = hashlib.sha256(), 0
        for chunk in opened.chunks:
            size += len(chunk)
            if size > byte_count:
                break
            digest.update(chunk)
        return digest.hexdigest(), size

    actual, size = await asyncio.to_thread(hash_stream)
    if size != byte_count or actual != sha256:
        raise HTTPException(409, "Beside-source attachment bytes differ from the emitted digest")
    return {"storage_class": BESIDE_SOURCE_STORAGE_CLASS, "uri": uri, "version_id": opened.version_id,
            "sha256": actual, "byte_count": size, "relative_path": derived, "status": "verified"}


async def verify_reference(fs, binding, uri: str, sha256: str, byte_count: int | None,
                           storage_class: str | None = None, relative_path: str | None = None,
                           reader=None, version_id: str | None = None) -> dict:
    """Independently verify a typed SBV artifact locator against its stored binary stream.

    Inputs: actor binding, emitted locator/digest/length, and optionally the locator's storage
    class, the record's relative_path, an object reader and the B2 version_id the sink wrote
    (b2_beside_source only). Output: compact binary proof.
    Effects: cold hosted reads; choose from the separate Go-scheduled verification
    Activity, never trust a ready manifest or a decoder's success flag alone. A
    ``b2_beside_source`` locator is verified in B2 (see verify_beside_source) and never
    touches SurrealFS; the scheme and storage class must agree or the locator is refused.
    """
    if storage_class == BESIDE_SOURCE_STORAGE_CLASS or uri.startswith("b2://"):
        if storage_class != BESIDE_SOURCE_STORAGE_CLASS or not uri.startswith("b2://"):
            raise HTTPException(409, "Unsupported attachment locator")
        return await verify_beside_source(uri, sha256, byte_count, relative_path, reader, version_id)
    parsed = urlsplit(uri)
    pieces = parsed.path.split("/")
    if (parsed.scheme != "surrealfs+chunks" or parsed.netloc or parsed.query or parsed.fragment
            or len(pieces) < 3 or pieces[-1] != "manifest.json"):
        raise HTTPException(409, "Unsupported attachment locator")
    attachment_id = pieces[-2]
    directory = root(binding, attachment_id)
    if parsed.path != directory + "/manifest.json":
        raise HTTPException(404, "Attachment locator belongs to another scope")
    manifest = await document(fs, parsed.path)
    expected = Complete.model_validate({k: manifest[k] for k in ("sha256", "byte_count", "chunk_count")})
    if expected.sha256 != sha256 or (byte_count is not None and expected.byte_count != byte_count):
        raise HTTPException(409, "Emitted binary locator differs from its manifest")
    chunks = await verify_chunks(fs, directory, expected)
    if chunks != manifest["chunks"] or manifest.get("status") != "ready":
        raise HTTPException(409, "Published binary chunk index differs")
    return {"attachment_id": attachment_id, "sha256": expected.sha256,
            "byte_count": expected.byte_count, "descriptor": manifest["descriptor"],
            "status": "verified"}


@router.post("/{attachment_id}/complete")
async def complete(attachment_id: str, payload: Complete, who: Caller) -> dict:
    """Publish an immutable chunk manifest only after a fresh connection verifies all bytes.

    Inputs: artifact ID and complete decoded-stream receipt. Output: typed locator.
    Effects: final SurrealFS manifest write; an incomplete decode never gets a ready locator.
    """
    subject = who.subject
    async with session(subject) as (_, fs, binding):
        directory = root(binding, attachment_id)
        descriptor = await document(fs, directory + "/descriptor.json")
        selection = Selection.model_validate(descriptor["selection"])
        if descriptor["byte_count"] != payload.byte_count:
            raise HTTPException(409, "Artifact completion length differs")
        async with session(subject, selection):
            pass
        chunks = await verify_chunks(fs, directory, payload)
        manifest = {"representation": REPRESENTATION, "attachment_id": attachment_id,
                    "status": "ready", "descriptor": descriptor, **payload.model_dump(), "chunks": chunks}
        path = directory + "/manifest.json"
        text = canonical(manifest)
        if await fs.exists(path):
            if await fs.read_text(path) != text:
                raise HTTPException(409, "Existing artifact completion differs")
        else:
            await fs.write_text(path, text)
        if await fs.read_text(path) != text:
            raise HTTPException(503, "Published artifact manifest readback differs")
        return {"attachment_id": attachment_id, "uri": "surrealfs+chunks://" + path,
                "sha256": payload.sha256, "byte_count": payload.byte_count,
                "representation": REPRESENTATION, "read_path": f"/context/attachments/{attachment_id}/content"}


@router.get("/{attachment_id}")
async def read_manifest(attachment_id: str, who: Caller) -> dict:
    """Reopen a published attachment manifest without rerunning base64 decoding.

    Inputs: caller subject and artifact ID. Output: verified publication metadata.
    Effects: private hosted read only; original names never select storage paths.
    """
    async with session(who.subject) as (_, fs, binding):
        return await document(fs, root(binding, attachment_id) + "/manifest.json")


@router.get("/{attachment_id}/content")
async def read_content(attachment_id: str, request: Request, who: Caller):
    """Stream exact decoded bytes or a single HTTP range with per-chunk integrity checks.

    Inputs: caller subject, ID and optional Range. Output: original decoded media.
    Effects: bounded-memory Surreal reads; never follows an external media URL.
    """
    subject = who.subject
    async with session(subject) as (_, fs, binding):
        directory = root(binding, attachment_id)
        manifest = await document(fs, directory + "/manifest.json")
    size = manifest["byte_count"]
    start, end, status = 0, size - 1, 200
    value = request.headers.get("Range")
    if value:
        match = re.fullmatch(r"bytes=(\d*)-(\d*)", value)
        if not match or not any(match.groups()) or not size:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        left, right = match.groups()
        start = int(left) if left else max(0, size - int(right))
        end = min(size - 1, int(right)) if left and right else size - 1
        if start > end or start >= size:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        status = 206

    async def stream():
        """Yield selected verified binary chunks while keeping the hosted session scoped.

        Inputs: immutable manifest/range. Outputs: exact byte slices. Effects: reads
        only; an integrity mismatch terminates the response rather than inventing bytes.
        """
        async with session(subject) as (_, fs, _):
            for index in range(start // CHUNK_BYTES, end // CHUNK_BYTES + 1) if size else ():
                data = await fs.read_bytes(f"{directory}/chunks/{index:08d}.bin")
                expected = manifest["chunks"][index]
                if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
                    raise RuntimeError("Attachment binary readback differs")
                low, high = max(0, start - index * CHUNK_BYTES), min(len(data), end - index * CHUNK_BYTES + 1)
                yield data[low:high]

    mime = manifest["descriptor"]["mime"]
    if not re.fullmatch(r"[A-Za-z0-9!#$^_.+-]+/[A-Za-z0-9!#$^_.+-]+", mime):
        mime = "application/octet-stream"
    name = quote(manifest["descriptor"]["original_name"] or "attachment", safe="")
    headers = {"Content-Length": str(max(0, end - start + 1)), "Accept-Ranges": "bytes",
               "ETag": '"' + manifest["sha256"] + '"', "Cache-Control": "private, no-store",
               "Content-Disposition": f"attachment; filename*=UTF-8''{name}",
               "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox; default-src 'none'"}
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(stream(), status_code=status, media_type=mime, headers=headers)
