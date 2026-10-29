"""Version-pinned original reads using the existing Intake credentials and S3 signer."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from urllib.parse import quote, unquote, urlsplit

import httpx

from ..config import _source_buckets_from_env
from ..object_store import ObjectStore, ObjectStoreError, StoreCredentials, configured_credentials
from .models import SourceVersion


class SourceReadError(RuntimeError):
    """A source read failed with a safe HTTP status, not a fabricated empty source."""

    def __init__(self, message: str, status: int = 503) -> None:
        super().__init__(message)
        self.status = status


class PinnedSourceReader:
    """Read only configured buckets and exact versions, reusing the existing HTTP client.

    Inputs: client, permitted provider/bucket pairs and existing credential resolver.
    Outputs: original bytes or a streamed response. Effects: signed GET requests only.
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        buckets: tuple[str, ...],
        prefix: str = "",
        credentials: Callable[[str], StoreCredentials] = configured_credentials,
    ):
        self.client = client
        self.buckets = frozenset(buckets)
        self.prefix = prefix
        self.credentials = credentials

    @classmethod
    def configured(cls, client: httpx.AsyncClient) -> PinnedSourceReader:
        """Reuse explicit Intake bucket and prefix settings; never invent a wider root."""
        import os

        return cls(
            client,
            buckets=_source_buckets_from_env(),
            prefix=os.getenv("INTAKE_CATALOG_PATH_PREFIX", ""),
        )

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
        if f"{location.scheme}:{location.netloc}" not in self.buckets:
            raise SourceReadError("Source bucket is outside the configured Intake scope", 403)
        if self.prefix and not key.startswith(self.prefix):
            raise SourceReadError("Source key is outside the configured Intake prefix", 403)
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
    async def open(self, source: SourceVersion) -> AsyncIterator[httpx.Response]:
        """Open the original VersionId or If-Match ETag and verify the returned identity."""
        scheme, bucket, key, version, etag = self.validate(source)
        query = "versionId=" + quote(version, safe="-_.~") if version else ""
        try:
            store = ObjectStore(self.credentials(scheme), bucket, self.client)
            headers = store._headers(
                "GET",
                key,
                {"accept-encoding": "identity", **({"if-match": etag} if etag else {})},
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
                if response.status_code != 200:
                    raise SourceReadError("Original-source read failed")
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

    async def read(self, source: SourceVersion, *, maximum_bytes: int) -> bytes:
        """Read within the selected decoder's capacity; oversize never becomes truncated success."""
        async with self.open(source) as response:
            length = response.headers.get("content-length")
            if length is not None:
                try:
                    expected = int(length)
                except ValueError as exc:
                    raise SourceReadError("Provider returned invalid source length") from exc
                if expected < 0:
                    raise SourceReadError("Provider returned invalid source length")
                if expected > maximum_bytes:
                    raise SourceReadError(
                        "This decoder cannot process that source size; original remains available",
                        413,
                    )
            else:
                expected = None
            chunks, size = [], 0
            async for chunk in response.aiter_raw():
                size += len(chunk)
                if size > maximum_bytes:
                    raise SourceReadError(
                        "This decoder cannot process that source size; original remains available",
                        413,
                    )
                chunks.append(chunk)
            if expected is not None and size != expected:
                raise SourceReadError("Original-source read was incomplete")
            return b"".join(chunks)
