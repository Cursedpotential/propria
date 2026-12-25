"""S3-compatible object reads for the Coco super index.

> Byline: Claude Code · Opus 5 · 2026-09-22

The catalog lists objects that live in an S3-compatible bucket (Backblaze B2 for the
Consignatio vault). Nothing here mounts, copies or mutates a bucket: every read is a
bounded ranged ``GET`` or a streamed ``GET`` consumed in windows, and every call is
counted so a run can state exactly how much it read.

Credentials follow the convention Probata already uses
(``modules/workbench/api/app/types/source_roots.py``): ``OBJECT_STORES_JSON`` maps a
locator scheme to a credential document, and the document holds
``access_key_id`` / ``secret_access_key`` / ``endpoint_url`` / ``region``. A single
store may also be configured directly with ``INTAKE_OBJECT_STORE_CREDENTIALS``.

Signing is SigV4 done here rather than through botocore so the service keeps one
HTTP client (httpx) and no synchronous AWS SDK in the hot path.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import hmac
import json
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

import httpx

from propria_containerkit.storage_config import is_backblaze_endpoint

_EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()

DEFAULT_WINDOW_BYTES = 4 * 1024 * 1024


class ObjectStoreError(RuntimeError):
    """A bucket read failed. Never carries a provider body or a credential."""


@dataclass(frozen=True)
class StoreCredentials:
    access_key_id: str
    secret_access_key: str
    endpoint_url: str
    region: str

    @classmethod
    def from_document(cls, document: dict[str, object]) -> StoreCredentials:
        try:
            values = {
                name: str(document[name]).strip()
                for name in ("access_key_id", "secret_access_key", "endpoint_url", "region")
            }
        except KeyError:
            raise ObjectStoreError(
                "Object store credential document is missing a required field"
            ) from None
        parsed = urlsplit(values["endpoint_url"])
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ObjectStoreError("Object store endpoint_url must be an http(s) origin")
        if is_backblaze_endpoint(values["endpoint_url"]):
            raise ObjectStoreError("Backblaze B2 storage is retired")
        if parsed.query or parsed.fragment or parsed.path not in {"", "/"}:
            raise ObjectStoreError("Object store endpoint_url must be a bare origin")
        if not all(values.values()):
            raise ObjectStoreError("Object store credential document has an empty field")
        return cls(**values)  # type: ignore[arg-type]

    @classmethod
    def from_path(cls, path: str) -> StoreCredentials:
        try:
            with open(path, encoding="utf-8") as handle:
                document = json.load(handle)
        except (OSError, ValueError) as exc:
            raise ObjectStoreError(f"Object store credential document unreadable: {path}") from exc
        if not isinstance(document, dict):
            raise ObjectStoreError("Object store credential document must be a JSON object")
        return cls.from_document(document)


def primary_storage_scheme() -> str:
    from propria_containerkit.locations import primary_storage_scheme as configured_scheme

    return configured_scheme()


def _load_credentials(path: str, scheme: str | None = None):
    """Load either S3 StoreCredentials or Google Drive GDriveCredentials from JSON."""
    from .gdrive_store import GDriveCredentials, is_gdrive_document

    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ObjectStoreError(f"Object store credential document unreadable: {path}") from exc
    if not isinstance(document, dict):
        raise ObjectStoreError("Object store credential document must be a JSON object")
    if scheme == "gdrive" or is_gdrive_document(document):
        return GDriveCredentials.from_document(document)
    return StoreCredentials.from_document(document)


def credential_path(scheme: str, bucket: str | None = None) -> str:
    """Look up the exact scheme through the shared Platform registry."""
    from propria_containerkit.storage_config import source_credential_path

    try:
        return source_credential_path(scheme, bucket)
    except (KeyError, ValueError) as exc:
        raise ObjectStoreError(f"Invalid or missing store registration for {scheme!r}") from exc


def configured_credentials(scheme: str | None = None, bucket: str | None = None):
    """Resolve the selected store without allowing a global credential to override a pin."""
    selected = scheme if scheme is not None else primary_storage_scheme()
    if scheme is None and not os.getenv("OBJECT_STORES_JSON"):
        direct = os.getenv("INTAKE_OBJECT_STORE_CREDENTIALS", "").strip()
        if direct:
            return _load_credentials(direct, selected)
    return _load_credentials(credential_path(selected, bucket), selected)


def open_object_store(
    credentials,
    bucket: str,
    client: httpx.AsyncClient,
    *,
    counters: ReadCounters | None = None,
    vault: bool = False,
):
    """Build the matching async object store (GoogleDriveStore, CaseVaultStore, or ObjectStore)."""
    from .gdrive_store import GDriveCredentials, GoogleDriveStore

    if isinstance(credentials, GDriveCredentials):
        return GoogleDriveStore(credentials, bucket, client, counters=counters)
    if is_backblaze_endpoint(credentials.endpoint_url):
        raise ObjectStoreError("Backblaze B2 storage is retired")
    if vault:
        from .investigation.container_move import CaseVaultStore

        return CaseVaultStore(credentials, bucket, client, counters=counters)
    return ObjectStore(credentials, bucket, client, counters=counters)


def _sign(key: bytes, message: str) -> bytes:
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def canonical_query(params: dict[str, str] | None) -> str:
    """Encode query parameters exactly as SigV4 canonicalises them (sorted, strict escaping).

    Inputs: parameter mapping (a value of "" renders a bare subresource such as ``versions``).
    Output: the query string used both in the signature and on the wire. Effects: none.
    """
    if not params:
        return ""
    return "&".join(
        f"{quote(name, safe='-_.~')}={quote(value, safe='-_.~')}"
        for name, value in sorted(params.items())
    )


def _local(tag: str) -> str:
    """Drop an XML namespace from a tag name."""
    return tag.rsplit("}", 1)[-1]


@dataclass(frozen=True)
class ObjectVersion:
    """One listed object version with the provider coordinates a mark pins."""

    key: str
    version_id: str
    size: int
    last_modified: str
    etag: str
    is_latest: bool


@dataclass(frozen=True)
class VersionPage:
    """One page of a delimiter listing: folders, latest file versions and the resume markers."""

    prefixes: list[str]
    versions: list[ObjectVersion]
    next_key_marker: str | None
    next_version_marker: str | None


@dataclass
class ReadCounters:
    """Per-run accounting so a receipt can state exactly what was read from the bucket."""

    requests: int = 0
    bytes_read: int = 0
    objects: set[str] = field(default_factory=set)

    def record(self, key: str, size: int) -> None:
        self.requests += 1
        self.bytes_read += max(size, 0)
        self.objects.add(key)

    def snapshot(self) -> dict[str, int]:
        return {
            "b2_requests": self.requests,
            "b2_bytes_read": self.bytes_read,
            "b2_objects_touched": len(self.objects),
        }


class ObjectStore:
    """Read-only S3 access to one bucket. Never writes, deletes or lists the whole bucket."""

    def __init__(
        self,
        credentials: StoreCredentials,
        bucket: str,
        client: httpx.AsyncClient,
        *,
        counters: ReadCounters | None = None,
    ) -> None:
        if not bucket or "/" in bucket:
            raise ObjectStoreError("Object store bucket must be a single name")
        self.credentials = credentials
        self.bucket = bucket
        self.client = client
        self.counters = counters or ReadCounters()

    def _url(self, key: str, query: dict[str, str] | None = None) -> str:
        encoded = quote(key, safe="/~")
        base = f"{self.credentials.endpoint_url.rstrip('/')}/{self.bucket}/{encoded}"
        return base + ("?" + canonical_query(query) if query else "")

    def _headers(
        self,
        method: str,
        key: str,
        extra: dict[str, str] | None = None,
        *,
        query: str = "",
        payload_sha256: str = _EMPTY_SHA256,
    ) -> dict[str, str]:
        creds = self.credentials
        host = urlsplit(creds.endpoint_url).netloc
        now = _dt.datetime.now(_dt.UTC)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")
        canonical_uri = "/" + self.bucket + "/" + quote(key, safe="/~")
        headers = {"host": host, "x-amz-content-sha256": payload_sha256, "x-amz-date": amz_date}
        headers.update({name.lower(): value for name, value in (extra or {}).items()})
        signed_names = sorted(headers)
        canonical_headers = "".join(f"{name}:{headers[name]}\n" for name in signed_names)
        signed_headers = ";".join(signed_names)
        canonical_request = "\n".join(
            [method, canonical_uri, query, canonical_headers, signed_headers, payload_sha256]
        )
        scope = f"{date_stamp}/{creds.region}/s3/aws4_request"
        to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
            ]
        )
        signing_key = _sign(
            _sign(
                _sign(_sign(f"AWS4{creds.secret_access_key}".encode(), date_stamp), creds.region),
                "s3",
            ),
            "aws4_request",
        )
        signature = hmac.new(signing_key, to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
        headers["authorization"] = (
            f"AWS4-HMAC-SHA256 Credential={creds.access_key_id}/{scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )
        return headers

    async def head(self, key: str, *, version_id: str | None = None) -> tuple[int, str]:
        """Return (content length, last-modified) for one object. One request."""
        info = await self.head_object(key, version_id=version_id)
        return int(info["size"]), str(info["last_modified"])  # type: ignore[call-overload]

    async def head_object(self, key: str, *, version_id: str | None = None) -> dict[str, object]:
        """Read one object's provider metadata, optionally at an exact version.

        Inputs: key and optional version ID. Output: size, last_modified, etag, version_id and
        any Object Lock headers the provider returned. Effects: one signed HEAD, read only.
        Choose it to pin a member's version or to read an archive's retention state.
        """
        query = {"versionId": version_id} if version_id else None
        try:
            response = await self.client.request(
                "HEAD",
                self._url(key, query),
                headers=self._headers("HEAD", key, query=canonical_query(query)),
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ObjectStoreError(f"Object head failed for {key}") from exc
        self.counters.record(key, 0)
        headers = response.headers
        return {
            "size": int(headers.get("content-length", 0)),
            "last_modified": headers.get("last-modified", ""),
            "etag": headers.get("etag", "").strip('"'),
            "version_id": headers.get("x-amz-version-id", ""),
            "lock_mode": headers.get("x-amz-object-lock-mode", ""),
            "lock_retain_until": headers.get("x-amz-object-lock-retain-until-date", ""),
            "lock_legal_hold": headers.get("x-amz-object-lock-legal-hold", ""),
            "metadata": {
                name[len("x-amz-meta-") :]: value
                for name, value in headers.items()
                if name.lower().startswith("x-amz-meta-")
            },
        }

    async def read_range(
        self, key: str, start: int, length: int, *, version_id: str | None = None
    ) -> bytes:
        """Read exactly one bounded byte range. Never reads a whole large object."""
        if length <= 0:
            return b""
        end = start + length - 1
        query = {"versionId": version_id} if version_id else None
        try:
            response = await self.client.get(
                self._url(key, query),
                headers=self._headers(
                    "GET", key, {"range": f"bytes={start}-{end}"}, query=canonical_query(query)
                ),
            )
            if response.status_code not in {200, 206}:
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ObjectStoreError(f"Object range read failed for {key}") from exc
        payload = response.content
        self.counters.record(key, len(payload))
        return payload

    async def stream(
        self,
        key: str,
        *,
        window_bytes: int = DEFAULT_WINDOW_BYTES,
        version_id: str | None = None,
    ) -> AsyncIterator[bytes]:
        """Yield the object in bounded windows. Peak memory is one window, not the object."""
        query = {"versionId": version_id} if version_id else None
        try:
            request = self.client.build_request(
                "GET",
                self._url(key, query),
                headers=self._headers("GET", key, query=canonical_query(query)),
            )
            response = await self.client.send(request, stream=True)
            try:
                response.raise_for_status()
                read = 0
                async for window in response.aiter_bytes(window_bytes):
                    read += len(window)
                    yield window
            finally:
                await response.aclose()
        except httpx.HTTPError as exc:
            raise ObjectStoreError(f"Object stream failed for {key}") from exc
        self.counters.record(key, read)

    async def _bucket_get(self, params: dict[str, str]) -> ElementTree.Element:
        """Issue one signed bucket-level GET and parse the XML answer."""
        query = canonical_query(params)
        try:
            response = await self.client.get(
                self._url("", params), headers=self._headers("GET", "", query=query)
            )
            response.raise_for_status()
            root = ElementTree.fromstring(response.content)
        except (httpx.HTTPError, ElementTree.ParseError) as exc:
            raise ObjectStoreError("Bucket request failed: " + ",".join(sorted(params))) from exc
        self.counters.record("<bucket>", len(response.content))
        return root

    async def list_versions(
        self,
        prefix: str,
        *,
        delimiter: str | None = "/",
        key_marker: str | None = None,
        version_id_marker: str | None = None,
        max_keys: int = 200,
    ) -> VersionPage:
        """List one page of latest object versions and folders under a prefix.

        Inputs: key prefix, delimiter, resume markers and page size. Output: folders, the latest
        non-deleted version of each file (with its exact version ID) and the next markers.
        Effects: one signed ListObjectVersions, read only. Choose it over a plain listing
        whenever the version a mark pins matters; delete markers and older versions are skipped.
        """
        params = {"versions": "", "prefix": prefix, "max-keys": str(max_keys)}
        if delimiter:
            params["delimiter"] = delimiter
        if key_marker:
            params["key-marker"] = key_marker
        if version_id_marker:
            params["version-id-marker"] = version_id_marker
        root = await self._bucket_get(params)
        prefixes: list[str] = []
        versions: list[ObjectVersion] = []
        truncated = False
        next_key = next_version = None
        for element in root:
            tag = _local(element.tag)
            fields = {_local(child.tag): (child.text or "") for child in element}
            if tag == "CommonPrefixes":
                prefixes.append(fields.get("Prefix", ""))
            elif tag == "Version" and fields.get("IsLatest", "true").lower() == "true":
                versions.append(
                    ObjectVersion(
                        key=fields.get("Key", ""),
                        version_id=fields.get("VersionId", ""),
                        size=int(fields.get("Size", "0") or 0),
                        last_modified=fields.get("LastModified", ""),
                        etag=fields.get("ETag", "").strip('"'),
                        is_latest=True,
                    )
                )
            elif tag == "IsTruncated":
                truncated = (element.text or "").lower() == "true"
            elif tag == "NextKeyMarker":
                next_key = element.text or None
            elif tag == "NextVersionIdMarker":
                next_version = element.text or None
        if not truncated:
            next_key = next_version = None
        return VersionPage(prefixes, versions, next_key, next_version)

    async def object_lock_state(self) -> dict[str, str]:
        """Detect whether the bucket supports and enables Object Lock, without changing it.

        Output: {"enabled": "true"|"false"|"unknown", "default_mode", "detail"}. Effects: one
        signed GET ?object-lock. A refusal (access denied, not implemented) is reported as
        "unknown" with the HTTP status, never as "false": absence of evidence is not evidence.
        """
        params = {"object-lock": ""}
        try:
            response = await self.client.get(
                self._url("", params),
                headers=self._headers("GET", "", query=canonical_query(params)),
            )
        except httpx.HTTPError:
            return {"enabled": "unknown", "default_mode": "", "detail": "request failed"}
        if response.status_code == 404 and b"ObjectLockConfigurationNotFound" in response.content:
            return {"enabled": "false", "default_mode": "", "detail": "not configured on bucket"}
        if response.status_code != 200:
            return {
                "enabled": "unknown",
                "default_mode": "",
                "detail": f"provider answered HTTP {response.status_code}",
            }
        try:
            root = ElementTree.fromstring(response.content)
        except ElementTree.ParseError:
            return {"enabled": "unknown", "default_mode": "", "detail": "unreadable answer"}
        fields = {_local(e.tag): (e.text or "") for e in root.iter()}
        return {
            "enabled": "true" if fields.get("ObjectLockEnabled") == "Enabled" else "false",
            "default_mode": fields.get("Mode", ""),
            "detail": "read from bucket configuration",
        }
