"""The Platform API's B2 writer for Container Studio's ``.propria/`` home metadata.

> _Byline: Claude Code · Opus 5.5 · 2026-11-09_

The kit (``propria_containerkit.home``) builds the documents; this module only puts and deletes them, through
the existing B2 signer and credentials the placement and move code already use (``casebible_index``
``CaseVaultStore`` and ``configured_credentials("b2")``, from OBJECT_STORES_JSON or
INTAKE_OBJECT_STORE_CREDENTIALS). No second B2 client or credential scheme. Writes are scoped to the
containers home prefix; anything else is refused before a request is sent.
"""

from __future__ import annotations

import asyncio

import httpx

HOME_PREFIX = "consignatio/casevault/containers/"


class B2HomeWriter:
    """Put/delete objects under ``consignatio/casevault/containers/`` in ``salem-data`` and confirm each put."""

    def __init__(self) -> None:
        from casebible_index.investigation.container_move import BUCKET
        from casebible_index.object_store import configured_credentials

        self.bucket = BUCKET
        # Resolved now so a missing credential shows at startup as "not configured", not mid-write.
        self.credentials = configured_credentials("b2")

    def _check(self, bucket: str, key: str) -> None:
        """Refuse any write outside the home bucket and prefix, or with an unsafe path."""
        if bucket != self.bucket or not key.startswith(HOME_PREFIX) or any(
            part in ("", ".", "..") for part in key[len(HOME_PREFIX):].split("/")
        ):
            raise ValueError(f"Home writes are limited to {self.bucket}/{HOME_PREFIX}: {bucket}/{key}")

    async def _put(self, key: str, body: bytes, content_type: str) -> str:
        from casebible_index.investigation.container_move import CaseVaultStore
        from casebible_index.object_store import ObjectStoreError

        async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=20)) as client:
            store = CaseVaultStore(self.credentials, self.bucket, client)
            response = await store.request("PUT", key, headers={"content-type": content_type}, body=body)
            version = response.headers.get("x-amz-version-id")
            if response.status_code != 200 or not version:
                raise ObjectStoreError(f"B2 PUT {key} returned HTTP {response.status_code}")
            stored = await store.head_optional(key, version)
            if not stored or stored["size"] != len(body):
                raise ObjectStoreError(f"B2 readback of {key} did not match the written length")
            return version

    async def _delete(self, key: str) -> None:
        from casebible_index.investigation.container_move import CaseVaultStore
        from casebible_index.object_store import ObjectStoreError

        async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=20)) as client:
            store = CaseVaultStore(self.credentials, self.bucket, client)
            # No versionId: B2 adds a delete marker and keeps the earlier versions.
            response = await store.request("DELETE", key)
            if response.status_code not in (200, 204):
                raise ObjectStoreError(f"B2 DELETE {key} returned HTTP {response.status_code}")

    async def _list(self, prefix: str) -> list[dict]:
        from casebible_index.investigation.container_move import CaseVaultStore

        async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=20)) as client:
            store = CaseVaultStore(self.credentials, self.bucket, client)
            found: list[dict] = []
            key_marker = version_marker = None
            while True:
                page = await store.list_versions(prefix, delimiter=None, key_marker=key_marker,
                                                 version_id_marker=version_marker, max_keys=1000)
                found += [{"key": v.key, "size": v.size, "version_id": v.version_id,
                           "last_modified": v.last_modified} for v in page.versions]
                if not page.next_key_marker:
                    return found
                key_marker, version_marker = page.next_key_marker, page.next_version_marker

    def list(self, bucket: str, prefix: str) -> list[dict]:
        """List the current objects under a prefix inside the home prefix (key, size, version); read-only."""
        self._check(bucket, prefix.rstrip("/") + "/x")
        return asyncio.run(self._list(prefix))

    def put(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        """Write one object and confirm its version and length. Called from the kit's sync routes (a worker thread)."""
        self._check(bucket, key)
        return asyncio.run(self._put(key, body, content_type))

    def delete(self, bucket: str, key: str) -> None:
        """Hide one object behind a delete marker (its versions stay in B2)."""
        self._check(bucket, key)
        asyncio.run(self._delete(key))


class UnavailableWriter:
    """Stands in when B2 is not configured: every write fails with the reason, so results say write_failed."""

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def put(self, bucket: str, key: str, body: bytes, content_type: str) -> str:
        raise RuntimeError("B2 home writer is unavailable in the Platform API: " + self.reason)

    def delete(self, bucket: str, key: str) -> None:
        raise RuntimeError("B2 home writer is unavailable in the Platform API: " + self.reason)


def home_writer() -> B2HomeWriter | UnavailableWriter:
    """Build the B2 writer, or one that reports why it cannot write (missing package or credentials)."""
    try:
        return B2HomeWriter()
    except Exception as exc:  # surfaced on every write as write_failed with this reason
        return UnavailableWriter(f"{type(exc).__name__}: {exc}")
