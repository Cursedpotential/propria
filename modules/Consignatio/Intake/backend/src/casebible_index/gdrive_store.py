"""Direct in-process Google Drive API v3 object store using httpx and stdlib."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from collections import deque
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import BinaryIO
from urllib.parse import quote, urlsplit

import httpx

from .archive_members import RangedFile
from .object_store import (
    DEFAULT_WINDOW_BYTES,
    ObjectStoreError,
    ObjectVersion,
    ReadCounters,
    VersionPage,
)

_FOLDER_MIME = "application/vnd.google-apps.folder"
_SHORTCUT_MIME = "application/vnd.google-apps.shortcut"
_FILE_FIELDS = (
    "id,name,mimeType,size,modifiedTime,md5Checksum,sha256Checksum,"
    "headRevisionId,appProperties,trashed,capabilities(canTrash)"
)
_RETRY_STATUSES = frozenset({429, 503})
_MAX_RETRIES = 4
_RETRY_BASE_SECONDS = 0.2


def is_gdrive_document(doc: dict[str, object]) -> bool:
    """Return True when a credential document configures Google Drive OAuth."""
    return isinstance(doc, dict) and (
        doc.get("type") == "gdrive_oauth" or "refresh_token" in doc
    )


def _validate_http_url(url: str, label: str, *, bare_origin: bool = False) -> str:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ObjectStoreError(f"Google Drive {label} must be an http(s) URL")
    if parsed.query or parsed.fragment:
        raise ObjectStoreError(f"Google Drive {label} must not carry a query or fragment")
    if bare_origin and parsed.path not in {"", "/"}:
        raise ObjectStoreError(f"Google Drive {label} must be a bare origin")
    return url.rstrip("/")


def _escape_q(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def _split_key(key: str) -> tuple[str, str]:
    parts = [part for part in key.split("/") if part]
    if not parts:
        raise ObjectStoreError("Google Drive object key must not be empty")
    return "/".join(parts[:-1]), parts[-1]


def parse_version_id(version_id: str) -> tuple[str, str | None]:
    """Split a Google Drive version pin ``<fileId>:<revId>`` into its parts."""
    if not version_id:
        raise ObjectStoreError("Google Drive version_id must not be empty")
    if ":" in version_id:
        file_id, rev_id = version_id.split(":", 1)
        if not file_id or not rev_id:
            raise ObjectStoreError("Invalid Google Drive version_id")
        return file_id, rev_id
    return version_id, None


def _format_version(file_meta: dict[str, object]) -> str:
    file_id = str(file_meta.get("id") or "").strip()
    if not file_id:
        raise ObjectStoreError("Google Drive file metadata missing id")
    rev_id = str(file_meta.get("headRevisionId") or "").strip()
    return f"{file_id}:{rev_id}" if rev_id else file_id


def _retry_delay(response: httpx.Response, attempt: int) -> float:
    raw = response.headers.get("retry-after", "").strip()
    if raw:
        try:
            return min(max(float(raw), 0.0), 10.0)
        except ValueError:
            pass
    return min(_RETRY_BASE_SECONDS * (2**attempt), 4.0)


@dataclass(frozen=True)
class GDriveCredentials:
    """OAuth2 credentials and root folder configuration for Google Drive v3."""

    client_id: str
    client_secret: str
    refresh_token: str
    root_folder_id: str = "root"
    api_base: str = "https://www.googleapis.com"
    token_url: str = "https://oauth2.googleapis.com/token"

    @classmethod
    def from_document(cls, doc: dict[str, object]) -> GDriveCredentials:
        if not isinstance(doc, dict):
            raise ObjectStoreError("Google Drive credential document must be a JSON object")
        nested: dict[str, object] = {}
        for container_key in ("installed", "web", "oauth", "client"):
            candidate = doc.get(container_key)
            if isinstance(candidate, dict):
                nested = candidate
                break

        def pick(*names: str, default: str | None = None) -> str:
            for source in (doc, nested):
                for name in names:
                    val = source.get(name)
                    if isinstance(val, str) and val.strip():
                        return val.strip()
            if default is not None:
                return default
            raise ObjectStoreError(
                f"Google Drive credential document is missing {names[0]}"
            )

        client_id = pick("client_id")
        client_secret = pick("client_secret")
        refresh_token = pick("refresh_token")
        root_folder_id = pick("root_folder_id", default="root")
        api_base = _validate_http_url(
            pick("api_base", default="https://www.googleapis.com"),
            "api_base",
            bare_origin=True,
        )
        token_url = _validate_http_url(
            pick("token_url", "token_uri", default="https://oauth2.googleapis.com/token"),
            "token_url",
        )
        return cls(
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
            root_folder_id=root_folder_id,
            api_base=api_base,
            token_url=token_url,
        )

    @classmethod
    def from_path(cls, path: str) -> GDriveCredentials:
        try:
            with open(path, encoding="utf-8") as handle:
                document = json.load(handle)
        except (OSError, ValueError) as exc:
            raise ObjectStoreError(
                f"Google Drive credential document unreadable: {path}"
            ) from exc
        if not isinstance(document, dict):
            raise ObjectStoreError("Google Drive credential document must be a JSON object")
        return cls.from_document(document)


class GoogleDriveStore:
    """Async Google Drive API v3 store matching the ObjectStore + CaseVaultStore interface."""

    def __init__(
        self,
        credentials: GDriveCredentials,
        bucket: str,
        client: httpx.AsyncClient,
        *,
        counters: ReadCounters | None = None,
    ) -> None:
        self.credentials = credentials
        self.bucket = bucket
        self.client = client
        self.counters = counters or ReadCounters()
        self._folder_cache: dict[str, str] = {}
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0
        self._token_lock = asyncio.Lock()

    def _api_url(self, path: str) -> str:
        return f"{self.credentials.api_base.rstrip('/')}{path}"

    async def _get_access_token(self, *, force: bool = False) -> str:
        if (
            not force
            and self._access_token is not None
            and time.monotonic() < self._token_expires_at - 30.0
        ):
            return self._access_token

        previous = self._access_token
        async with self._token_lock:
            if (
                not force
                and self._access_token is not None
                and time.monotonic() < self._token_expires_at - 30.0
            ):
                return self._access_token
            if force and self._access_token is not None and self._access_token != previous:
                return self._access_token

            payload = {
                "client_id": self.credentials.client_id,
                "client_secret": self.credentials.client_secret,
                "refresh_token": self.credentials.refresh_token,
                "grant_type": "refresh_token",
            }
            response: httpx.Response | None = None
            for attempt in range(_MAX_RETRIES + 1):
                try:
                    response = await self.client.post(self.credentials.token_url, data=payload)
                except httpx.HTTPError as exc:
                    if attempt == _MAX_RETRIES:
                        raise ObjectStoreError("Google Drive OAuth token refresh failed") from exc
                    await asyncio.sleep(min(_RETRY_BASE_SECONDS * (2**attempt), 4.0))
                    continue
                if response.status_code in _RETRY_STATUSES and attempt < _MAX_RETRIES:
                    await asyncio.sleep(_retry_delay(response, attempt))
                    continue
                break

            if response is None or response.status_code != 200:
                status = response.status_code if response is not None else "unknown"
                raise ObjectStoreError(f"Google Drive OAuth token refresh returned HTTP {status}")
            try:
                data = response.json()
            except ValueError as exc:
                raise ObjectStoreError("Google Drive OAuth token response is not JSON") from exc
            token = data.get("access_token") if isinstance(data, dict) else None
            if not isinstance(token, str) or not token:
                raise ObjectStoreError("Google Drive OAuth token response missing access_token")
            raw_expires = data.get("expires_in", 3600)
            try:
                expires_in = float(raw_expires)
            except (TypeError, ValueError):
                expires_in = 3600.0
            self._access_token = token
            self._token_expires_at = time.monotonic() + max(expires_in, 0.0)
            return token

    async def _request(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
        json_body: dict[str, object] | None = None,
        content: bytes | AsyncIterator[bytes] | None = None,
    ) -> httpx.Response:
        refreshed_auth = False
        token = await self._get_access_token()
        for attempt in range(_MAX_RETRIES + 1):
            if attempt and content is not None and not isinstance(content, bytes):
                raise ObjectStoreError("Cannot replay a consumed upload stream. Recheck the destination before retrying.")
            req_headers = dict(headers or {})
            req_headers["authorization"] = f"Bearer {token}"
            try:
                response = await self.client.request(
                    method,
                    url,
                    params=params,
                    headers=req_headers,
                    json=json_body,
                    content=content,
                )
            except httpx.HTTPError as exc:
                if attempt == _MAX_RETRIES:
                    raise ObjectStoreError(f"Google Drive {method} request failed") from exc
                await asyncio.sleep(min(_RETRY_BASE_SECONDS * (2**attempt), 4.0))
                continue

            if response.status_code == 401 and not refreshed_auth:
                refreshed_auth = True
                token = await self._get_access_token(force=True)
                continue
            if response.status_code in _RETRY_STATUSES and attempt < _MAX_RETRIES:
                await asyncio.sleep(_retry_delay(response, attempt))
                continue
            if response.status_code == 404:
                self._folder_cache.clear()
            return response

        raise ObjectStoreError(f"Google Drive {method} request exhausted retries")

    async def _json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, object] | None = None,
        ok_statuses: tuple[int, ...] = (200,),
        context: str,
    ) -> dict[str, object]:
        response = await self._request(method, url, params=params, json_body=json_body)
        if response.status_code not in ok_statuses:
            raise ObjectStoreError(f"Google Drive {context} returned HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise ObjectStoreError(f"Google Drive {context} returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise ObjectStoreError(f"Google Drive {context} returned unexpected payload")
        return data

    async def _find_child(
        self, parent_id: str, name: str, *, folder_only: bool = False
    ) -> dict[str, object] | None:
        clauses = [
            f"name = '{_escape_q(name)}'",
            f"'{_escape_q(parent_id)}' in parents",
            "trashed = false",
        ]
        if folder_only:
            clauses.append(f"(mimeType = '{_FOLDER_MIME}' or mimeType = '{_SHORTCUT_MIME}')")
        else:
            clauses.append(f"mimeType != '{_FOLDER_MIME}'")
        data = await self._json(
            "GET",
            self._api_url("/drive/v3/files"),
            params={
                "q": " and ".join(clauses),
                "fields": f"nextPageToken,files({_FILE_FIELDS},shortcutDetails(targetId,targetMimeType))",
                "pageSize": "2",
                "orderBy": "modifiedTime desc",
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            },
            context="files.list",
        )
        files = data.get("files")
        if isinstance(files, list) and (len(files) > 1 or data.get("nextPageToken")):
            raise ObjectStoreError(f"Google Drive has ambiguous children named {name!r}")
        if isinstance(files, list) and files and isinstance(files[0], dict):
            if folder_only and files[0].get("mimeType") == _SHORTCUT_MIME:
                target = files[0].get("shortcutDetails") or {}
                if target.get("targetMimeType") != _FOLDER_MIME or not target.get("targetId"):
                    raise ObjectStoreError("Drive shortcut does not resolve to a folder")
                return {"id": target["targetId"], "mimeType": _FOLDER_MIME}
            return files[0]
        return None

    async def _resolve_folder(self, folder_path: str) -> str | None:
        parts = [part for part in folder_path.split("/") if part]
        if not parts:
            return self.credentials.root_folder_id
        normalized = "/".join(parts)
        cached = self._folder_cache.get(normalized)
        if cached:
            return cached

        parent_id = self.credentials.root_folder_id
        built: list[str] = []
        for segment in parts:
            built.append(segment)
            subpath = "/".join(built)
            hit = self._folder_cache.get(subpath)
            if hit:
                parent_id = hit
                continue
            found = await self._find_child(parent_id, segment, folder_only=True)
            if found is None:
                return None
            folder_id = str(found.get("id") or "")
            if not folder_id:
                return None
            self._folder_cache[subpath] = folder_id
            parent_id = folder_id
        return parent_id

    async def ensure_folder(self, folder_path: str) -> str:
        """Resolve or create each segment of ``folder_path`` under ``root_folder_id``."""
        parts = [part for part in folder_path.split("/") if part]
        if not parts:
            return self.credentials.root_folder_id
        normalized = "/".join(parts)
        cached = self._folder_cache.get(normalized)
        if cached:
            return cached

        for attempt in range(2):
            try:
                parent_id = self.credentials.root_folder_id
                built: list[str] = []
                for segment in parts:
                    built.append(segment)
                    subpath = "/".join(built)
                    hit = self._folder_cache.get(subpath)
                    if hit:
                        parent_id = hit
                        continue
                    found = await self._find_child(parent_id, segment, folder_only=True)
                    if found is not None and found.get("id"):
                        folder_id = str(found["id"])
                    else:
                        created = await self._json(
                            "POST",
                            self._api_url("/drive/v3/files"),
                            params={"fields": "id", "supportsAllDrives": "true"},
                            json_body={
                                "name": segment,
                                "mimeType": _FOLDER_MIME,
                                "parents": [parent_id],
                            },
                            context="folder create",
                        )
                        folder_id = str(created.get("id") or "")
                        if not folder_id:
                            raise ObjectStoreError("Google Drive folder create missing id")
                    self._folder_cache[subpath] = folder_id
                    parent_id = folder_id
                return parent_id
            except ObjectStoreError:
                if attempt == 0 and not self._folder_cache:
                    # A 404 inside a stale cached parent cleared the cache; retry once cleanly.
                    continue
                raise

        raise ObjectStoreError(f"Failed to ensure Google Drive folder: {folder_path}")

    async def _resolve_file(self, key: str) -> dict[str, object] | None:
        folder_path, filename = _split_key(key)
        folder_id = await self._resolve_folder(folder_path)
        if folder_id is None:
            return None
        return await self._find_child(folder_id, filename, folder_only=False)

    async def _get_file_by_id(
        self, file_id: str, *, allow_not_found: bool = False
    ) -> dict[str, object] | None:
        response = await self._request(
            "GET",
            self._api_url(f"/drive/v3/files/{quote(file_id, safe='')}"),
            params={"fields": _FILE_FIELDS, "supportsAllDrives": "true"},
        )
        if response.status_code == 404 and allow_not_found:
            return None
        if response.status_code != 200:
            raise ObjectStoreError(
                f"Google Drive files.get returned HTTP {response.status_code}"
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise ObjectStoreError("Google Drive files.get returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise ObjectStoreError("Google Drive files.get returned unexpected payload")
        return data

    async def _get_revision(self, file_id: str, rev_id: str) -> dict[str, object]:
        return await self._json(
            "GET",
            self._api_url(
                f"/drive/v3/files/{quote(file_id, safe='')}/revisions/{quote(rev_id, safe='')}"
            ),
            params={"fields": "id,size,modifiedTime,md5Checksum,keepForever"},
            context="revisions.get",
        )

    async def head(self, key: str, *, version_id: str | None = None) -> tuple[int, str]:
        """Return (content length, last-modified) for one object."""
        info = await self.head_object(key, version_id=version_id)
        return int(info["size"]), str(info["last_modified"])  # type: ignore[call-overload]

    async def head_object(self, key: str, *, version_id: str | None = None) -> dict[str, object]:
        """Read one object's Drive metadata, optionally at an exact ``<fileId>:<revId>``."""
        if version_id is None:
            meta = await self._resolve_file(key)
            if meta is None:
                raise ObjectStoreError(f"Object head failed for {key}")
            resolved_version = _format_version(meta)
        else:
            file_id, rev_id = parse_version_id(version_id)
            meta = await self._get_file_by_id(file_id)
            assert meta is not None
            head_rev = str(meta.get("headRevisionId") or "").strip()
            if rev_id is not None and head_rev != rev_id:
                rev_meta = await self._get_revision(file_id, rev_id)
                meta = {
                    **meta,
                    "size": rev_meta.get("size", meta.get("size", 0)),
                    "modifiedTime": rev_meta.get("modifiedTime", meta.get("modifiedTime", "")),
                    "md5Checksum": rev_meta.get("md5Checksum", meta.get("md5Checksum", "")),
                    "headRevisionId": rev_id,
                    "sha256Checksum": "",
                }
            resolved_version = _format_version(meta)

        self.counters.record(key, 0)
        app_props = meta.get("appProperties")
        metadata = (
            {str(k): str(v) for k, v in app_props.items()}
            if isinstance(app_props, dict)
            else {}
        )
        return {
            "size": int(meta.get("size") or 0),  # type: ignore[call-overload]
            "last_modified": str(meta.get("modifiedTime") or ""),
            "sha256": str(meta.get("sha256Checksum") or ""),
            "etag": str(meta.get("md5Checksum") or meta.get("sha256Checksum") or ""),
            "version_id": resolved_version,
            "lock_mode": "",
            "lock_retain_until": "",
            "lock_legal_hold": "",
            "metadata": metadata,
        }

    async def head_optional(self, key: str, version: str = "", *, include_provider_md5=False) -> dict[str, object] | None:
        """Return ``{version, size, copy_metadata}`` for ``key``, or None when absent."""
        meta = await self._resolve_file(key)
        if meta is None:
            return None
        pin = _format_version(meta)
        if not pin or (version and pin != version):
            raise ObjectStoreError("Google Drive did not confirm the requested version")
        self.counters.record(key, 0)
        copy_metadata: dict[str, str] = {}
        mime_type = meta.get("mimeType")
        if isinstance(mime_type, str) and mime_type:
            copy_metadata["content-type"] = mime_type
        app_props = meta.get("appProperties")
        if isinstance(app_props, dict):
            for prop_key, prop_val in app_props.items():
                copy_metadata[str(prop_key)] = str(prop_val)
        return {
            "version": pin,
            "can_trash": (meta.get("capabilities") or {}).get("canTrash") is True,
            "size": int(meta.get("size") or 0),  # type: ignore[call-overload]
            "sha256": str(meta.get("sha256Checksum") or ""),
            **({"provider_md5": str(meta.get("md5Checksum") or "")} if include_provider_md5 else {}),
            "copy_metadata": copy_metadata,
        }

    async def _resolve_media_url(self, key: str, version_id: str | None) -> str:
        if version_id is None:
            meta = await self._resolve_file(key)
            if meta is None or not meta.get("id"):
                raise ObjectStoreError(f"Object not found for {key}")
            file_id = str(meta["id"])
            return self._api_url(
                f"/drive/v3/files/{quote(file_id, safe='')}?alt=media&supportsAllDrives=true"
            )

        file_id, rev_id = parse_version_id(version_id)
        if rev_id is not None:
            return self._api_url(
                f"/drive/v3/files/{quote(file_id, safe='')}"
                f"/revisions/{quote(rev_id, safe='')}?alt=media"
            )
        return self._api_url(
            f"/drive/v3/files/{quote(file_id, safe='')}?alt=media&supportsAllDrives=true"
        )

    async def read_range(
        self, key: str, start: int, length: int, *, version_id: str | None = None
    ) -> bytes:
        """Read one bounded byte range via Drive ``alt=media``."""
        if start < 0:
            raise ObjectStoreError("Range start must be non-negative")
        if length <= 0:
            return b""
        url = await self._resolve_media_url(key, version_id)
        end = start + length - 1
        response = await self._request(
            "GET",
            url,
            headers={"range": f"bytes={start}-{end}"},
        )
        if response.status_code not in {200, 206}:
            raise ObjectStoreError(
                f"Object range read failed for {key} (HTTP {response.status_code})"
            )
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
        """Yield the object in bounded windows."""
        url = await self._resolve_media_url(key, version_id)
        refreshed_auth = False
        token = await self._get_access_token()
        response: httpx.Response | None = None

        for attempt in range(_MAX_RETRIES + 1):
            request = self.client.build_request(
                "GET", url, headers={"authorization": f"Bearer {token}"}
            )
            try:
                response = await self.client.send(request, stream=True)
            except httpx.HTTPError as exc:
                if attempt == _MAX_RETRIES:
                    raise ObjectStoreError(f"Object stream failed for {key}") from exc
                await asyncio.sleep(min(_RETRY_BASE_SECONDS * (2**attempt), 4.0))
                continue

            if response.status_code == 401 and not refreshed_auth:
                await response.aclose()
                refreshed_auth = True
                token = await self._get_access_token(force=True)
                continue
            if response.status_code in _RETRY_STATUSES and attempt < _MAX_RETRIES:
                delay = _retry_delay(response, attempt)
                await response.aclose()
                await asyncio.sleep(delay)
                continue
            if response.status_code == 404:
                self._folder_cache.clear()
            break

        if response is None:
            raise ObjectStoreError(f"Object stream failed for {key}")

        read = 0
        try:
            if response.status_code not in {200, 206}:
                raise ObjectStoreError(
                    f"Object stream failed for {key} (HTTP {response.status_code})"
                )
            async for window in response.aiter_bytes(window_bytes):
                read += len(window)
                yield window
        except httpx.HTTPError as exc:
            raise ObjectStoreError(f"Object stream failed for {key}") from exc
        finally:
            await response.aclose()
        self.counters.record(key, read)

    async def _list_folder_page(
        self, folder_id: str, page_size: str, page_token: str | None
    ) -> dict[str, object]:
        params: dict[str, str] = {
            "q": f"'{_escape_q(folder_id)}' in parents and trashed = false",
            "fields": f"nextPageToken,files({_FILE_FIELDS},shortcutDetails(targetMimeType))",
            "pageSize": page_size,
            "orderBy": "folder,name",
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        if page_token:
            params["pageToken"] = page_token
        response = await self._request("GET", self._api_url("/drive/v3/files"), params=params)
        if response.status_code != 200:
            raise ObjectStoreError(
                f"Google Drive files.list returned HTTP {response.status_code}"
            )
        self.counters.record("<bucket>", len(response.content))
        try:
            data = response.json()
        except ValueError as exc:
            raise ObjectStoreError("Google Drive files.list returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise ObjectStoreError("Google Drive files.list returned unexpected payload")
        return data

    async def list_versions(
        self,
        prefix: str,
        *,
        delimiter: str | None = "/",
        key_marker: str | None = None,
        version_id_marker: str | None = None,
        max_keys: int = 200,
    ) -> VersionPage:
        """List one page of files and subfolders under ``prefix``."""
        del version_id_marker  # Drive pages by opaque nextPageToken in key_marker.
        cleaned = prefix.lstrip("/")
        if not cleaned:
            folder_path, name_prefix, base_prefix = "", "", ""
        elif cleaned.endswith("/"):
            folder_path = cleaned.strip("/")
            name_prefix = ""
            base_prefix = f"{folder_path}/" if folder_path else ""
        else:
            parts = [p for p in cleaned.split("/") if p]
            folder_path = "/".join(parts[:-1])
            name_prefix = parts[-1]
            base_prefix = f"{folder_path}/" if folder_path else ""

        root_id = await self._resolve_folder(folder_path)
        if root_id is None:
            return VersionPage([], [], None, None)

        page_size = str(min(max(max_keys, 1), 1000))

        if delimiter:
            data = await self._list_folder_page(root_id, page_size, key_marker)
            prefixes: list[str] = []
            versions: list[ObjectVersion] = []
            for item in data.get("files") or []:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or "")
                if name_prefix and not name.startswith(name_prefix):
                    continue
                item_key = f"{base_prefix}{name}"
                if (item.get("mimeType") == _FOLDER_MIME or
                        (item.get("shortcutDetails") or {}).get("targetMimeType") == _FOLDER_MIME):
                    prefixes.append(f"{item_key}/")
                else:
                    versions.append(self._to_object_version(item_key, item))
            next_token = data.get("nextPageToken")
            return VersionPage(
                prefixes=prefixes,
                versions=versions,
                next_key_marker=str(next_token) if next_token else None,
                next_version_marker=None,
            )

        versions = []
        queue: deque[tuple[str, str, str]] = deque([(root_id, base_prefix, name_prefix)])
        while queue and len(versions) < max_keys:
            cur_id, cur_base, cur_filter = queue.popleft()
            page_token: str | None = None
            while len(versions) < max_keys:
                data = await self._list_folder_page(cur_id, page_size, page_token)
                for item in data.get("files") or []:
                    if not isinstance(item, dict):
                        continue
                    name = str(item.get("name") or "")
                    if cur_filter and not name.startswith(cur_filter):
                        continue
                    item_key = f"{cur_base}{name}"
                    if item.get("mimeType") == _FOLDER_MIME:
                        if item.get("id"):
                            queue.append((str(item["id"]), f"{item_key}/", ""))
                    else:
                        versions.append(self._to_object_version(item_key, item))
                        if len(versions) >= max_keys:
                            break
                raw_next = data.get("nextPageToken")
                page_token = str(raw_next) if raw_next else None
                if not page_token:
                    break
        return VersionPage(
            prefixes=[], versions=versions, next_key_marker=None, next_version_marker=None
        )

    @staticmethod
    def _to_object_version(key: str, item: dict[str, object]) -> ObjectVersion:
        return ObjectVersion(
            key=key,
            version_id=_format_version(item),
            size=int(item.get("size") or 0),  # type: ignore[call-overload]
            last_modified=str(item.get("modifiedTime") or ""),
            etag=str(item.get("md5Checksum") or item.get("sha256Checksum") or ""),
            is_latest=True,
        )

    async def object_lock_state(self) -> dict[str, str]:
        """Report Drive's native immutability model (revisions + Trash, no S3 Object Lock)."""
        return {
            "enabled": "false",
            "default_mode": "",
            "detail": "Google Drive uses native revisions and Trash",
        }

    async def put_bytes(
        self,
        key: str,
        body: bytes,
        content_type: str = "application/octet-stream",
        *,
        if_none_match: bool = False,
        metadata: dict[str, str] | None = None,
    ) -> str:
        """Upload a bounded buffer and return its exact revision."""
        return await self._upload(key, body, len(body), content_type, if_none_match, metadata)

    async def restore_stream(self, key: str, stream: BinaryIO, size: int, sha256: str) -> str:
        """Create only a missing original. Withhold the final block until the whole digest matches."""
        if size <= 0 or not sha256:
            raise ObjectStoreError("An original needs a size and SHA-256")

        async def checked() -> AsyncIterator[bytes]:
            remaining = size
            digest = hashlib.sha256()
            while remaining:
                block = await asyncio.to_thread(stream.read, min(remaining, 1024 * 1024))
                if not block:
                    raise ObjectStoreError("The original ended early")
                digest.update(block)
                remaining -= len(block)
                if not remaining and (digest.hexdigest() != sha256 or await asyncio.to_thread(stream.read, 1)):
                    raise ObjectStoreError("Original size or SHA-256 changed during upload")
                yield block

        return await self._upload(key, checked(), size, "application/octet-stream", True, None, retain=True)

    async def _upload(
        self, key: str, body: bytes | AsyncIterator[bytes], size: int, content_type: str,
        if_none_match: bool, metadata: dict[str, str] | None, *, retain: bool = False,
    ) -> str:
        folder_path, filename = _split_key(key)
        parent_id = await self.ensure_folder(folder_path)
        existing = await self._find_child(parent_id, filename, folder_only=False)
        if existing is not None and if_none_match:
            raise ObjectStoreError(f"Google Drive object already exists at {key}")

        app_properties = {str(k): str(v) for k, v in metadata.items()} if metadata else None
        if existing is not None and existing.get("id"):
            file_id = str(existing["id"])
            init_method = "PATCH"
            init_url = self._api_url(f"/upload/drive/v3/files/{quote(file_id, safe='')}")
            file_meta: dict[str, object] = {"mimeType": content_type}
        else:
            init_method = "POST"
            init_url = self._api_url("/upload/drive/v3/files")
            file_meta = {"name": filename, "parents": [parent_id], "mimeType": content_type}
        if app_properties:
            file_meta["appProperties"] = app_properties

        init_response = await self._request(
            init_method,
            init_url,
            params={
                "uploadType": "resumable",
                **({"keepRevisionForever": "true"} if retain else {}),
                "fields": _FILE_FIELDS,
                "supportsAllDrives": "true",
            },
            headers={
                "x-upload-content-type": content_type,
                "x-upload-content-length": str(size),
            },
            json_body=file_meta,
        )
        if init_response.status_code != 200:
            raise ObjectStoreError(
                f"Google Drive resumable upload init returned HTTP {init_response.status_code}"
            )
        session_uri = init_response.headers.get("location")
        if not session_uri:
            raise ObjectStoreError("Google Drive resumable upload init missing Location header")

        upload_response = await self._request(
            "PUT",
            session_uri,
            headers={
                "content-type": content_type,
                "content-length": str(size),
            },
            content=body,
        )
        if upload_response.status_code not in {200, 201}:
            raise ObjectStoreError(
                f"Google Drive resumable upload returned HTTP {upload_response.status_code}"
            )
        try:
            uploaded = upload_response.json()
        except ValueError as exc:
            raise ObjectStoreError("Google Drive upload returned invalid JSON") from exc
        if not isinstance(uploaded, dict):
            raise ObjectStoreError("Google Drive upload returned unexpected payload")
        return _format_version(uploaded)

    async def copy_object(
        self, key: str, version: str, size: int, target: str, metadata: dict
    ) -> None:
        """Copy an exact current binary revision, and retain the verified new revision."""
        from .investigation.container_move import MoveFailed

        source = await self._placement_source(key, version, size)
        await self._copy_checked_revision(version, size, target, metadata, str(source["sha256"]))
        after = await self._placement_source(key, version, size)
        if after["sha256"] != source["sha256"]:
            raise MoveFailed("Drive source changed during placement")

    async def recovery_source(self, version: str, size: int, sha256: str) -> None:
        """Validate a saved Drive revision even when it is shared outside the mounted folder tree."""
        file_id, revision = parse_version_id(version)
        meta = await self._get_file_by_id(file_id)
        if (not revision or not meta or meta.get("trashed") or _format_version(meta) != version
                or int(str(meta.get("size") or 0)) != size or not sha256
                or meta.get("sha256Checksum") != sha256):
            raise ObjectStoreError("Drive recovery revision, size or digest changed")

    async def copy_recovery_revision(self, version: str, size: int, target: str, sha256: str) -> None:
        """Create a missing original from a pinned revision. The source is never modified."""
        await self.recovery_source(version, size, sha256)
        await self._copy_checked_revision(version, size, target, {}, sha256)
        await self.recovery_source(version, size, sha256)

    async def _copy_checked_revision(
        self, version: str, size: int, target: str, metadata: dict, sha256: str
    ) -> None:
        from .investigation.container_move import MoveFailed

        file_id, _ = parse_version_id(version)
        folder_path, target_name = _split_key(target)
        parent_id = await self.ensure_folder(folder_path)
        if await self._find_child(parent_id, target_name) is not None:
            raise MoveFailed(f"Google Drive placement destination already exists at {target}")

        copy_body: dict[str, object] = {
            "name": target_name,
            "parents": [parent_id],
        }
        if metadata:
            app_props: dict[str, str] = {}
            for raw_k, raw_v in metadata.items():
                k = str(raw_k)
                v = str(raw_v)
                if k.lower() in {"content-type", "mimetype"}:
                    copy_body["mimeType"] = v
                else:
                    clean_k = k[len("x-amz-meta-") :] if k.lower().startswith("x-amz-meta-") else k
                    app_props[clean_k] = v
            if app_props:
                copy_body["appProperties"] = app_props

        copied = await self._json(
            "POST",
            self._api_url(f"/drive/v3/files/{quote(file_id, safe='')}/copy"),
            params={"fields": _FILE_FIELDS, "supportsAllDrives": "true", "keepRevisionForever": "true"},
            json_body=copy_body,
            context="files.copy",
        )
        copied_size = int(str(copied.get("size") or 0))
        if (copied.get("sha256Checksum") != sha256 or copied.get("id") == file_id
                or copied_size != size or not copied.get("headRevisionId")):
            raise MoveFailed("Google Drive copy did not match the exact source revision and SHA-256")

    async def _placement_source(self, key: str, version: str, size: int) -> dict[str, object]:
        from .investigation.container_move import MoveFailed

        _, revision = parse_version_id(version)
        head = await self.head_optional(key)
        if (revision is None or head is None or head["version"] != version or head["size"] != size
                or not head["sha256"]):
            raise MoveFailed("Google Drive did not confirm the placement source revision, size and SHA-256")
        return head

    async def verified_placement(self, key: str, version: str, size: int, target: str) -> dict[str, object]:
        """Verify a Drive placement or retry against its retained, exact original."""
        from .investigation.container_move import MoveFailed

        source = await self._placement_source(key, version, size)
        destination = source if key == target else await self.head_optional(target)
        if (destination is None or destination["size"] != size or destination["sha256"] != source["sha256"]):
            raise MoveFailed("Google Drive placement destination did not match the source size and SHA-256")
        file_id, revision = parse_version_id(str(destination["version"]))
        if revision is None or (await self._get_revision(file_id, revision)).get("keepForever") is not True:
            raise MoveFailed("Google Drive placement destination revision was not retained")
        return destination

    async def verify_package_metadata(self, pack_path: str) -> None:
        for name in ("package.yaml", "manifest.json"):
            head = await self.head_optional(pack_path + name)
            if not head or not head["size"]:
                raise ObjectStoreError("The committed package metadata is missing from Google Drive")

    async def require_archive_source(self, key: str, version: str, size: int) -> dict:
        """Retained ZIP custody requires a pinned revision and provider digest, not Trash permission."""
        import re
        from .investigation.container_move import MoveFailed

        pin = await self.head_optional(key, version, include_provider_md5=True)
        if not pin or ":" not in version or pin["size"] != size:
            raise MoveFailed("Archive source revision or size changed")
        sha = pin.get("sha256") or ""
        md5 = pin.get("provider_md5") or ""
        if not re.fullmatch("[0-9a-f]{64}", sha) and not re.fullmatch("[0-9a-f]{32}", md5):
            raise MoveFailed("Archive has no provider checksum")
        return {"sha256": sha, "provider_md5": md5, "retain_source": True}

    async def require_move_source(self, key: str, version: str, size: int) -> str:
        """Return the verified digest of the movable revision before copying any bytes."""
        from .investigation.container_move import MoveFailed

        source = await self._placement_source(key, version, size)
        if not source["can_trash"]:
            raise MoveFailed(f"{key}: this Drive account cannot move the original to Trash. "
                             "Select the owner's copy or connect the owning account.")

        return str(source["sha256"])

    async def hide_version(self, key: str, version: str) -> dict[str, object]:
        """Move ``key`` to Trash if its current version matches ``version``."""
        from .investigation.container_move import MoveFailed

        file_id, _ = parse_version_id(version)
        current = await self.head_optional(key)
        if current and (current["version"] != version or not current["can_trash"]):
            raise MoveFailed(f"{key}: source version or Trash permission changed. Original left in place.")
        if current:
            response = await self._request(
                "PATCH", self._api_url(f"/drive/v3/files/{quote(file_id, safe='')}"),
                params={"supportsAllDrives": "true"}, json_body={"trashed": True},
            )
            if response.status_code in (403, 404):
                raise MoveFailed(f"{key}: Drive refused to trash the original. Check the owning account.")
            if response.status_code != 200:
                raise ObjectStoreError(f"Google Drive trash failed for {key} (HTTP {response.status_code})")
        original = await self._get_file_by_id(file_id)
        if not original.get("trashed") or _format_version(original) != version:
            raise MoveFailed(f"{key}: Drive did not confirm the exact original in Trash")
        return {"state": "hidden" if current else "already_hidden", "delete_marker_version": f"trash:{file_id}"}

    async def delete_key(self, key: str) -> None:
        """Move the current file at ``key`` to Google Drive Trash."""
        meta = await self._resolve_file(key)
        if meta is None or not meta.get("id"):
            return
        file_id = str(meta["id"])
        response = await self._request(
            "PATCH",
            self._api_url(f"/drive/v3/files/{quote(file_id, safe='')}"),
            params={"supportsAllDrives": "true"},
            json_body={"trashed": True},
        )
        if response.status_code not in {200, 204}:
            raise ObjectStoreError(
                f"Google Drive delete failed for {key} (HTTP {response.status_code})"
            )


class RangedGDriveFile(RangedFile):
    """Seekable synchronous read-only view of one pinned Google Drive file version."""

    def __init__(
        self,
        credentials: GDriveCredentials,
        access_token: str,
        file_id: str,
        rev_id: str | None,
        is_head: bool,
        size: int,
        client: httpx.Client,
    ) -> None:
        self._credentials = credentials
        self._token = access_token
        self._file_id = file_id
        self._rev_id = rev_id
        self._is_head = is_head
        super().__init__(size)
        self._client = client

    def _get_range(self, start: int, length: int) -> bytes:
        end = start + length - 1
        quoted_id = quote(self._file_id, safe="")
        if self._rev_id and not self._is_head:
            url = (
                f"{self._credentials.api_base}/drive/v3/files/{quoted_id}"
                f"/revisions/{quote(self._rev_id, safe='')}"
            )
            params = {"alt": "media"}
        else:
            url = f"{self._credentials.api_base}/drive/v3/files/{quoted_id}"
            params = {"alt": "media", "supportsAllDrives": "true"}
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Range": f"bytes={start}-{end}",
        }
        with self._client.stream("GET", url, params=params, headers=headers) as response:
            whole = start == 0 and length == self._size
            if response.status_code != 206 and not (whole and response.status_code == 200):
                raise ObjectStoreError("Google Drive did not honor the exact byte range")
            output = bytearray()
            for chunk in response.iter_bytes(chunk_size=min(1024 * 1024, length + 1)):
                if len(output) + len(chunk) > length:
                    raise ObjectStoreError("Google Drive returned more bytes than requested")
                output.extend(chunk)
            if len(output) != length:
                raise ObjectStoreError("Google Drive returned fewer bytes than requested")
            return bytes(output)


def open_gdrive_pinned_file(
    credentials: GDriveCredentials,
    version: str,
    expected_size: int,
    client: httpx.Client,
) -> RangedGDriveFile:
    """Verify a pinned Drive version synchronously and return a seekable RangedGDriveFile."""
    token_resp = client.post(
        credentials.token_url,
        data={
            "grant_type": "refresh_token",
            "client_id": credentials.client_id,
            "client_secret": credentials.client_secret,
            "refresh_token": credentials.refresh_token,
        },
    )
    if token_resp.status_code != 200:
        raise ObjectStoreError(f"Google Drive OAuth refresh returned HTTP {token_resp.status_code}")
    access_token = str((token_resp.json() or {}).get("access_token") or "").strip()
    if not access_token:
        raise ObjectStoreError("Google Drive OAuth refresh missing access_token")

    file_id, rev_id = parse_version_id(version)
    headers = {"Authorization": f"Bearer {access_token}"}
    meta_resp = client.get(
        f"{credentials.api_base}/drive/v3/files/{quote(file_id, safe='')}",
        params={"fields": "id,size,headRevisionId,trashed", "supportsAllDrives": "true"},
        headers=headers,
    )
    if meta_resp.status_code == 404:
        raise FileNotFoundError(version)
    if meta_resp.status_code != 200:
        raise ObjectStoreError(f"Google Drive metadata check returned HTTP {meta_resp.status_code}")
    meta = meta_resp.json()
    if meta.get("trashed"):
        raise FileNotFoundError(version)

    head_rev = str(meta.get("headRevisionId") or "").strip()
    is_head = (rev_id is None) or (rev_id == head_rev)
    if is_head:
        actual_size = int(meta.get("size") or 0)
    else:
        rev_resp = client.get(
            f"{credentials.api_base}/drive/v3/files/{quote(file_id, safe='')}"
            f"/revisions/{quote(rev_id, safe='')}",
            params={"fields": "id,size"},
            headers=headers,
        )
        if rev_resp.status_code == 404:
            raise FileNotFoundError(version)
        if rev_resp.status_code != 200:
            raise ObjectStoreError(f"Google Drive revision check returned HTTP {rev_resp.status_code}")
        rev_meta = rev_resp.json()
        actual_size = int(rev_meta.get("size") or meta.get("size") or 0)

    if actual_size != expected_size:
        raise ValueError("Google Drive returned a different file version or size")

    return RangedGDriveFile(credentials, access_token, file_id, rev_id, rev_id is None, expected_size, client)
