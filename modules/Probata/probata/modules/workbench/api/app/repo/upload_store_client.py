# Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload)
"""Browser uploads straight to B2: multipart create, presigned UploadPart, list, complete and abort under ``uploads/``.

Matt, 2026-11-23 10:03: "I also need an upload button.  That will handle large file and directories and zips"; landing
``salem-data/uploads/<date>/<batch>/`` (his pick). The browser PUTs each part to a presigned URL; every other call is
made here, server side, with the B2 credentials the Platform API already mounts (``OBJECT_STORES_JSON`` scheme ``b2``,
the same document ``object_store_client`` and the Cell metadata writer use). Split out of
``object_store_client.py`` (300-line cap) and built on its ``get_store_client`` and ``validate_source_key``.

Every key is checked before a request is signed or sent: bucket ``salem-data`` only, under ``uploads/`` only, the key
exactly as given (never trimmed or rewritten), no ``..``, no backslash, no NUL/CR/LF, at most 1024 bytes.
"""

from __future__ import annotations

import math
import os

from botocore.exceptions import BotoCoreError, ClientError

from app.repo.object_store_client import MAX_SOURCE_KEY_LENGTH, get_store_client, validate_source_key


def upload_scheme() -> str:
    """Configured object-store locator scheme for browser uploads (defaults to 'b2')."""
    return (
        os.getenv("PROPRIA_UPLOAD_STORAGE_SCHEME")
        or os.getenv("PROPRIA_PRIMARY_STORAGE_SCHEME")
        or "b2"
    ).strip().lower()


def upload_bucket() -> str:
    """Configured bucket name for browser uploads (defaults to 'salem-data')."""
    return (
        os.getenv("PROPRIA_UPLOAD_STORAGE_BUCKET")
        or os.getenv("PROPRIA_PRIMARY_STORAGE_BUCKET")
        or "salem-data"
    ).strip()


UPLOAD_SCHEME = upload_scheme()
UPLOAD_BUCKET = upload_bucket()
UPLOAD_PREFIX = "uploads/"
MIB = 1 << 20
#: S3/B2 limits: every part but the last is at least 5 MiB and at most 5 GiB; at most 10,000 parts; B2 objects <= 10 TB.
MIN_PART_BYTES = 5 * MIB
MAX_PART_BYTES = 5 << 30
MAX_PARTS = 10_000
MAX_UPLOAD_BYTES = 10 * 10**12
#: Our default part: 64 MiB (a 50 GB file is 746 parts; a resume loses at most one part). Grows, in whole MiB, only
#: when a file would otherwise need more than 10,000 parts.
DEFAULT_PART_BYTES = 64 * MIB
#: Presigned part URLs live 4 hours; the browser asks for a fresh page whenever it needs one.
PRESIGN_SECONDS = 4 * 3600
MAX_URLS_PER_PAGE = 100
_FINAL = {"NoSuchUpload": 404, "NoSuchKey": 404, "InvalidPart": 409, "InvalidPartOrder": 409, "EntityTooSmall": 409,
          "EntityTooLarge": 409, "InvalidArgument": 400, "InvalidRequest": 400, "AccessDenied": 403}


class UploadStoreError(RuntimeError):
    """A B2 call failed: ``code`` (stable), ``status`` (HTTP status to answer), ``retryable`` (try the same call again)."""

    def __init__(self, code: str, message: str, status: int = 502, retryable: bool = True):
        super().__init__(message)
        self.code, self.status, self.retryable = code, status, retryable


def _provider(error: Exception, what: str) -> UploadStoreError:
    """Map a provider error to UploadStoreError without echoing credentials or request signatures."""
    if isinstance(error, ClientError):
        code = str(error.response.get("Error", {}).get("Code", "") or "ProviderError")
        status = _FINAL.get(code)
        if status is not None:
            return UploadStoreError("b2_" + code, f"B2 refused {what}: {code}", status, retryable=False)
        return UploadStoreError("b2_" + code, f"B2 {what} failed: {code}", 502, retryable=True)
    return UploadStoreError("b2_unreachable", f"B2 {what} failed: {type(error).__name__}", 503, retryable=True)


def part_plan(size: int) -> tuple[int, int]:
    """``(part_size, part_count)`` for a file of ``size`` bytes. Pure.

    64 MiB parts, grown to the next whole MiB above ``size / 10,000`` when needed, never below 5 MiB or above 5 GiB.
    An empty file is one empty part (the host writes it with one PUT instead). Raises ValueError for a negative size or
    one over 10 TB.
    """
    if type(size) is not int or size < 0 or size > MAX_UPLOAD_BYTES:
        raise ValueError("size must be a whole number of bytes from 0 to 10 TB")
    part = max(DEFAULT_PART_BYTES, MIN_PART_BYTES, math.ceil(size / MAX_PARTS / MIB) * MIB)
    part = min(part, MAX_PART_BYTES)
    count = max(1, math.ceil(size / part))
    if count > MAX_PARTS:
        raise ValueError("file needs more than 10,000 parts")
    return part, count


def validate_upload_key(key: str) -> str:
    """Return ``key`` unchanged when it is a safe key under ``uploads/``; ValueError otherwise. Pure."""
    if not isinstance(key, str) or not key.startswith(UPLOAD_PREFIX) or len(key.encode("utf-8")) > MAX_SOURCE_KEY_LENGTH:
        raise ValueError("upload keys live under uploads/ and are at most 1024 bytes")
    if validate_source_key(key) != key or any(part in ("", ".") for part in key.split("/")):
        raise ValueError("invalid upload key")
    return key


def _client():
    """The configured upload object-store client (``OBJECT_STORES_JSON`` scheme from ``upload_scheme()``); missing config is 503."""
    try:
        return get_store_client(upload_scheme())
    except (RuntimeError, ValueError) as error:
        raise UploadStoreError("b2_not_configured", str(error), 503, retryable=False) from None


def create_upload(key: str, content_type: str | None) -> str:
    """Start one multipart upload; return its upload ID. Effects: one CreateMultipartUpload in ``upload_bucket()``."""
    request = {"Bucket": upload_bucket(), "Key": validate_upload_key(key)}
    if content_type:
        request["ContentType"] = content_type
    try:
        upload_id = _client().create_multipart_upload(**request).get("UploadId")
    except (ClientError, BotoCoreError) as error:
        raise _provider(error, "starting the upload") from None
    if not upload_id:
        raise UploadStoreError("b2_no_upload_id", "B2 returned no upload ID", 502)
    return upload_id


def presign_parts(key: str, upload_id: str, *, first: int, count: int, part_count: int,
                  expires: int = PRESIGN_SECONDS) -> list[dict]:
    """Presigned UploadPart URLs for parts ``first`` .. ``first+count-1`` (capped at the file's last part and 100).

    Output: ``[{part_number, url}]``. Effects: signing only (no request is sent). The URL signs only the host, so the
    browser's PUT may carry any Content-Type; the response's ETag is what complete needs.
    """
    validate_upload_key(key)
    if not upload_id or type(first) is not int or type(count) is not int or first < 1 or count < 1:
        raise ValueError("first and count must be positive part numbers")
    last = min(first + min(count, MAX_URLS_PER_PAGE) - 1, part_count)
    client = _client()
    try:
        return [{"part_number": number,
                 "url": client.generate_presigned_url(
                     "upload_part", HttpMethod="PUT", ExpiresIn=expires,
                     Params={"Bucket": upload_bucket(), "Key": key, "UploadId": upload_id, "PartNumber": number})}
                for number in range(first, last + 1)]
    except (ClientError, BotoCoreError) as error:
        raise _provider(error, "signing part URLs") from None


def list_parts(key: str, upload_id: str) -> list[dict]:
    """Every part B2 has for this upload (for a resume): ``[{part_number, etag, size}]``, all pages."""
    request = {"Bucket": upload_bucket(), "Key": validate_upload_key(key), "UploadId": upload_id, "MaxParts": 1000}
    parts: list[dict] = []
    client = _client()
    try:
        while True:
            page = client.list_parts(**request)
            parts += [{"part_number": p["PartNumber"], "etag": p.get("ETag"), "size": p.get("Size")}
                      for p in page.get("Parts", [])]
            if not page.get("IsTruncated"):
                return parts
            request["PartNumberMarker"] = page["NextPartNumberMarker"]
    except (ClientError, BotoCoreError) as error:
        raise _provider(error, "listing the uploaded parts") from None


def complete_upload(key: str, upload_id: str, parts: list[dict]) -> dict:
    """Finish one upload from the browser's ``[{part_number, etag}]``; return ``{version_id, etag, size}``.

    Effects: one CompleteMultipartUpload, then one HEAD of the exact new version for its stored size.
    """
    validate_upload_key(key)
    ordered = sorted(parts, key=lambda p: p["part_number"])
    if not ordered or [p["part_number"] for p in ordered] != list(range(1, len(ordered) + 1)):
        raise UploadStoreError("parts_incomplete", "Parts must be numbered 1..n with none missing", 409, False)
    client = _client()
    bucket = upload_bucket()
    try:
        done = client.complete_multipart_upload(
            Bucket=bucket, Key=key, UploadId=upload_id,
            MultipartUpload={"Parts": [{"PartNumber": p["part_number"], "ETag": p["etag"]} for p in ordered]})
        version = done.get("VersionId")
        head = client.head_object(Bucket=bucket, Key=key, **({"VersionId": version} if version else {}))
    except (ClientError, BotoCoreError) as error:
        raise _provider(error, "completing the upload") from None
    return {"version_id": version or head.get("VersionId"), "etag": done.get("ETag"),
            "size": head.get("ContentLength")}


def head_upload(key: str) -> dict | None:
    """The current version of an uploaded key: ``{version_id, size}``, or None when B2 has no object there.

    Used when CompleteMultipartUpload succeeded at B2 but its answer was lost (the retry then gets NoSuchUpload).
    """
    try:
        head = _client().head_object(Bucket=upload_bucket(), Key=validate_upload_key(key))
    except ClientError as error:
        if str(error.response.get("Error", {}).get("Code", "")) in ("404", "NoSuchKey", "NotFound"):
            return None
        raise _provider(error, "reading the uploaded file") from None
    except BotoCoreError as error:
        raise _provider(error, "reading the uploaded file") from None
    return {"version_id": head.get("VersionId"), "size": head.get("ContentLength")}


def abort_upload(key: str, upload_id: str) -> None:
    """Abort one multipart upload; B2 drops its parts. An upload B2 no longer knows counts as aborted."""
    try:
        _client().abort_multipart_upload(Bucket=upload_bucket(), Key=validate_upload_key(key), UploadId=upload_id)
    except ClientError as error:
        if str(error.response.get("Error", {}).get("Code", "")) != "NoSuchUpload":
            raise _provider(error, "aborting the upload") from None
    except BotoCoreError as error:
        raise _provider(error, "aborting the upload") from None


def put_empty(key: str, content_type: str | None) -> str:
    """Write an empty file (a multipart upload cannot carry zero bytes); return its B2 version ID."""
    request = {"Bucket": upload_bucket(), "Key": validate_upload_key(key), "Body": b""}
    if content_type:
        request["ContentType"] = content_type
    try:
        version = _client().put_object(**request).get("VersionId")
    except (ClientError, BotoCoreError) as error:
        raise _provider(error, "writing the empty file") from None
    if not version:
        raise UploadStoreError("b2_no_version", "B2 returned no version for the empty file", 502)
    return version
