"""The Case Vault B2 store: exact-version head, copy, digest and sidecar reads and writes.

``CaseVaultStore``, ``BUCKET``, ``HOME_PREFIX`` and ``json_bytes`` are what the placement
transfer (``container_placement_transfer``) and the Probata Studio home and placement code use.
The legacy Container Studio Accept move that lived here (``move``, ``validate_plan``,
``receipt_key``, ``receipt_members``, ``archive_protected`` and
``CaseVaultStore.remove_moved_version``) deleted the source versions after copying them; it is
removed with the Accept workflow (Claude Code · Fable 5.2 · 2026-11-19). Nothing here deletes a
source version. ``CaseVaultStore.hide_version`` hides the current version of one exact key with a
keyed DELETE (no ``versionId``), which B2 keeps as a hidden version; the placement workflow's
delete-source step calls it after verify, publish and relocate (Matt 2026-11-23: "ITS A MOVE";
Claude Code · Opus 5.5 · 2026-11-23).

Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from urllib.parse import quote
from xml.etree import ElementTree

from ..object_store import ObjectStore, ObjectStoreError, canonical_query

BUCKET = "salem-data"
HOME_PREFIX = "vault/propria-containers/"


def json_bytes(value: dict) -> bytes:
    """Encode an immutable receipt or manifest deterministically."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


class CaseVaultStore(ObjectStore):
    """Use the existing B2 signer for scoped, exact-version copy and readback."""

    async def request(self, method: str, key: str, *, params=None, headers=None, body=b""):
        """Send one signed request. Provider errors expose only operation and status."""
        response = await self.client.request(
            method,
            self._url(key, params),
            headers=self._headers(
                method,
                key,
                headers,
                query=canonical_query(params),
                payload_sha256=hashlib.sha256(body).hexdigest(),
            ),
            content=body,
        )
        return response

    async def head_optional(self, key: str, version: str = "") -> dict | None:
        """Read the current or exact version, distinguishing absence from a provider error."""
        response = await self.request(
            "HEAD", key, params={"versionId": version} if version else None
        )
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ObjectStoreError(f"B2 HEAD returned HTTP {response.status_code}")
        pin = response.headers.get("x-amz-version-id")
        if not pin or (version and pin != version):
            raise ObjectStoreError("B2 did not confirm the requested version")
        return {
            "version": pin,
            "size": int(response.headers["content-length"]),
            "operation": response.headers.get("x-amz-meta-propria-transfer"),
            "hold": response.headers.get("x-amz-object-lock-legal-hold"),
            "retain_until": response.headers.get("x-amz-object-lock-retain-until-date"),
            "copy_metadata": {
                key: value
                for key, value in response.headers.items()
                if key.startswith("x-amz-meta-")
                or key
                in {
                    "cache-control",
                    "content-disposition",
                    "content-encoding",
                    "content-language",
                    "content-type",
                    "expires",
                }
            },
        }

    async def copy_version(self, member: dict, operation: str) -> str:
        """Copy a pinned source server-side into its reserved Case Vault key."""
        if member["key"] == member["destination"]:
            return member["b2_version"]
        target = member["destination"]
        existing = await self.head_optional(target)
        if existing:
            if existing["operation"] != operation:
                raise ValueError("Case Vault destination is occupied by another operation")
            return existing["version"]
        # Never treat a hidden older version as an unused destination.
        if await self.has_retained_version(target):
            raise ValueError("Case Vault destination already has a retained version")
        source_meta = await self.head_optional(member["key"], member["b2_version"])
        if not source_meta:
            raise ObjectStoreError("Marked source version disappeared before copy")
        source = quote(f"/{BUCKET}/{member['key']}", safe="/")
        source += "?" + canonical_query({"versionId": member["b2_version"]})
        response = await self.request(
            "PUT",
            target,
            headers={
                **source_meta["copy_metadata"],
                "x-amz-copy-source": source,
                "x-amz-metadata-directive": "REPLACE",
                "x-amz-meta-propria-transfer": operation,
            },
        )
        if response.status_code != 200:
            raise ObjectStoreError(f"B2 CopyObject returned HTTP {response.status_code}")
        result = ElementTree.fromstring(response.content)
        version = response.headers.get("x-amz-version-id")
        if result.tag.rsplit("}", 1)[-1] != "CopyObjectResult" or not version:
            raise ObjectStoreError("B2 did not return a completed copy and a destination version")
        return version

    async def digest(
        self, key: str, version: str, size: int, heartbeat: Callable
    ) -> tuple[str, str]:
        """Read back the exact object bytes and hash them with bounded memory."""
        meta = await self.head_optional(key, version)
        if not meta or meta["size"] != size:
            raise ObjectStoreError("B2 version is missing or has a different length")
        query = {"versionId": version}
        sha256 = hashlib.sha256()
        sha1 = hashlib.sha1(usedforsecurity=False)
        length = 0
        async with self.client.stream(
            "GET",
            self._url(key, query),
            headers=self._headers("GET", key, query=canonical_query(query)),
        ) as response:
            if response.status_code != 200 or response.headers.get("x-amz-version-id") != version:
                raise ObjectStoreError("B2 did not return the exact version for verification")
            async for chunk in response.aiter_raw(1024 * 1024):
                length += len(chunk)
                sha256.update(chunk)
                sha1.update(chunk)
                heartbeat()
        if length != size:
            raise ObjectStoreError("B2 returned a different number of bytes than the pinned length")
        return sha256.hexdigest(), sha1.hexdigest()

    async def read_document(self, key: str, version: str) -> dict:
        """Read a version-pinned JSON sidecar."""
        response = await self.request("GET", key, params={"versionId": version})
        if response.status_code != 200 or response.headers.get("x-amz-version-id") != version:
            raise ObjectStoreError("B2 did not return the exact Case Vault receipt version")
        return response.json()

    async def put_document(self, key: str, value: dict, operation: str) -> str:
        """Publish a sidecar or reuse the identical version from a retry."""
        existing = await self.head_optional(key)
        if existing:
            version = existing["version"]
            if (
                existing["operation"] != operation
                or await self.read_document(key, version) != value
            ):
                raise ValueError("A different Case Vault sidecar already occupies this key")
            return version
        if await self.has_retained_version(key):
            raise ValueError("A retained sidecar already occupies this Case Vault key")
        response = await self.request(
            "PUT",
            key,
            headers={
                "content-type": "application/json",
                "x-amz-meta-propria-transfer": operation,
            },
            body=json_bytes(value),
        )
        version = response.headers.get("x-amz-version-id")
        if response.status_code != 200 or not version:
            raise ObjectStoreError(
                f"B2 did not confirm the sidecar version (HTTP {response.status_code})"
            )
        if await self.read_document(key, version) != value:
            raise ObjectStoreError("Case Vault sidecar readback differed")
        return version

    async def hide_version(self, key: str, version: str) -> dict:
        """Hide one exact key's current version, which must be ``version``; B2 keeps it as a hidden version.

        Inputs: the exact key and the version that must be current. Output: ``{"state": "hidden" |
        "already_hidden", "delete_marker_version": str | None}``. Effects: one keyed DELETE without
        ``versionId`` (a hide marker; the version itself is never removed), then HEADs confirming the key
        has no current version and ``version`` is still retained. A newer current version is refused
        (ValueError) and nothing is sent; an already hidden key with ``version`` retained is a no-op.
        Never deletes by prefix. Use only after the copy is verified at its destination.
        """
        if not key or key.endswith("/") or not version:
            raise ValueError("Hiding a source needs one exact object key and its version")
        current = await self.head_optional(key)
        if current is None:
            if not await self.head_optional(key, version):
                raise ObjectStoreError("The pinned source version is no longer retained")
            return {"state": "already_hidden", "delete_marker_version": None}
        if current["version"] != version:
            raise ValueError("The source key has a newer current version; nothing was hidden")
        response = await self.request("DELETE", key)
        if response.status_code not in (200, 204):
            raise ObjectStoreError(f"B2 DeleteObject returned HTTP {response.status_code}")
        if await self.head_optional(key) is not None or not await self.head_optional(key, version):
            raise ObjectStoreError("B2 did not confirm the source is hidden with its version retained")
        return {"state": "hidden", "delete_marker_version": response.headers.get("x-amz-version-id")}

    async def has_retained_version(self, key: str) -> bool:
        """Check a destination's exact key, including versions behind a delete marker."""
        key_marker = version_marker = None
        while True:
            page = await self.list_versions(
                key, delimiter=None, key_marker=key_marker, version_id_marker=version_marker
            )
            if any(item.key == key for item in page.versions):
                return True
            if page.next_key_marker != key:
                return False
            next_marker = (page.next_key_marker, page.next_version_marker)
            if next_marker == (key_marker, version_marker):
                raise ObjectStoreError("B2 returned an unchanged version listing cursor")
            key_marker, version_marker = next_marker
