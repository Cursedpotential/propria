"""Read bounded metadata and byte ranges from retained Proffer uploads."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import AsyncIterator
from urllib.parse import quote

import httpx

from app.config import settings
from app.service.proffer import ProfferError, _service_authorization_headers

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
_CHUNK_BYTES = 1024 * 1024
_TEXT_EXTENSIONS = {".txt", ".text", ".md", ".markdown", ".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".xml", ".log", ".html", ".htm"}
_MIME_BY_EXTENSION = {
    ".txt": ("text", "text/plain; charset=utf-8"),
    ".text": ("text", "text/plain; charset=utf-8"),
    ".md": ("text", "text/plain; charset=utf-8"),
    ".markdown": ("text", "text/plain; charset=utf-8"),
    ".csv": ("text", "text/plain; charset=utf-8"),
    ".tsv": ("text", "text/plain; charset=utf-8"),
    ".json": ("text", "text/plain; charset=utf-8"),
    ".jsonl": ("text", "text/plain; charset=utf-8"),
    ".ndjson": ("text", "text/plain; charset=utf-8"),
    ".xml": ("text", "text/plain; charset=utf-8"),
    ".log": ("text", "text/plain; charset=utf-8"),
    # HTML stays inert when shown in a text viewer.
    ".html": ("text", "text/plain; charset=utf-8"),
    ".htm": ("text", "text/plain; charset=utf-8"),
    ".pdf": ("pdf", "application/pdf"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".webp": ("image", "image/webp"),
    ".gif": ("image", "image/gif"),
    ".mp3": ("audio", "audio/mpeg"),
    ".m4a": ("audio", "audio/mp4"),
    ".wav": ("audio", "audio/wav"),
    ".ogg": ("audio", "audio/ogg"),
    ".mp4": ("video", "video/mp4"),
    ".webm": ("video", "video/webm"),
    ".mov": ("video", "video/quicktime"),
}


def _validate_sha256(sha256: str) -> None:
    """Require the immutable lowercase digest used for the retained-object route."""
    if _SHA256.fullmatch(sha256) is None:
        raise ProfferError("Invalid retained upload digest", 422)


def _validate_name(name: str) -> str:
    """Validate a display filename before using its extension for preview routing."""
    if not name or len(name) > 255 or any(ord(character) < 32 or character in "/\\" for character in name):
        raise ProfferError("Invalid retained upload name", 422)
    return name


def _metadata_headers(headers: httpx.Headers, expected_length: int, etag: str) -> None:
    """Require exact content identity and size from an upstream object response."""
    if headers.get("ETag") != etag:
        raise ProfferError("Retained upload metadata did not match its digest", 502)
    try:
        actual_length = int(headers.get("Content-Length", ""))
    except ValueError:
        raise ProfferError("Retained upload metadata was incomplete", 502) from None
    if actual_length != expected_length:
        raise ProfferError("Retained upload length did not match the expected size", 409)


async def inspect_retained_upload(
    sha256: str, expected_byte_length: int, name: str, *, mode: str
) -> dict[str, str | int | None]:
    """Describe one retained upload using HEAD only.

    Inputs: lowercase digest, expected length, display name, and mode label. Output:
    bounded preview descriptor with no checksum claim. Effects: one authenticated
    HEAD request and no body read. Use the content endpoint for preview bytes.
    """
    _validate_sha256(sha256)
    _validate_name(name)
    if expected_byte_length < 0:
        raise ProfferError("Invalid retained upload length", 422)
    if not settings.proffer_starter_url.strip():
        raise ProfferError("Proffer starter is not configured", 503)
    etag = f'"{sha256}"'
    client = httpx.AsyncClient(
        timeout=httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0),
        follow_redirects=False,
        trust_env=False,
    )
    try:
        request = client.build_request(
            "HEAD",
            f"{settings.proffer_starter_url.rstrip('/')}/acquisition/upload/{sha256}",
            headers={"Accept-Encoding": "identity", "If-Match": etag, **_service_authorization_headers()},
        )
        response = await client.send(request, stream=True)
        if response.status_code != 200:
            raise ProfferError("Retained upload is unavailable", 404 if response.status_code == 404 else 502)
        _metadata_headers(response.headers, expected_byte_length, etag)
    except ProfferError:
        raise
    except httpx.HTTPError:
        raise ProfferError("Retained upload service is unreachable", 502) from None
    finally:
        if "response" in locals():
            await response.aclose()
        await client.aclose()

    extension = PurePosixPath(name).suffix.casefold()
    preview_kind, content_type = _MIME_BY_EXTENSION.get(extension, ("unsupported", "application/octet-stream"))
    return {
        "sha256": sha256,
        "byte_length": expected_byte_length,
        "name": name,
        "content_type": content_type,
        "preview_kind": preview_kind,
        "preview_url": f"/api/proffer/upload-content?sha256={sha256}&expected_byte_length={expected_byte_length}&name={quote(name, safe='')}",
        "etag": etag,
    }


def _requested_range(value: str | None, size: int) -> tuple[str | None, int | None, str | None]:
    """Normalize one valid explicit, open-ended, or suffix byte range."""
    if value is None:
        return None, size, None
    match = _RANGE.fullmatch(value.strip())
    if match is None or size <= 0 or not (match.group(1) or match.group(2)):
        raise ProfferError("Only one valid byte range is supported", 416)
    if match.group(1):
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else size - 1
        if start >= size or end < start:
            raise ProfferError("Requested byte range is outside the upload", 416)
        end = min(end, size - 1)
    else:
        suffix_length = int(match.group(2))
        if suffix_length <= 0:
            raise ProfferError("Requested byte range is invalid", 416)
        start, end = max(size - suffix_length, 0), size - 1
    return f"bytes={start}-{end}", end - start + 1, f"bytes {start}-{end}/{size}"


async def open_retained_upload_content(
    sha256: str, expected_byte_length: int, name: str, range_header: str | None
) -> tuple[httpx.AsyncClient, httpx.Response, dict[str, str | int | None]]:
    """Open one digest-pinned full or bounded-range response from the starter.

    Inputs: digest, expected total length, display filename, and optional Range.
    Output: caller-owned streaming client/response plus safe response metadata.
    Effects: one authenticated GET. Redirects are disabled and the response is
    closed by the caller after streaming or cancellation.
    Choose inspect_retained_upload when the caller needs HEAD metadata only.
    """
    _validate_sha256(sha256)
    _validate_name(name)
    if expected_byte_length < 0:
        raise ProfferError("Invalid retained upload length", 422)
    byte_range, response_length, content_range = _requested_range(range_header, expected_byte_length)
    if not settings.proffer_starter_url.strip():
        raise ProfferError("Proffer starter is not configured", 503)
    etag = f'"{sha256}"'
    headers = {"If-Match": etag, **_service_authorization_headers()}
    if byte_range:
        headers["Range"] = byte_range
    client = httpx.AsyncClient(
        timeout=httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=10.0),
        follow_redirects=False,
        trust_env=False,
    )
    try:
        request = client.build_request(
            "GET",
            f"{settings.proffer_starter_url.rstrip('/')}/acquisition/upload/{sha256}",
            headers={"Accept-Encoding": "identity", **headers},
        )
        response = await client.send(request, stream=True)
        expected_status = 206 if byte_range else 200
        if response.status_code != expected_status:
            raise ProfferError("Retained upload content is unavailable", 404 if response.status_code == 404 else 502)
        _metadata_headers(response.headers, int(response_length), etag)
        if byte_range and response.headers.get("Content-Range") != content_range:
            raise ProfferError("Retained upload range did not match the request", 502)
        if not byte_range and response.headers.get("Content-Range") is not None:
            raise ProfferError("Retained upload returned an unexpected partial response", 502)
        if response.headers.get("Content-Encoding", "identity").casefold() != "identity":
            raise ProfferError("Retained upload returned an encoded response", 502)
        extension = PurePosixPath(name).suffix.casefold()
        preview_kind, content_type = _MIME_BY_EXTENSION.get(extension, ("unsupported", "application/octet-stream"))
        metadata: dict[str, str | int | None] = {
            "content_length": response_length,
            "content_range": content_range,
            "content_type": content_type,
            "etag": etag,
            "preview_kind": preview_kind,
            "status_code": expected_status,
        }
        return client, response, metadata
    except ProfferError:
        if "response" in locals():
            await response.aclose()
        await client.aclose()
        raise
    except httpx.HTTPError:
        await client.aclose()
        raise ProfferError("Retained upload service is unreachable", 502) from None


async def stream_retained_upload_content(response: httpx.Response, declared_length: int) -> AsyncIterator[bytes]:
    """Yield bounded upstream chunks and require their total to match the pinned length.

    Inputs: open streaming response and exact declared byte count. Output: chunks
    no larger than one MiB. Effects: consumes and closes the response on completion,
    failure, or cancellation. Use after open_retained_upload_content validates the
    upstream status, ETag, range and content length.
    """
    total = 0
    try:
        async for chunk in response.aiter_raw(_CHUNK_BYTES):
            if not chunk:
                continue
            total += len(chunk)
            if total > declared_length:
                raise RuntimeError("retained upload stream exceeded its declared length")
            yield chunk
        if total != declared_length:
            raise RuntimeError("retained upload stream ended before its declared length")
    finally:
        await response.aclose()
