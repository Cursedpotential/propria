"""Version-pinned original reads using the existing Intake credentials and S3 signer."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from urllib.parse import quote, unquote, urlsplit

import httpx

from ..object_store import ObjectStore, ObjectStoreError, StoreCredentials, configured_credentials
from .models import SourceVersion


class SourceReadError(RuntimeError):
    """A source read failed with a safe HTTP status, not a fabricated empty source.

    Args:
        message: Human readable error message.
        status: Optional HTTP status to surface; defaults to 503.
        headers: Optional dictionary of response headers when the error is
            caused by an HTTP response. Used when raising 416 errors to expose
            the correct ``Content-Range`` header.
    """

    def __init__(self, message: str, status: int = 503, *, headers: dict | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.headers = headers


_EXPLICIT_RANGE = re.compile(r"bytes=([0-9]+)-([0-9]+)")
_OPEN_RANGE = re.compile(r"bytes=([0-9]+)-")
_SUFFIX_RANGE = re.compile(r"bytes=-([0-9]+)")
_CONTENT_RANGE = re.compile(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)")
_UNSATISFIED_CONTENT_RANGE = re.compile(r"bytes \*/([0-9]+)")
_CONTENT_LENGTH = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class _ByteRange:
    """One requested byte interval, before the provider supplies its total size."""

    start: int | None
    end: int | None
    suffix_length: int | None

    @classmethod
    def parse(cls, value: str) -> _ByteRange:
        """Parse exactly one supported byte range or fail before provider I/O."""
        match = _EXPLICIT_RANGE.fullmatch(value)
        if match is not None:
            try:
                start, end = (int(part) for part in match.groups())
            except ValueError as exc:
                raise SourceReadError("Requested byte range is invalid", 416) from exc
            if start > end:
                raise SourceReadError("Requested byte range is invalid", 416)
            return cls(start=start, end=end, suffix_length=None)

        match = _OPEN_RANGE.fullmatch(value)
        if match is not None:
            try:
                start = int(match.group(1))
            except ValueError as exc:
                raise SourceReadError("Requested byte range is invalid", 416) from exc
            return cls(start=start, end=None, suffix_length=None)

        match = _SUFFIX_RANGE.fullmatch(value)
        if match is not None:
            try:
                suffix_length = int(match.group(1))
            except ValueError as exc:
                raise SourceReadError("Requested byte range is invalid", 416) from exc
            if suffix_length <= 0:
                raise SourceReadError("Requested byte range is invalid", 416)
            return cls(start=None, end=None, suffix_length=suffix_length)

        raise SourceReadError("Requested byte range is invalid", 416)

    def matches(self, start: int, end: int, total: int) -> bool:
        """Match provider metadata after clamping only at the object's size."""
        if self.suffix_length is not None:
            expected_start = max(0, total - self.suffix_length)
            expected_end = total - 1
        else:
            expected_start = self.start
            expected_end = total - 1 if self.end is None else min(self.end, total - 1)
        return expected_start is not None and (start == expected_start and end == expected_end)


class PinnedSourceReader:
    """Read only configured buckets and exact versions, reusing the existing HTTP client.

    Inputs: client, permitted (provider:bucket, key prefix) roots and the credential resolver.
    Outputs: original bytes or a streamed response. Effects: signed GET requests only.
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        roots: tuple[tuple[str, str], ...],
        credentials: Callable[[str], StoreCredentials] = configured_credentials,
    ):
        self.client = client
        self.roots = roots
        self.credentials = credentials

    @classmethod
    def configured(cls, client: httpx.AsyncClient) -> PinnedSourceReader:
        """Permit exactly the roots in SOURCE_ROOTS_JSON (or its owner default); nothing wider."""
        from ..investigation.container_models import ROOTS_ENV, configured_roots

        try:
            roots = configured_roots().values()
        except ValueError as exc:
            raise SourceReadError(f"{ROOTS_ENV} is invalid: {exc}", 503) from None
        return cls(client, roots=tuple((f"{r.scheme}:{r.bucket}", r.prefix) for r in roots))

    def validate(self, source: SourceVersion) -> tuple[str, str, str, str | None, str | None]:
        """Check existing source scope and pins without reading bytes or requiring parse success."""
        location = urlsplit(source.source_ref)
        key = unquote(location.path.removeprefix("/"))
        if (
            location.scheme in {"file", "http", "https", "upload", ""}
            or location.query
            or location.fragment
            or location.username
            or location.password
            or not location.netloc
            or not key
        ):
            raise SourceReadError("Expected a configured object-store source reference", 422)
        bucket = f"{location.scheme}:{location.netloc}"
        if not any(b == bucket and key.startswith(prefix) for b, prefix in self.roots):
            raise SourceReadError(
                f"{bucket}/{key} is outside every root in SOURCE_ROOTS_JSON; add its root there",
                403,
            )
        etag = source.metadata.get("etag")
        if etag is not None and (not isinstance(etag, str) or not etag.strip()):
            raise SourceReadError("Source ETag must be a nonempty string", 422)
        version = source.provider_version_id
        if not version and not etag:
            raise SourceReadError(
                "An exact provider version or ETag is required to reopen this source", 409
            )
        if version == "null" and not etag:
            raise SourceReadError(
                "An unversioned object requires an ETag, not a null version pin", 409
            )
        return location.scheme, location.netloc, key, version, etag

    @asynccontextmanager
    async def open(
        self, source: SourceVersion, *, byte_range: str | None = None
    ) -> AsyncIterator[httpx.Response]:
        """Open the original VersionId or If-Match ETag and verify the returned identity.

        Args:
            source: SourceVersion instance identifying the pinned source.
            byte_range: Optional RFC7233 byte-range request string. It is parsed and
                validated before the request is issued; malformed ranges raise
                :class:`SourceReadError` 416.
        """
        scheme, bucket, key, version, etag = self.validate(source)
        requested_range = _ByteRange.parse(byte_range) if byte_range is not None else None
        query = "versionId=" + quote(version, safe="-_.~") if version else ""
        try:
            store = ObjectStore(self.credentials(scheme), bucket, self.client)
            headers = store._headers(
                "GET",
                key,
                {
                    "accept-encoding": "identity",
                    **({"if-match": etag} if etag else {}),
                    **({"range": byte_range} if byte_range is not None else {}),
                },
                query=query,
            )
            url = store._url(key) + ("?" + query if query else "")
            async with self.client.stream(
                "GET", url, headers=headers, follow_redirects=False
            ) as response:
                if response.status_code == 404:
                    raise SourceReadError("The pinned original is unavailable", 404)
                if response.status_code == 412:
                    raise SourceReadError("The original no longer matches its ETag", 409)
                if response.status_code == 416:
                    content_range = response.headers.get("content-range")
                    error_headers = None
                    if content_range is not None and _UNSATISFIED_CONTENT_RANGE.fullmatch(
                        content_range
                    ):
                        error_headers = {"content-range": content_range}
                    raise SourceReadError(
                        "The requested byte range is not satisfiable",
                        416,
                        headers=error_headers,
                    )
                if response.status_code not in {200, 206}:
                    raise SourceReadError("Original-source read failed")
                if response.status_code == 206:
                    if requested_range is None:
                        raise SourceReadError(
                            "Provider returned an unrequested partial response", 502
                        )
                    content_range = response.headers.get("content-range")
                    match = (
                        _CONTENT_RANGE.fullmatch(content_range)
                        if content_range is not None
                        else None
                    )
                    if match is None:
                        raise SourceReadError("Provider returned invalid range metadata", 502)
                    try:
                        range_start, range_end, total = (int(part) for part in match.groups())
                    except ValueError as exc:
                        raise SourceReadError(
                            "Provider returned invalid range metadata", 502
                        ) from exc
                    if not 0 <= range_start <= range_end < total or not requested_range.matches(
                        range_start, range_end, total
                    ):
                        raise SourceReadError("Provider returned invalid range metadata", 502)
                    content_length = response.headers.get("content-length")
                    if content_length is not None:
                        if _CONTENT_LENGTH.fullmatch(content_length) is None:
                            raise SourceReadError("Provider returned invalid range metadata", 502)
                        try:
                            length = int(content_length)
                        except ValueError as exc:
                            raise SourceReadError(
                                "Provider returned invalid range metadata", 502
                            ) from exc
                        if length != range_end - range_start + 1:
                            raise SourceReadError("Provider returned invalid range metadata", 502)
                if version and response.headers.get("x-amz-version-id") != version:
                    raise SourceReadError(
                        "Provider returned a different or unidentified source version", 409
                    )
                if etag and response.headers.get("etag", "").strip('"') != etag.strip('"'):
                    raise SourceReadError("Provider returned a different source ETag", 409)
                yield response
        except SourceReadError:
            raise
        except (httpx.HTTPError, ObjectStoreError, OSError, ValueError) as exc:
            raise SourceReadError("Original-source storage is unavailable") from exc

    async def read(self, source: SourceVersion, *, maximum_bytes: int | None = None) -> bytes:
        """Read the whole pinned original; a short read is an error, never a truncated success.

        ``maximum_bytes`` is an optional caller bound; by default there is no size cap.
        """
        async with self.open(source) as response:
            length = response.headers.get("content-length")
            if length is not None:
                try:
                    expected = int(length)
                except ValueError as exc:
                    raise SourceReadError("Provider returned invalid source length") from exc
                if expected < 0:
                    raise SourceReadError("Provider returned invalid source length")
                if maximum_bytes is not None and expected > maximum_bytes:
                    raise SourceReadError(
                        "This decoder cannot process that source size; original remains available",
                        413,
                    )
            else:
                expected = None
            chunks, size = [], 0
            async for chunk in response.aiter_raw():
                size += len(chunk)
                if maximum_bytes is not None and size > maximum_bytes:
                    raise SourceReadError(
                        "This decoder cannot process that source size; original remains available",
                        413,
                    )
                chunks.append(chunk)
            if expected is not None and size != expected:
                raise SourceReadError("Original-source read was incomplete")
            return b"".join(chunks)
