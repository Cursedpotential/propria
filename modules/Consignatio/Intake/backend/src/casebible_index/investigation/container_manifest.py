"""Build and write the mechanical manifests that sit next to a marked container (ADR-0101 section
4).

Inputs: container and package rows from the catalog and a B2 write capability. Outputs: manifest
files ``<name>.propria.json`` and ``<name>.packages/<pkg>.propria.json`` as new B2 versions.
Effects: B2 PUT of manifest names only. The writer refuses any other key, refuses to replace an
object that is not a Propria manifest, and needs a separately configured credential: the read
credential that Intake already mounts is never used to write.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx

from ..object_store import ObjectStore, ObjectStoreError, StoreCredentials
from .container_models import ContainerRoot, is_manifest_key

WRITE_CREDENTIALS_ENV = "INTAKE_MANIFEST_WRITE_CREDENTIALS"
MANIFEST_MARKER = "propria-manifest"
CREDENTIAL_MISSING = "manifest write credential not configured"
NEEDED_CREDENTIAL = (
    "a B2 application key document (access_key_id, secret_access_key, endpoint_url, region) "
    "restricted to the Casevault bucket with namePrefix covering the selected root, with "
    "capabilities listFiles, readFiles and writeFiles only (no deleteFiles, no bypassGovernance, "
    "no writeBucketSettings); B2 cannot scope a key to a file suffix, so the *.propria.json rule "
    "is enforced by this writer"
)
SCHEMA_CONTAINER = "propria.container-manifest/1"
SCHEMA_PACKAGE = "propria.package-manifest/1"


class ManifestWriteError(RuntimeError):
    """A manifest could not be written (possibly transient); the message carries no credential."""


class ManifestRefused(ManifestWriteError):
    """The writer deliberately refused: wrong name, foreign object at the key, or no version ID."""


def write_capability() -> dict[str, str]:
    """Report whether Intake can write manifests, without writing anything.

    Output: {"status": "ready"|"credential_missing", "detail", "needed"}. Effects: environment and
    file-existence reads only. It is ``ready`` only when INTAKE_MANIFEST_WRITE_CREDENTIALS names a
    readable credential document; the already-mounted read credential does not count.
    """
    path = os.environ.get(WRITE_CREDENTIALS_ENV, "").strip()
    if not path:
        return {
            "status": "credential_missing",
            "detail": CREDENTIAL_MISSING,
            "needed": NEEDED_CREDENTIAL,
        }
    if not Path(path).is_file():
        return {
            "status": "credential_missing",
            "detail": f"{CREDENTIAL_MISSING}: {WRITE_CREDENTIALS_ENV} points at a missing file",
            "needed": NEEDED_CREDENTIAL,
        }
    return {"status": "ready", "detail": "manifest write credential configured", "needed": ""}


def write_credentials() -> StoreCredentials:
    """Load the manifest write credential or raise ManifestWriteError saying it is not
    configured."""
    capability = write_capability()
    if capability["status"] != "ready":
        raise ManifestWriteError(capability["detail"])
    try:
        return StoreCredentials.from_path(os.environ[WRITE_CREDENTIALS_ENV].strip())
    except ObjectStoreError as exc:
        raise ManifestWriteError(f"{CREDENTIAL_MISSING}: {exc}") from None


class ManifestObjectStore(ObjectStore):
    """The one place Propria writes to a bucket: manifest objects, as new versions."""

    async def head_optional(self, key: str) -> dict[str, Any] | None:
        """HEAD a key and return its metadata, or None when it does not exist (404)."""
        try:
            response = await self.client.request(
                "HEAD", self._url(key), headers=self._headers("HEAD", key)
            )
        except httpx.HTTPError as exc:
            raise ManifestWriteError(f"Manifest target check failed for {key}") from exc
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ManifestWriteError(
                f"Manifest target check for {key} answered HTTP {response.status_code}"
            )
        return {
            name[len("x-amz-meta-") :]: value
            for name, value in response.headers.items()
            if name.lower().startswith("x-amz-meta-")
        }

    async def put_manifest(
        self, root: ContainerRoot, relative: str, source: Path, sha256: str, size: int
    ) -> str:
        """Write one manifest file as a new object version and return its B2 version ID.

        Inputs: root, root-relative manifest key, spooled file with its SHA-256 and size. Output:
        the provider's version ID. Effects: one HEAD and one signed PUT. Refuses a key that is not
        ``*.propria.json``, refuses to replace an object that is not a Propria manifest, and fails
        if the provider returns no version ID (the revision would not be retained).
        """
        if not is_manifest_key(relative):
            raise ManifestRefused("Only *.propria.json manifest names may be written")
        key = root.key(relative)
        existing = await self.head_optional(key)
        if existing is not None and existing.get(MANIFEST_MARKER) != "1":
            raise ManifestRefused(
                f"{relative} exists and is not a Propria manifest; it was not overwritten"
            )
        extra = {
            "content-type": "application/json",
            f"x-amz-meta-{MANIFEST_MARKER}": "1",
        }

        async def body() -> AsyncIterator[bytes]:
            with source.open("rb") as handle:
                while chunk := handle.read(1024 * 1024):
                    yield chunk

        headers = self._headers("PUT", key, extra, query="", payload_sha256=sha256)
        headers["content-length"] = str(size)
        try:
            response = await self.client.put(self._url(key), headers=headers, content=body())
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ManifestWriteError(f"Manifest write failed for {relative}") from exc
        version = response.headers.get("x-amz-version-id", "")
        if not version:
            raise ManifestRefused(
                f"Provider returned no version ID for {relative}; "
                "the revision would not be retained"
            )
        return version


async def spool_manifest(
    destination: Path,
    header: dict[str, Any],
    sections: list[tuple[str, AsyncIterator[list[dict]]]],
    footer: dict[str, Any],
) -> tuple[str, int]:
    """Stream a manifest to a local spool file one page at a time and return (sha256, size).

    Inputs: target path, header fields, named sections each fed by an async iterator of row pages,
    and footer fields. Output: SHA-256 and byte size of the file. Effects: writes the spool file
    only. Memory is one page, so a container with any number of members or entries produces one
    manifest; the sections are what pages the members into it.
    """
    digest = hashlib.sha256()
    size = 0

    def emit(handle, text: str) -> None:
        nonlocal size
        data = text.encode()
        handle.write(data)
        digest.update(data)
        size += len(data)

    def fields(values: dict[str, Any]) -> str:
        return ",".join(
            f"{json.dumps(k)}:{json.dumps(v, sort_keys=True)}" for k, v in sorted(values.items())
        )

    with destination.open("wb") as handle:
        emit(handle, "{" + fields(header))
        for name, pages in sections:
            emit(handle, f",{json.dumps(name)}:[")
            first = True
            async for page in pages:
                for row in page:
                    emit(handle, ("" if first else ",") + json.dumps(row, sort_keys=True))
                    first = False
            emit(handle, "]")
        emit(handle, "," + fields(footer) + "}\n")
    return digest.hexdigest(), size


def member_view(row: dict) -> dict:
    """Project a member row to what a manifest records: path, size, B2 version, mapping, status."""
    keys = ("path", "role", "size", "b2_version", "etag", "archive_entry", "status")
    view = {k: row.get(k) for k in keys}
    if row.get("status") == "changed" or row.get("status") == "missing":
        view["current_size"] = row.get("current_size")
        view["current_version"] = row.get("current_version")
    if row.get("mismatch"):
        view["mismatch"] = row["mismatch"]
    return view


def entry_view(row: dict) -> dict:
    """Project an archive entry row to path, size, CRC32 and where it maps.

    A repeated name carries ``occurrence`` (1 for the second entry at that path, and so on).
    """
    view = {
        "path": row["path"],
        "size": row["size"],
        "crc32": row["crc32"],
        "extracted_as": row.get("extracted_as"),
        "mismatch": row.get("mismatch"),
    }
    if row.get("occurrence"):
        view["occurrence"] = row["occurrence"]
    return view


async def lock_state(store: ObjectStore, key: str, version_id: str | None) -> dict[str, Any]:
    """Record what Object Lock protects the archive, changing nothing.

    Inputs: store, archive key and pinned version. Output: bucket-level state, the object's own
    mode/retain-until/legal-hold if the provider returned them, and an explicit statement that
    Propria applied nothing. Effects: one HEAD and one GET ?object-lock. An unreadable answer is
    ``unknown``, never ``false``.
    """
    bucket = await store.object_lock_state()
    try:
        head = await store.head_object(key, version_id=version_id)
    except ObjectStoreError:
        head = {}
    return {
        "bucket": bucket,
        "object": {
            "mode": head.get("lock_mode") or None,
            "retain_until": head.get("lock_retain_until") or None,
            "legal_hold": head.get("lock_legal_hold") or None,
        },
        "applied_by_propria": "none",
        "locked_copy": "not made (placement is a later container-level step)",
        "protection": "Propria refuses to delete, move or overwrite the archive; "
        "immutability at the provider is only what the bucket and object fields above show",
    }
