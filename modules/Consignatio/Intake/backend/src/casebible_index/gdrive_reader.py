"""Shared synchronous, read-only Drive adapter for artifact and browser callers."""
from __future__ import annotations

import asyncio
import threading

import httpx

from .gdrive_store import GDriveCredentials, GoogleDriveStore, RangedGDriveFile, open_gdrive_pinned_file, parse_version_id

READ_BYTES = 1024 * 1024


class _GDriveObjectBody(RangedGDriveFile):
    """Seekable pinned Drive body that closes its dedicated sync httpx.Client on close()."""

    @classmethod
    def from_pinned(cls, pinned: RangedGDriveFile) -> _GDriveObjectBody:
        return cls(
            pinned._credentials,
            pinned._token,
            pinned._file_id,
            pinned._rev_id,
            pinned._is_head,
            pinned._size,
            pinned._client,
        )

    def read(self, size: int = -1) -> bytes:
        if hasattr(self, "_end"):
            remaining = max(0, self._end - self.tell())
            size = remaining if size < 0 else min(size, remaining)
        return super().read(size)

    def iter_chunks(self, chunk_size: int = READ_BYTES):
        while chunk := self.read(chunk_size):
            yield chunk

    def close(self) -> None:
        try:
            super().close()
        finally:
            self._client.close()


class DriveReader:
    """Read through Intake using the existing object-client interface."""

    def __init__(
        self,
        credentials: GDriveCredentials,
        *,
        transport: httpx.BaseTransport | httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._credentials = credentials
        self._transport = transport
        self._state_lock = threading.Lock()
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0
        self._folder_cache: dict[str, str] = {}

    def _run(self, bucket: str, coro_factory):
        async def _execute():
            kwargs: dict = {"timeout": httpx.Timeout(120, connect=20), "follow_redirects": False}
            if self._transport is not None:
                kwargs["transport"] = self._transport
            async with httpx.AsyncClient(**kwargs) as http:
                store = GoogleDriveStore(self._credentials, bucket, http)
                with self._state_lock:
                    store._access_token = self._access_token
                    store._token_expires_at = self._token_expires_at
                    store._folder_cache = dict(self._folder_cache)
                try:
                    return await coro_factory(store)
                finally:
                    with self._state_lock:
                        if store._access_token is not None:
                            self._access_token = store._access_token
                            self._token_expires_at = store._token_expires_at
                        self._folder_cache = dict(store._folder_cache)

        return asyncio.run(_execute())

    def list_objects_v2(self, *, Bucket, Prefix, MaxKeys, Delimiter=None, ContinuationToken=None, StartAfter=None):
        if Delimiter != "/" or StartAfter:
            raise RuntimeError("Drive uses folder pages and provider cursors, not recursive S3 key markers")
        page = self._run(Bucket, lambda store: store.list_versions(
            Prefix, delimiter=Delimiter, max_keys=MaxKeys, key_marker=ContinuationToken,
        ))
        return {
            "CommonPrefixes": [{"Prefix": prefix} for prefix in page.prefixes],
            "Contents": [{"Key": item.key, "Size": item.size, "ETag": item.etag,
                          "LastModified": item.last_modified or None} for item in page.versions],
            "IsTruncated": bool(page.next_key_marker),
            "NextContinuationToken": page.next_key_marker,
        }

    def _metadata(self, Bucket, Key, VersionId):
        """Browser pins must belong to the authorized path, even for older revisions."""
        info = self._run(Bucket, lambda store: store.head_object(Key))
        if VersionId and info["version_id"] != VersionId:
            if parse_version_id(info["version_id"])[0] != parse_version_id(VersionId)[0]:
                raise RuntimeError("Drive path does not match the selected file")
            return self._run(Bucket, lambda store: store.head_object(Key, version_id=VersionId))
        return info

    def head_object(self, *, Bucket, Key, VersionId=None):
        info = self._metadata(Bucket, Key, VersionId)
        return {"VersionId": info["version_id"], "ContentLength": info["size"],
                "ETag": info["etag"], "LastModified": info["last_modified"] or None,
                "ChecksumSHA256": info["sha256"] or None}

    def get_object(self, *, Bucket, Key, VersionId=None, IfMatch=None, Range=None):
        head = self.head_object(Bucket=Bucket, Key=Key, VersionId=VersionId)
        if IfMatch and head["ETag"] != IfMatch:
            raise RuntimeError("Drive source changed after inspection")
        size = head["ContentLength"]
        if Range:
            # Source inspection has already resolved suffix and open-ended ranges.
            start, end = map(int, Range.removeprefix("bytes=").split("-"))
            if not 0 <= start <= end < size:
                raise ValueError("Invalid Drive byte range")
            head.update(ContentLength=end - start + 1, ContentRange=f"bytes {start}-{end}/{size}")
        sync_client = httpx.Client(timeout=httpx.Timeout(120, connect=20), follow_redirects=False,
                                   transport=self._transport)
        try:
            pinned = open_gdrive_pinned_file(self._credentials, head["VersionId"], size, sync_client)
            body = _GDriveObjectBody.from_pinned(pinned)
            if Range:
                body.seek(start)
                body._end = end + 1
            return {**head, "Body": body}
        except Exception:
            sync_client.close()
            raise
