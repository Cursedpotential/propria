"""Stream an indexed media file from a verified recovery archive on Google Drive."""

from __future__ import annotations

import json
import os
import re
from functools import cache
from pathlib import Path, PurePosixPath

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

DRIVE_MOUNT = Path("/srv/openlist/gdrive")
RECOVERY_INDEX = Path("/run/secrets/gdrive/sms-attachment-archives.json")
CHUNK_SIZE = 256 * 1024


@cache
def _recovery_index() -> dict:
    try:
        return json.loads(RECOVERY_INDEX.read_bytes())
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
        stream = (DRIVE_MOUNT / filename).open("rb")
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
