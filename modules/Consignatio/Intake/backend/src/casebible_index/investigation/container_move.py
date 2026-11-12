"""Move a marked Container Studio bundle into its Case Vault home with versioned proof.

Byline: Claude Code · Opus 5.5 · 2026-11-12 (B2 prefix consignatio/ -> archive/).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote
from xml.etree import ElementTree

from ..object_store import ObjectStore, ObjectStoreError, canonical_query

BUCKET = "salem-data"
SOURCE_PREFIX = "archive/vault/v1/"
# Recorded refs keep their old consignatio/ key and version id (a server-side move gives the archive/ copy a new version id), so readers accept both prefixes; new writes use archive/ only.
LEGACY_SOURCE_PREFIX = "consignatio/vault/v1/"
HOME_PREFIX = "vault/propria-containers/"


def json_bytes(value: dict) -> bytes:
    """Encode an immutable receipt or manifest deterministically."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def receipt_key(home: str) -> str:
    """Return the canonical transfer receipt location inside one container."""
    return home + ".propria/transfer-receipt.json"


def validate_plan(home: str, members: list[dict]) -> None:
    """Check scope and exact pins before any copy, journal mark or source removal."""
    if not home.startswith(HOME_PREFIX) or not members:
        raise ValueError("Move requires a classified Case Vault home and every container member")
    for field in ("key", "path", "destination"):
        values = [m[field] for m in members]
        if len(set(values)) != len(values) or any(
            not value or "\\" in value or any(part in {"", ".", ".."} for part in value.split("/"))
            for value in values
        ):
            raise ValueError(f"Container has an unsafe or repeated member {field}")
    for member in members:
        key = member["key"]
        target = member["destination"]
        if (
            member["bucket"] != BUCKET
            or not member["b2_version"]
            or type(member["size"]) is not int
            or member["size"] < 0
            or not target.startswith((home + "compressed/", home + "uncompressed/"))
            or not (key.startswith((SOURCE_PREFIX, LEGACY_SOURCE_PREFIX)) or key == target)
        ):
            raise ValueError(
                "Move requires pinned B2 members from the vault or their exact canonical home"
            )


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

    async def remove_moved_version(self, member: dict) -> None:
        """Remove only the exact source version after the full container receipt exists."""
        source = member["key"]
        version = member["b2_version"]
        if source == member["destination"] or not await self.head_optional(source, version):
            return
        response = await self.request("DELETE", source, params={"versionId": version})
        if response.status_code not in (200, 204) or await self.head_optional(source, version):
            raise ObjectStoreError(
                f"B2 did not confirm removal of the copied version (HTTP {response.status_code})"
            )


def receipt_members(receipt: dict, identity: dict, members: list[dict]) -> list[dict]:
    """Validate receipt identity, complete source membership and all canonical version pins."""
    if any(receipt.get(field) != value for field, value in identity.items()):
        raise ValueError("Case Vault receipt belongs to a different bundle")
    rows = receipt.get("members", [])
    sources = ("path", "key", "b2_version", "size", "destination")
    if len(rows) != len(members) or any(
        any(row.get(field) != member[field] for field in sources)
        or not row.get("destination_version")
        or len(row.get("sha256", "")) != 64
        for row, member in zip(rows, members, strict=True)
    ):
        raise ValueError("Case Vault receipt does not cover the exact marked container")
    return rows


def archive_protected(meta: dict) -> bool:
    """Require a legal hold or unexpired retention on a canonical archive."""
    if meta.get("hold") == "ON":
        return True
    date = meta.get("retain_until")
    if not date:
        return False
    try:
        expiry = datetime.fromisoformat(date.replace("Z", "+00:00"))
    except ValueError:
        expiry = parsedate_to_datetime(date)
    return expiry.tzinfo is not None and expiry > datetime.now(UTC)


async def move(
    store: CaseVaultStore, identity: dict, members: list[dict], bundle: dict, heartbeat: Callable
) -> str:
    """Copy and verify the whole container, persist proof, then remove exact old versions."""
    home = identity["home"]
    operation = identity["outbox_id"]
    validate_plan(home, members)
    key = receipt_key(home)
    existing = await store.head_optional(key)
    if existing:
        version = existing["version"]
        if existing["operation"] != operation:
            raise ValueError("Case Vault transfer receipt belongs to a different operation")
        rows = receipt_members(await store.read_document(key, version), identity, members)
    else:
        # Read all exact source versions before the first copy. This also fails early on stale pins.
        hashes = []
        for member in members:
            latest = await store.head_optional(member["key"])
            if not latest or latest["version"] != member["b2_version"]:
                raise ValueError("Refresh the Studio inventory: the current source version changed")
            sha256, sha1 = await store.digest(
                member["key"], member["b2_version"], member["size"], heartbeat
            )
            if member["sha1"] and sha1 != member["sha1"].lower():
                raise ValueError("Source bytes no longer match the Superindex checksum")
            hashes.append(sha256)
        rows = []
        for member, sha256 in zip(members, hashes, strict=True):
            dest_version = await store.copy_version(member, operation)
            rows.append({**member, "sha256": sha256, "destination_version": dest_version})
        version = ""
    for row in rows:
        current = await store.head_optional(row["destination"])
        if not current or current["version"] != row["destination_version"]:
            raise ObjectStoreError(
                "Canonical key no longer resolves to its verified destination version"
            )
        if row["destination"].startswith(home + "compressed/") and not archive_protected(current):
            raise ValueError(
                "Canonical archive must have B2 retention or a legal hold before removal"
            )
        sha256, _ = await store.digest(
            row["destination"], row["destination_version"], row["size"], heartbeat
        )
        if sha256 != row["sha256"]:
            raise ObjectStoreError("Case Vault copy failed independent SHA-256 verification")
    if not version:
        manifest = await store.put_document(
            home + ".propria/manifest.json",
            {**identity, "bundle": bundle, "members": rows},
            operation,
        )
        version = await store.put_document(
            key, {**identity, "members": rows, "manifest_version": manifest}, operation
        )
    for row in rows:
        await store.remove_moved_version(row)
        heartbeat()
    return version
