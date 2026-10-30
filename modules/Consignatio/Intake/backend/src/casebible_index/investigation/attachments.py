"""Publish streamed SBV artifacts as verified binary chunks in hosted SurrealFS.

Inputs: authenticated source selection, artifact metadata and bounded binary chunks.
Outputs: immutable manifests and exact-byte/range streams. Effects: existing hosted
SurrealDB only; original B2 objects and source-adjacent folders are never modified.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from surrealdb import RecordID

from ..context.api import require_context_service
from ..projections.surrealfs_service import workspace_write_lock
from .synapse import canonical
from .synapse_activity import graph_session
from .synapse_api import Selection
from .unit_catalog import SCOPE, identity

CHUNK_BYTES = 1024 * 1024
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024 * 1024
MAX_MANIFEST_BYTES = 2 * 1024 * 1024
REPRESENTATION = "surrealfs-chunk-manifest-v1"
router = APIRouter(prefix="/context/attachments", tags=["context-attachments"],
                   dependencies=[Depends(require_context_service)])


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
    byte_count: int = Field(ge=0, le=MAX_ARTIFACT_BYTES, strict=True)


class Complete(BaseModel):
    """Request publication only after the complete decoded stream was transferred.

    Inputs: binary digest, length and chunk count. Output: verification contract.
    Effects: none; the server independently reopens every binary chunk.
    """

    model_config = ConfigDict(extra="forbid")
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    byte_count: int = Field(ge=0, le=MAX_ARTIFACT_BYTES, strict=True)
    chunk_count: int = Field(ge=0, le=MAX_ARTIFACT_BYTES // CHUNK_BYTES, strict=True)


def actor(request: Request) -> str:
    """Use the service-propagated actor and reject conflicting identity headers.

    Inputs: service-authenticated request. Output: trusted subject. Effects: none;
    source reads still require an actor-owned unit, not merely a supplied ID.
    """
    first = request.headers.get("X-Propria-Subject", "")
    second = request.headers.get("X-authentik-uid", "")
    if first and second and first != second:
        raise HTTPException(403, "Propagated subjects disagree")
    value = first or second
    if not value.strip() or len(value) > 512:
        raise HTTPException(403, "Authenticated attachment subject required")
    return value


def root(binding, attachment_id: str) -> str:
    """Resolve an opaque attachment ID under the bound actor's own SurrealFS home.

    Inputs: binding and validated hex ID. Output: private path. Effects: none;
    original names never become write paths or allow traversal.
    """
    if not re.fullmatch(r"[a-f0-9]{64}", attachment_id):
        raise HTTPException(404, "Attachment unavailable")
    return f"/home/{binding.actor}/intake_attachments/{attachment_id}"


async def document(fs, path: str) -> dict:
    """Read one existing bounded manifest, never silently repair a missing artifact.

    Inputs: actor-bound path. Output: JSON descriptor. Effects: hosted read only.
    Choose for retries and cold reopen; missing and invalid states remain failures.
    """
    if not await fs.exists(path):
        raise HTTPException(404, "Attachment publication is unavailable")
    text = await fs.read_text(path)
    if len(text.encode()) > MAX_MANIFEST_BYTES:
        raise HTTPException(503, "Attachment manifest exceeds its contract")
    return json.loads(text)


@asynccontextmanager
async def session(subject: str, selection: Selection | None = None):
    """Open real hosted storage and validate actor/unit/source ownership for writes.

    Inputs: trusted subject and optional exact selection. Outputs: store/fs/binding.
    Effects: scoped reads; no database creation, alternate storage or source mutation.
    """
    async with graph_session(subject) as (store, fs, binding):
        if selection is not None:
            if selection.mode != "LIVE":
                raise HTTPException(409, "DEV attachment writes require isolated storage")
            key = identity([SCOPE, binding.actor, selection.matter_id, selection.unit_id])
            rows = await store._query("SELECT payload_json FROM ONLY $id;",
                                      {"id": RecordID("context_unit_catalog", key)})
            if not rows[0]:
                raise HTTPException(404, "Actor-owned source unit is unavailable")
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
async def begin(payload: Begin, request: Request) -> dict:
    """Reserve one source-position artifact with deterministic retry identity.

    Inputs: SBV metadata and exact source refs. Output: ID and fixed transfer size.
    Effects: add-only private descriptor; no bytes are considered published yet.
    """
    subject = actor(request)
    async with session(subject, payload.selection) as (_, fs, binding):
        key = identity([REPRESENTATION, binding.actor, canonical(payload.selection.model_dump()),
                        payload.kind, payload.parent_native_id, str(payload.attachment_ordinal)])
        path = root(binding, key) + "/descriptor.json"
        text = canonical(payload.model_dump())
        async with workspace_write_lock(Path(os.environ.get("PROPRIA_WORKSPACE_LOCK_DIR", "")), binding):
            if await fs.exists(path):
                if await fs.read_text(path) != text:
                    raise HTTPException(409, "Retried artifact metadata differs")
            else:
                await fs.write_text(path, text)
            if await fs.read_text(path) != text:
                raise HTTPException(503, "Artifact descriptor readback differs")
        return {"attachment_id": key, "chunk_bytes": CHUNK_BYTES}


@router.put("/{attachment_id}/chunks/{index}")
async def put_chunk(attachment_id: str, index: int, request: Request) -> dict:
    """Write one exact binary chunk and independently read its bytes back.

    Inputs: actor-bound ID/index and at most one MiB. Output: index/length/SHA.
    Effects: add-only SurrealFS binary write; conflicting retries never overwrite.
    """
    subject = actor(request)
    if request.headers.get("X-Propria-Operating-Mode", "LIVE") != "LIVE":
        raise HTTPException(409, "DEV artifact writes require isolated storage")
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
        async with workspace_write_lock(Path(os.environ.get("PROPRIA_WORKSPACE_LOCK_DIR", "")), binding):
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


async def verify_reference(fs, binding, uri: str, sha256: str, byte_count: int | None) -> dict:
    """Independently verify a typed SBV artifact locator against its stored binary stream.

    Inputs: actor binding, emitted locator/digest/length. Output: compact binary proof.
    Effects: cold hosted reads; choose from the separate Go-scheduled verification
    Activity, never trust a ready manifest or a decoder's success flag alone.
    """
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
async def complete(attachment_id: str, payload: Complete, request: Request) -> dict:
    """Publish an immutable chunk manifest only after a fresh connection verifies all bytes.

    Inputs: artifact ID and complete decoded-stream receipt. Output: typed locator.
    Effects: final SurrealFS manifest write; an incomplete decode never gets a ready locator.
    """
    subject = actor(request)
    if request.headers.get("X-Propria-Operating-Mode", "LIVE") != "LIVE":
        raise HTTPException(409, "DEV artifact writes require isolated storage")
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
        if len(text.encode()) > MAX_MANIFEST_BYTES:
            raise HTTPException(413, "Artifact manifest exceeds its index bound")
        async with workspace_write_lock(Path(os.environ.get("PROPRIA_WORKSPACE_LOCK_DIR", "")), binding):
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
async def read_manifest(attachment_id: str, request: Request) -> dict:
    """Reopen a published attachment manifest without rerunning base64 decoding.

    Inputs: authenticated actor and artifact ID. Output: verified publication metadata.
    Effects: private hosted read only; original names never select storage paths.
    """
    async with session(actor(request)) as (_, fs, binding):
        return await document(fs, root(binding, attachment_id) + "/manifest.json")


@router.get("/{attachment_id}/content")
async def read_content(attachment_id: str, request: Request):
    """Stream exact decoded bytes or a single HTTP range with per-chunk integrity checks.

    Inputs: authenticated actor, ID and optional Range. Output: original decoded media.
    Effects: bounded-memory Surreal reads; never follows an external media URL.
    """
    subject = actor(request)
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
