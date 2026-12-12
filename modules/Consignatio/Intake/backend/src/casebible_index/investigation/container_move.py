"""Move one file inside the Case Vault bucket: server-side copy, confirm the size, hide the old name.

Matt 2026-11-24 16:13-16:14: "Just move the file." B2 has its own safeguards: every prior version is kept
and there is no lifecycle rule, so nothing goes away and he can recall it. A move is exactly:

1. a server-side copy inside B2 (CopyObject, or UploadPartCopy above 5 GB); no byte passes through here;
2. a HEAD confirming the destination exists with the same size;
3. a keyed DELETE of the old name (a hide marker; the version itself is never deleted);
4. the caller records the new location (``server.studio.placement``).

Running it again after an interruption finishes it: a destination already at the same size is not copied
again, an unfinished multipart copy is resumed from the parts B2 already holds, and an already hidden name
is left as it is. Memory stays flat whatever the file size: only headers and part lists are held.

Byline: Claude Code · Opus 5.5 · 2026-11-24 (replaces the staged copy/verify/receipt transfer).
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote
from xml.etree import ElementTree

from ..object_store import ObjectStore, ObjectStoreError, canonical_query

from propria_containerkit.locations import (
    DEFAULT_BUCKET as BUCKET,  # the one bucket declaration (TASK-263)
    primary_storage_home_prefix,
)

if TYPE_CHECKING:
    from ..gdrive_store import GoogleDriveStore

HOME_PREFIX = primary_storage_home_prefix()
SINGLE_COPY_LIMIT = 5_000_000_000  # B2's largest CopyObject
PART = 128 * 1024 * 1024
MAX_PARTS = 10_000


class MoveFailed(ValueError):
    """A real failure of one move (source missing, size differs, a newer source version), in plain words."""


def _xml(response, expected: str) -> ElementTree.Element:
    """Parse one S3 XML answer; a non-200 or a different answer is a B2 error."""
    if response.status_code != 200:
        raise ObjectStoreError(f"B2 {expected} returned HTTP {response.status_code}")
    root = ElementTree.fromstring(response.content)
    if root.tag.rsplit("}", 1)[-1] != expected:
        raise ObjectStoreError(f"B2 did not answer {expected}")
    return root


def _text(root: ElementTree.Element, name: str) -> str:
    """One child element's text, whatever the namespace."""
    return next((item.text or "" for item in root if item.tag.rsplit("}", 1)[-1] == name), "")


class CaseVaultStore(ObjectStore):
    """The existing B2 signer, with the few calls a move and the ``.propria/`` home writer need."""

    async def request(self, method: str, key: str, *, params=None, headers=None, body=b""):
        """Send one signed request. Provider errors expose only operation and status."""
        import hashlib

        return await self.client.request(
            method, self._url(key, params),
            headers=self._headers(method, key, headers, query=canonical_query(params),
                                  payload_sha256=hashlib.sha256(body).hexdigest()),
            content=body)

    async def head_optional(self, key: str, version: str = "") -> dict | None:
        """The current (or exact) version's ``{version, size, copy_metadata}``; None when absent."""
        response = await self.request("HEAD", key, params={"versionId": version} if version else None)
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise ObjectStoreError(f"B2 HEAD returned HTTP {response.status_code}")
        pin = response.headers.get("x-amz-version-id")
        if not pin or (version and pin != version):
            raise ObjectStoreError("B2 did not confirm the requested version")
        return {"version": pin, "size": int(response.headers["content-length"]),
                "copy_metadata": {name: value for name, value in response.headers.items()
                                  if name.startswith("x-amz-meta-") or name in {
                                      "cache-control", "content-disposition", "content-encoding",
                                      "content-language", "content-type", "expires"}}}

    async def copy_object(self, key: str, version: str, size: int, target: str, metadata: dict) -> None:
        """Server-side copy of ``key`` at ``version`` to ``target``; multipart above 5 GB, resuming B2's parts."""
        source = quote(f"/{self.bucket}/{key}", safe="/") + "?" + canonical_query({"versionId": version})
        if size <= SINGLE_COPY_LIMIT:
            _xml(await self.request("PUT", target, headers={
                **metadata, "x-amz-copy-source": source, "x-amz-metadata-directive": "REPLACE"}),
                "CopyObjectResult")
            return
        listing = _xml(await self.request("GET", "", params={"uploads": "", "prefix": target}),
                       "ListMultipartUploadsResult")
        upload = next((_text(item, "UploadId") for item in listing
                       if item.tag.rsplit("}", 1)[-1] == "Upload" and _text(item, "Key") == target), "")
        if not upload:
            upload = _text(_xml(await self.request("POST", target, params={"uploads": ""}, headers=metadata),
                                "InitiateMultipartUploadResult"), "UploadId")
        held, marker = {}, ""
        while True:  # the parts B2 already holds from an interrupted run
            params = {"uploadId": upload, "max-parts": "1000"} | ({"part-number-marker": marker} if marker else {})
            page = _xml(await self.request("GET", target, params=params), "ListPartsResult")
            held |= {int(_text(p, "PartNumber")): _text(p, "ETag") for p in page if p.tag.rsplit("}", 1)[-1] == "Part"}
            marker = _text(page, "NextPartNumberMarker")
            if _text(page, "IsTruncated").lower() != "true" or not marker:
                break
        width = max(PART, -(-size // MAX_PARTS))
        done = ElementTree.Element("CompleteMultipartUpload")
        for number, start in enumerate(range(0, size, width), 1):
            etag = held.get(number) or _text(_xml(await self.request(
                "PUT", target, params={"uploadId": upload, "partNumber": str(number)},
                headers={"x-amz-copy-source": source,
                         "x-amz-copy-source-range": f"bytes={start}-{min(size, start + width) - 1}"}),
                "CopyPartResult"), "ETag")
            part = ElementTree.SubElement(done, "Part")
            ElementTree.SubElement(part, "PartNumber").text = str(number)
            ElementTree.SubElement(part, "ETag").text = etag
        _xml(await self.request("POST", target, params={"uploadId": upload},
                                headers={"content-type": "application/xml"},
                                body=ElementTree.tostring(done, encoding="utf-8")), "CompleteMultipartUploadResult")

    async def hide_version(self, key: str, version: str) -> dict:
        """Hide the old name with a keyed DELETE (B2 keeps ``version``); an already hidden name is left alone.

        Output: ``{state: "hidden" | "already_hidden", delete_marker_version}``. A newer current version under
        the old name is not hidden (MoveFailed): that is a different file now.
        """
        current = await self.head_optional(key)
        if current is None:
            return {"state": "already_hidden", "delete_marker_version": None}
        if current["version"] != version:
            raise MoveFailed(f"{key} has a newer version than the one moved; it was left in place")
        response = await self.request("DELETE", key)
        if response.status_code not in (200, 204):
            raise ObjectStoreError(f"B2 DeleteObject returned HTTP {response.status_code}")
        return {"state": "hidden", "delete_marker_version": response.headers.get("x-amz-version-id")}

    async def put_bytes(
        self,
        key: str,
        body: bytes,
        content_type: str = "application/octet-stream",
        *,
        if_none_match: bool = False,
        metadata: dict[str, str] | None = None,
    ) -> str:
        """Write one object and return its provider version ID."""
        headers: dict[str, str] = {"content-type": content_type}
        if if_none_match:
            headers["if-none-match"] = "*"
        if metadata:
            for meta_key, meta_val in metadata.items():
                name = meta_key if meta_key.lower().startswith("x-amz-meta-") else f"x-amz-meta-{meta_key}"
                headers[name] = str(meta_val)
        response = await self.request("PUT", key, headers=headers, body=body)
        version = response.headers.get("x-amz-version-id")
        if response.status_code != 200 or not version:
            raise ObjectStoreError(f"Object store PUT {key} returned HTTP {response.status_code}")
        return version

    async def delete_key(self, key: str) -> None:
        """Hide one object behind a delete marker without deleting prior versions."""
        response = await self.request("DELETE", key)
        if response.status_code not in (200, 204):
            raise ObjectStoreError(f"Object store DELETE {key} returned HTTP {response.status_code}")


async def move_file(store: CaseVaultStore | GoogleDriveStore, member: dict) -> dict:
    """Move one planned file: copy server-side, confirm the destination at the same size, hide the old name.

    Input: a plan member ``{path, key, b2_version, size, destination}``. Output: ``{destination_version,
    hidden}`` (``hidden`` is None when the file was already home). A destination already there at the same
    size is not copied again (a resumed move). A destination already there at a different size is never written
    over: MoveFailed names both paths and sizes and the run stops. Raises MoveFailed in plain words for a
    missing source or a size that differs, ObjectStoreError for a provider error. Drive retains the
    source and validates the recorded revision and SHA-256 at the destination.
    """
    from ..gdrive_store import GoogleDriveStore

    name, key, version, size = member.get("path") or member["key"], member["key"], member["b2_version"], member["size"]
    target = member["destination"]
    current = await store.head_optional(target)
    if isinstance(store, GoogleDriveStore):
        if key != target and current is None:
            source = await store.head_optional(key)
            if source is None or source["version"] != version or source["size"] != size:
                raise MoveFailed(f"{name}: Google Drive could not verify the pinned source")
            await store.copy_object(key, version, size, target, source["copy_metadata"])
        verified = await store.verified_placement(key, version, size, target)
        return {"destination_version": verified["version"], "hidden": None}
    if key != target and current is not None and current["size"] != size:
        raise MoveFailed(f"{name}: a different file with the same name is already in the package folder. "
                         f"Destination {target} holds {current['size']} bytes; the source {key} holds {size} bytes. "
                         "Nothing was copied over it and the move stopped here.")
    if key != target and current is None:
        source = await store.head_optional(key, version)
        if source is None:
            raise MoveFailed(f"{name}: the original {key} (version {version}) is not in B2")
        if source["size"] != size:
            raise MoveFailed(f"{name}: B2 holds {source['size']} bytes at {key}; the package recorded {size}")
        await store.copy_object(key, version, size, target, source["copy_metadata"])
        current = await store.head_optional(target)
    if current is None or current["size"] != size:
        raise MoveFailed(f"{name}: {target} is not in B2 at {size} bytes after the copy")
    hidden = await store.hide_version(key, version) if key != target else None
    return {"destination_version": current["version"], "hidden": hidden}
