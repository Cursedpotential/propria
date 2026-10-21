"""Immediate, read-only inspection of one fixed Case Bible Sorted object.

The digest produced here is a preview checksum. Acquisition independently
re-reads, seals, and receipts the object before it can enter custody.

Byline: Codex · GPT-5.6-Sol · 2026-08-30.
"""

from __future__ import annotations

import hashlib
import mimetypes
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import urlencode

from app.types.source_inspection import SourcePreviewResponse
from app.repo.object_store_client import (
    get_source_root,
    head_source_object,
    open_source_object,
    validate_source_key,
)
from app.service.proffer import _require_mode_configuration
from app.types.proffer import MatterMode
from app.types.source_inspection import (
    ParserPreflight,
    SourceInspectionRequest,
    SourceInspectionResponse,
    SourcePreviewResponse,
    SourceVersionResponse,
)

MAX_IMMEDIATE_HASH_BYTES = 256 * 1024 * 1024
MAX_TEXT_PREVIEW_BYTES = 250_000
STREAM_CHUNK_BYTES = 1024 * 1024
_RANGE_PATTERN = re.compile(r"^bytes=(\d*)-(\d*)$")
_TEXT_EXTENSIONS = {".csv", ".htm", ".html", ".json", ".md", ".txt", ".xml"}
_IMAGE_EXTENSIONS = {".avif", ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
_DECLARED_FORMATS = {
    ".avif": "image",
    ".bmp": "image",
    ".csv": "delimited_text",
    ".docx": "docx",
    ".gif": "image",
    ".htm": "html",
    ".html": "html",
    ".jpeg": "image",
    ".jpg": "image",
    ".json": "message_export_json",
    ".md": "markdown",
    ".pdf": "pdf",
    ".png": "image",
    ".tif": "image",
    ".tiff": "image",
    ".txt": "delimited_text",
    ".webp": "image",
    ".xml": "sms_export_xml",
    ".zip": "archive",
}


class SourceInspectionError(RuntimeError):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


@dataclass(frozen=True)
class SourceContent:
    body: object
    content_type: str
    content_length: int
    etag: str
    status_code: int
    content_range: str | None = None
    provider_version_id: str | None = None


def _version(head: dict) -> str | None:
    """Normalize the provider version without inventing a version for unversioned stores.

    Input: HEAD/GET metadata. Output: real version or None. Effects: none;
    use for preview pins, keeping the provider ETag separate from a digest.
    """
    value = str(head.get("VersionId") or "").strip()
    return value if value and value.lower() != "null" else None


def _reader_url(root_id: str, key: str, head: dict) -> str:
    """Build the original reader URL from inspected source identity.

    Inputs: root/key and HEAD. Output: same-origin URL. Effects: none;
    use for every preview and original link so they share the exact same pins.
    """
    pins = {"root_id": root_id, "key": key, "etag": str(head["ETag"]), "expected_byte_length": str(head["ContentLength"])}
    if version := _version(head):
        pins["version_id"] = version
    return f"/api/proffer/source-content?{urlencode(pins)}"


def _validate_get(response: dict, *, etag: str, version_id: str | None, length: int, content_range: str | None) -> None:
    """Reject provider responses whose pins or range disagree with inspected metadata.

    Inputs: GET plus expected identity/range. Output: None or inspection error.
    Effects: closes invalid response bodies; choose before any preview bytes escape.
    """
    if (response.get("Body") is None or response.get("ETag") != etag
            or (version_id is not None and _version(response) != version_id)
            or response.get("ContentLength") != length
            or response.get("ContentRange") != content_range):
        if body := response.get("Body"):
            body.close()
        raise SourceInspectionError(502, "The source provider did not confirm the inspected version, ETag, length and byte range; no preview bytes were delivered")


def _metadata(request: SourceInspectionRequest) -> tuple[str, dict]:
    try:
        root = get_source_root(request.root_id)
        key = validate_source_key(request.key)
        if request.source_ref != root.source_ref(key):
            raise ValueError("source reference does not belong to the selected source root")
        head = head_source_object(root.root_id, key, **({"version_id": request.expected_provider_version_id} if request.expected_provider_version_id else {}))
    except ValueError as error:
        raise SourceInspectionError(422, str(error)) from None
    except RuntimeError:
        raise SourceInspectionError(502, "The selected source could not be inspected") from None
    size = int(head.get("ContentLength", -1))
    etag = str(head.get("ETag") or "").strip()
    if size < 0 or not etag:
        raise SourceInspectionError(502, "The selected source returned incomplete object metadata")
    if request.expected_provider_version_id and _version(head) != request.expected_provider_version_id:
        raise SourceInspectionError(409, "The provider did not return the selected source version; inspect its identity again")
    listed_etag = request.expected_etag.strip('"') if request.expected_etag else None
    if size != request.expected_byte_length or (listed_etag and etag.strip('"') != listed_etag):
        raise SourceInspectionError(409, "The selected source changed after it was listed; choose it again")
    return key, head


def read_source_version(request: SourceInspectionRequest) -> SourceVersionResponse:
    """Read one selected B2 object's provider version without reading its body.

    Inputs: exact source root, key and listing metadata. Output: VersionId and
    matching locator/size/ETag. Effects: one HEAD; use for version-pinned context
    registration even when the source is too large for immediate preview.
    """
    _, head = _metadata(request)
    version = head.get("VersionId")
    if not isinstance(version, str) or not version.strip() or version.strip().lower() == "null":
        raise SourceInspectionError(409, "This source has no provider version ID; context import was not started")
    return SourceVersionResponse(
        source_ref=request.source_ref,
        provider_version_id=version.strip(),
        byte_length=int(head["ContentLength"]),
        etag=str(head["ETag"]),
    )


def _preflight(key: str) -> ParserPreflight:
    extension = PurePosixPath(key).suffix.casefold()
    declared_format = _DECLARED_FORMATS.get(extension, "unknown_binary")
    label = {
        "pdf": "PDF document route",
        "docx": "Word document route",
        "html": "HTML document route",
        "markdown": "Markdown document route",
        "message_export_json": "JSON message-export route",
        "sms_export_xml": "SMS XML route",
        "delimited_text": "Delimited text route",
        "image": "Image processing route",
        "archive": "Archive inventory route",
    }.get(declared_format, "Format inspection required")
    return ParserPreflight(declared_format=declared_format, route_label=label)


def inspect_source(request: SourceInspectionRequest, *, mode: MatterMode) -> SourceInspectionResponse:
    """Hash one small source immediately and return a truthful preview descriptor."""
    _require_mode_configuration(mode)
    key, head = _metadata(request)
    size = int(head["ContentLength"])
    etag = str(head["ETag"])
    if size > MAX_IMMEDIATE_HASH_BYTES:
        raise SourceInspectionError(
            413,
            "This source is too large for immediate inspection; start governed batch acquisition instead",
        )
    try:
        root = get_source_root(request.root_id)
        response = open_source_object(root.root_id, key, if_match=etag, version_id=_version(head))
        _validate_get(response, etag=etag, version_id=_version(head), length=size, content_range=None)
        body = response["Body"]
        digest = hashlib.sha256()
        captured = bytearray()
        byte_count = 0
        while True:
            chunk = body.read(STREAM_CHUNK_BYTES)
            if not chunk:
                break
            byte_count += len(chunk)
            digest.update(chunk)
            if len(captured) < MAX_TEXT_PREVIEW_BYTES:
                captured.extend(chunk[: MAX_TEXT_PREVIEW_BYTES - len(captured)])
    except RuntimeError:
        raise SourceInspectionError(502, "The selected source could not be read for inspection") from None
    finally:
        if "body" in locals():
            body.close()
    if byte_count != size:
        raise SourceInspectionError(409, "The selected source changed while it was being inspected")

    extension = PurePosixPath(key).suffix.casefold()
    content_type = str(head.get("ContentType") or mimetypes.guess_type(key)[0] or "application/octet-stream")
    preview_kind = (
        "pdf"
        if extension == ".pdf" or content_type == "application/pdf"
        else "text"
        if extension in _TEXT_EXTENSIONS or content_type.startswith("text/")
        else "image"
        if extension in _IMAGE_EXTENSIONS or content_type.startswith("image/")
        else "unsupported"
    )
    preview_text = bytes(captured).decode("utf-8", errors="replace") if preview_kind == "text" else ""
    preview_url = (
        _reader_url(request.root_id, key, head)
        if preview_kind in {"pdf", "text", "image"}
        else None
    )
    return SourceInspectionResponse(
        source=root.bucket,
        root_id=root.root_id,
        active_root_id=root.root_id,
        matter_mode=mode,
        bucket=root.bucket,
        key=key,
        source_ref=request.source_ref,
        name=PurePosixPath(key).name,
        byte_length=size,
        etag=etag,
        provider_version_id=_version(head),
        last_modified=head.get("LastModified"),
        content_type=content_type,
        sha256=digest.hexdigest(),
        preview_kind=preview_kind,
        preview_text=preview_text,
        preview_url=preview_url,
        parser_preflight=_preflight(key),
    )


def _source_content_type(key: str, head: dict) -> str:
    """Resolve the reader MIME type from provider metadata and the filename.

    Inputs: object key and HEAD metadata. Output: media type. Effects: none.
    Prefer a specific provider type; use the filename for generic binary types.
    """
    reported = str(head.get("ContentType") or "").strip()
    if reported and reported.partition(";")[0].lower() not in {"application/octet-stream", "binary/octet-stream"}:
        return reported
    return mimetypes.guess_type(key)[0] or reported or "application/octet-stream"


def preview_source(request: SourceInspectionRequest, *, mode: MatterMode) -> SourcePreviewResponse:
    """Describe a selected source for the existing reader without reading bytes.

    Inputs: selected allowlisted root/key and listing size/ETag. Output: metadata,
    filename routing hint and ETag-pinned stream URL. Effects: one provider HEAD;
    no hashing, decoding or writes. Choose for file selection, not custody hashing.
    """
    key, head = _metadata(request)
    root = get_source_root(request.root_id)
    etag = str(head["ETag"])
    content_type = _source_content_type(key, head)
    media_type = content_type.partition(";")[0].lower()
    extension = PurePosixPath(key).suffix.casefold()
    preview_kind = (
        "pdf" if media_type == "application/pdf" or extension == ".pdf"
        else "image" if media_type.startswith("image/") or extension in _IMAGE_EXTENSIONS
        else "audio" if media_type.startswith("audio/")
        else "video" if media_type.startswith("video/")
        else "text" if media_type.startswith("text/") or extension in _TEXT_EXTENSIONS | {".jsonl", ".ndjson", ".log"}
        else "unsupported"
    )
    return SourcePreviewResponse(
        source=root.bucket, root_id=root.root_id, active_root_id=root.root_id,
        matter_mode=mode, source_location=root.scheme, bucket=root.bucket,
        key=key, source_ref=request.source_ref, name=PurePosixPath(key).name,
        byte_length=int(head["ContentLength"]), etag=etag,
        provider_version_id=_version(head),
        last_modified=head.get("LastModified"), content_type=content_type,
        sha256=None, digest_status="not_computed", preview_kind=preview_kind,
        preview_url=_reader_url(root.root_id, key, head),
        parser_preflight=_preflight(key),
    )


def _range_header(range_header: str | None, size: int) -> tuple[str | None, int, str | None]:
    if not range_header:
        return None, size, None
    match = _RANGE_PATTERN.fullmatch(range_header.strip())
    if not match or (not match.group(1) and not match.group(2)):
        raise SourceInspectionError(416, "Only one valid byte range is supported")
    if match.group(1):
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else size - 1
    else:
        suffix = int(match.group(2))
        if suffix <= 0:
            raise SourceInspectionError(416, "The requested byte range is invalid")
        start = max(size - suffix, 0)
        end = size - 1
    if start >= size or end < start:
        raise SourceInspectionError(416, "The requested byte range is outside the source")
    end = min(end, size - 1)
    return f"bytes={start}-{end}", end - start + 1, f"bytes {start}-{end}/{size}"


def open_source_content(root_id: str, key: str, etag: str, range_header: str | None, *, version_id: str | None = None, expected_byte_length: int | None = None) -> SourceContent:
    """Open unchanged source content after confirming both HEAD and GET identity.

    Inputs: root/key, ETag, version/length pins and byte range. Output: verified
    stream descriptor. Effects: read-only provider calls; choose for previews.
    """
    try:
        root = get_source_root(root_id)
        validated = validate_source_key(key)
        head = head_source_object(root.root_id, validated, **({"version_id": version_id} if version_id else {}))
    except (ValueError, RuntimeError):
        raise SourceInspectionError(404, "The selected source is unavailable") from None
    size = int(head.get("ContentLength", -1))
    current_etag = str(head.get("ETag") or "")
    if size < 0 or not current_etag:
        raise SourceInspectionError(502, "The selected source returned incomplete object metadata")
    if current_etag != etag or (version_id and _version(head) != version_id) or (expected_byte_length is not None and size != expected_byte_length):
        raise SourceInspectionError(409, "The selected source changed after inspection; inspect it again")
    byte_range, content_length, content_range = _range_header(range_header, size)
    try:
        response = open_source_object(root.root_id, validated, if_match=current_etag, byte_range=byte_range, version_id=_version(head))
    except RuntimeError:
        raise SourceInspectionError(502, "The selected source preview could not be opened") from None
    content_type = _source_content_type(validated, head)
    _validate_get(response, etag=current_etag, version_id=_version(head), length=content_length, content_range=content_range)
    return SourceContent(
        body=response["Body"],
        content_type=content_type,
        content_length=content_length,
        etag=current_etag,
        status_code=206 if byte_range else 200,
        content_range=content_range,
        provider_version_id=_version(head),
    )


def stream_source_content(content: SourceContent) -> Iterator[bytes]:
    """Stream exactly the validated body length and always close the provider reader.

    Input: verified descriptor. Output: unchanged chunks. Effects: reads/closes
    the body; choose after headers pass validation, never to transform originals.
    """
    remaining = content.content_length
    try:
        while True:
            chunk = content.body.read(STREAM_CHUNK_BYTES)  # type: ignore[attr-defined]
            if not chunk:
                if remaining:
                    raise SourceInspectionError(502, "Source stream ended before the confirmed byte length")
                break
            remaining -= len(chunk)
            if remaining < 0:
                raise SourceInspectionError(502, "Source stream exceeded the confirmed byte length")
            yield chunk
    finally:
        content.body.close()  # type: ignore[attr-defined]
