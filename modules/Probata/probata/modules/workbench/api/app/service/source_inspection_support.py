"""Pure helpers for read-only source inspection: pins, preflight, MIME and byte ranges.

Inputs: provider HEAD/GET metadata, object keys and `Range` headers. Outputs: normalized
version pins, reader URLs, parser preflight labels, media types and validated byte ranges.
Effects: none (validation may close an invalid provider body). Used by
`app.service.source_inspection`, which owns the object-store reads.
"""

from __future__ import annotations

import mimetypes
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import urlencode

from app.types.source_inspection import ParserPreflight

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
    """Report a source-inspection refusal with an HTTP status code and detail."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


@dataclass(frozen=True)
class SourceContent:
    """Carry an opened source stream with its pinned length, ETag, range and version."""

    body: object
    content_type: str
    content_length: int
    etag: str
    status_code: int
    content_range: str | None = None
    provider_version_id: str | None = None


def version(head: dict) -> str | None:
    """Normalize the provider version without inventing a version for unversioned stores.

    Input: HEAD/GET metadata. Output: real version or None. Effects: none;
    use for preview pins, keeping the provider ETag separate from a digest.
    """
    value = str(head.get("VersionId") or "").strip()
    return value if value and value.lower() != "null" else None


def reader_url(root_id: str, key: str, head: dict) -> str:
    """Build the original reader URL from inspected source identity.

    Inputs: root/key and HEAD. Output: same-origin URL. Effects: none;
    use for every preview and original link so they share the exact same pins.
    """
    pins = {"root_id": root_id, "key": key, "etag": str(head["ETag"]), "expected_byte_length": str(head["ContentLength"])}
    if pinned := version(head):
        pins["version_id"] = pinned
    return f"/api/proffer/source-content?{urlencode(pins)}"


def validate_get(response: dict, *, etag: str, version_id: str | None, length: int, content_range: str | None) -> None:
    """Reject provider responses whose pins or range disagree with inspected metadata.

    Inputs: GET plus expected identity/range. Output: None or inspection error.
    Effects: closes invalid response bodies; choose before any preview bytes escape.
    """
    if (response.get("Body") is None or response.get("ETag") != etag
            or (version_id is not None and version(response) != version_id)
            or response.get("ContentLength") != length
            or response.get("ContentRange") != content_range):
        if body := response.get("Body"):
            body.close()
        raise SourceInspectionError(502, "The source provider did not confirm the inspected version, ETag, length and byte range; no preview bytes were delivered")


def preflight(key: str) -> ParserPreflight:
    """Label the parser route for an object key from its extension; unknown stays unknown_binary."""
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


def source_content_type(key: str, head: dict) -> str:
    """Resolve the reader MIME type from provider metadata and the filename.

    Inputs: object key and HEAD metadata. Output: media type. Effects: none.
    Prefer a specific provider type; use the filename for generic binary types.
    """
    reported = str(head.get("ContentType") or "").strip()
    if reported and reported.partition(";")[0].lower() not in {"application/octet-stream", "binary/octet-stream"}:
        return reported
    return mimetypes.guess_type(key)[0] or reported or "application/octet-stream"


def range_header(range_header: str | None, size: int) -> tuple[str | None, int, str | None]:
    """Validate one `bytes=` range; return the provider range, length and Content-Range, or raise 416."""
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
