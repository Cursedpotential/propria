"""Stream an indexed media file from a verified recovery archive on Google Drive."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool



CHUNK_SIZE = 256 * 1024


def _recovery_index() -> dict:
    from casebible_index.object_store import credential_path

    index = Path(credential_path("gdrive")).with_name("sms-attachment-archives.json")
    try:
        return json.loads(index.read_bytes())
    except FileNotFoundError:
        return {}


def _byte_range(header: str | None, size: int) -> tuple[int, int, bool]:
    if not header:
        return 0, size, False
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header.strip())
    if match:
        first, last = match.groups()
        if first:
            start = int(first)
            stop = min(int(last) + 1, size) if last else size
            if start < stop:
                return start, stop, True
        elif last and int(last) > 0 and size:
            return max(0, size - int(last)), size, True
    raise HTTPException(416, "Attachment byte range is unavailable", headers={"Content-Range": f"bytes */{size}"})


def _open_archive_member(cell: str, key: str, range_header: str | None):
    package, marker, name = key.partition("/attachments/")
    if not marker:
        return None
    try:
        archive = _recovery_index().get(cell, {}).get(package)
        if archive is None:
            return None
        member = archive["members"].get(f"attachments/{name}")
        if member is None:
            raise HTTPException(404, "Attachment not found in the Google Drive recovery")
        filename = PurePosixPath(archive["file"])
        offset, size = member
        if filename.is_absolute() or ".." in filename.parts or offset < 0 or size < 0 or offset + size > archive["size"]:
            raise ValueError("Invalid archived byte location")
        start, stop, partial = _byte_range(range_header, size)
        from propria_containerkit.api import configured_roots
        from propria_containerkit.locations import drive_mount

        stream = (drive_mount(configured_roots()) / filename).open("rb")
        try:
            if os.fstat(stream.fileno()).st_size != archive["size"]:
                raise OSError("Google Drive archive size differs from its verified index")
            stream.seek(offset + start)
            initial = stream.read(min(CHUNK_SIZE, stop - start))
            if stop > start and not initial:
                raise OSError("Attachment bytes unavailable")
        except OSError:
            stream.close()
            raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(502, "Google Drive could not read the attachment") from exc

    return stream, initial, start, stop, size, partial


async def drive_attachment_response(
    cell: str,
    key: str,
    mime: str | None,
    headers: dict[str, str],
    range_header: str | None,
) -> StreamingResponse | None:
    opened = await run_in_threadpool(_open_archive_member, cell, key, range_header)
    if opened is None:
        return None
    stream, initial, start, stop, size, partial = opened

    def content():
        with stream:
            remaining = stop - start - len(initial)
            if initial:
                yield initial
            while remaining:
                chunk = stream.read(min(remaining, CHUNK_SIZE))
                if not chunk:
                    raise OSError("Google Drive attachment ended before its saved byte length")
                yield chunk
                remaining -= len(chunk)

    headers = {**headers, "Accept-Ranges": "bytes", "Content-Length": str(stop - start)}
    if partial:
        headers["Content-Range"] = f"bytes {start}-{stop - 1}/{size}"
    return StreamingResponse(
        content(),
        status_code=206 if partial else 200,
        media_type=mime or "application/octet-stream",
        headers=headers,
        background=BackgroundTask(stream.close),
    )

async def native_drive_attachment_response(part: dict, mime: str | None, name: str, disposition: str,
                                           range_header: str | None) -> StreamingResponse:
    """Open the revision the SMS worker saved for this exact MMS part."""
    import httpx
    from casebible_index.object_store import ObjectStoreError, configured_credentials, open_object_store
    from propria_containerkit.locations import primary_storage_bucket, primary_storage_home_prefix

    key, version = part.get("drive_key"), part.get("drive_version_id")
    if not isinstance(key, str) or not isinstance(version, str):
        raise HTTPException(404, "Attachment has no saved Drive version")
    if not key.startswith(primary_storage_home_prefix()) or ".." in key.split("/") or "/attachments/" not in key:
        raise HTTPException(404, "Attachment is outside the configured Package home")
    client = httpx.AsyncClient(timeout=60)
    try:
        store = open_object_store(configured_credentials("gdrive"), primary_storage_bucket(), client)
        head = await store.head_object(key, version_id=version)
        size = head["size"]
        start, end, partial = _byte_range(range_header, size)
    except HTTPException:
        await client.aclose()
        raise
    except (ObjectStoreError, httpx.HTTPError) as exc:
        await client.aclose()
        raise HTTPException(502, "Google Drive could not open the saved attachment") from exc

    async def content():
        try:
            if partial:
                for offset in range(start, end, CHUNK_SIZE):
                    yield await store.read_range(key, offset, min(end - offset, CHUNK_SIZE), version_id=version)
            else:
                async for chunk in store.stream(key, version_id=version):
                    yield chunk
        finally:
            await client.aclose()

    headers = {
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(name)}",
        "Content-Length": str(end - start), "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
    }
    if partial:
        headers["Content-Range"] = f"bytes {start}-{end-1}/{size}"
    return StreamingResponse(content(), status_code=206 if partial else 200,
                             headers=headers, media_type=mime or "application/octet-stream")
