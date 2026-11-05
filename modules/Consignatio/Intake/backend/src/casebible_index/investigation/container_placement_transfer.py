"""Copy and independently verify one pinned placement member, retaining every source.

Inputs are server-validated membership pins and a reserved destination. The caller
must hold durable, exclusive ownership of that destination and operation while an
Activity runs, including timed-out attempts. These primitives do not reserve keys,
orchestrate a container, publish membership, abort uploads, or remove any objects.

B2 API contracts: https://www.backblaze.com/apidocs/s3-upload-part-copy,
https://www.backblaze.com/apidocs/s3-list-parts and
https://www.backblaze.com/apidocs/s3-complete-multipart-upload.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from typing import Literal
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET

from ..object_store import ObjectStoreError, canonical_query
from .container_move import BUCKET, HOME_PREFIX, CaseVaultStore, json_bytes

MIN_PART = 5 * 1024 * 1024
MAX_PART = 5_000_000_000
DEFAULT_PART = 128 * 1024 * 1024
SINGLE_COPY_LIMIT = 5_000_000_000
MAX_PARTS = 10_000
CONTRACT = "propria.placement-transfer/v1"


def _safe_path(value: str) -> bool:
    """Check a nonempty object path, including encoded traversal and control characters."""
    if not isinstance(value, str):
        return False
    decoded = unquote(value)
    return bool(decoded) and not (
        "\\" in decoded or any(ord(c) < 32 for c in decoded)
        or any(p in ("", ".", "..") for p in decoded.split("/"))
    )


def transfer_identity(home: str, operation: str, member: dict) -> dict:
    """Validate one pinned transfer and return its immutable replay identity.

    Inputs: container home, operation ID, exact physical member. Output: identity
    metadata only. Effects: none. Use before any provider or receipt write.
    """
    if (not isinstance(home, str) or not home.startswith(HOME_PREFIX)
            or not home.endswith("/") or not _safe_path(home[:-1])
            or home == HOME_PREFIX):
        raise ValueError("Placement needs a container directory below the Containers volume")
    if not isinstance(operation, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", operation):
        raise ValueError("Placement operation must be a safe, stable identifier")
    key, target = member.get("key"), member.get("destination")
    version, size = member.get("b2_version"), member.get("size")
    if (member.get("bucket") != BUCKET or not _safe_path(key) or not _safe_path(target)
            or not target.startswith(home)
            or unquote(target[len(home):]).split("/")[0] == ".propria"
            or not isinstance(version, str) or not version or version == "null"
            or type(size) is not int or size < 0):
        raise ValueError("Placement requires exact B2 version/size and a safe member destination")
    pinned = {"bucket": BUCKET, "key": key, "b2_version": version,
              "size": size, "destination": target}
    identity = {"contract": CONTRACT, "home": home, "operation": operation, "member": pinned}
    return identity | {"member_digest": hashlib.sha256(json_bytes(identity)).hexdigest()}


def part_ranges(size: int, preferred_size: int = DEFAULT_PART) -> list[tuple[int, int, int]]:
    """Return contiguous numbered ranges within B2's part limits, with no source I/O.

    The part size grows for very large objects so the plan never exceeds 10,000
    parts. The final range may be smaller than the normal minimum.
    """
    if type(size) is not int or size <= 0:
        raise ValueError("Multipart copy requires a positive integer length")
    if type(preferred_size) is not int or not MIN_PART <= preferred_size <= MAX_PART:
        raise ValueError("Multipart part size is outside the provider limits")
    width = max(preferred_size, (size + MAX_PARTS - 1) // MAX_PARTS)
    if width > MAX_PART:
        raise ValueError("Object exceeds the provider's multipart capacity")
    return [(number, start, min(size, start + width) - 1)
            for number, start in enumerate(range(0, size, width), 1)]


def _prefix(identity: dict) -> str:
    """Locate only this operation/member's retained receipt directory."""
    return (identity["home"] + ".propria/placements/" + identity["operation"] + "/"
            + identity["member_digest"] + "/")


def _tag(identity: dict) -> str:
    """Bind object metadata to both the operation and exact source/destination pins."""
    return identity["member_digest"]


def _xml(response, expected: str) -> ET.Element:
    """Reject HTTP and embedded S3 errors without exposing a provider response body."""
    if response.status_code != 200:
        raise ObjectStoreError(f"B2 {expected} returned HTTP {response.status_code}")
    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as exc:
        raise ObjectStoreError(f"B2 {expected} returned invalid XML") from exc
    if root.tag.rsplit("}", 1)[-1] != expected:
        raise ObjectStoreError(f"B2 did not confirm {expected}")
    return root


def _text(root: ET.Element, name: str) -> str:
    """Read an S3 XML field independently of the response's namespace style."""
    return next((item.text or "" for item in root if item.tag.rsplit("}", 1)[-1] == name), "")


async def _receipt(store: CaseVaultStore, key: str, identity: dict) -> dict | None:
    """Read a version-pinned receipt and reject another operation's metadata."""
    head = await store.head_optional(key)
    if not head:
        if await store.has_retained_version(key):
            raise ValueError("Placement receipt is hidden by a later version; reconcile it first")
        return None
    value = await store.read_document(key, head["version"])
    if head["operation"] != _tag(identity) or value.get("identity") != identity:
        raise ValueError("Placement receipt belongs to different transfer input")
    return value


async def _save(store: CaseVaultStore, key: str, value: dict, identity: dict) -> dict:
    """Write/read back one immutable receipt, returning its exact version reference."""
    version = await store.put_document(key, value, _tag(identity))
    return value | {"receipt_key": key, "receipt_version": version}


async def read_member_receipt(store: CaseVaultStore, *, home: str, operation: str, member: dict,
                              stage: Literal["copy", "verification"] = "copy") -> dict | None:
    """Read the exact retained copy or verification receipt without writing or copying.

    Inputs: exact transfer identity and receipt stage. Output: validated receipt
    and immutable B2 locator, or None if absent. Effects: metadata/JSON reads only.
    Use for catalog publication/recovery; separately recheck current destination
    and retained source heads before publishing their placement mapping.
    """
    identity = transfer_identity(home, operation, member)
    if store.bucket != BUCKET or stage not in ("copy", "verification"):
        raise ValueError("Invalid placement receipt bucket or stage")
    key = _prefix(identity) + stage + ".json"
    head = await store.head_optional(key)
    if not head:
        if await store.has_retained_version(key):
            raise ValueError("Placement receipt has a hidden retained version; reconcile it first")
        return None
    value = await store.read_document(key, head["version"])
    if head["operation"] != _tag(identity) or value.get("identity") != identity:
        raise ValueError("Placement receipt belongs to different transfer input")
    expected_state = "verified" if stage == "verification" else "copied_unverified"
    if (value.get("state") != expected_state or value.get("source_retained") is not True
            or not value.get("destination_version")):
        raise ValueError("Placement receipt has incomplete transfer proof")
    if stage == "verification" and (
        not re.fullmatch(r"[a-f0-9]{64}", value.get("sha256", ""))
        or not re.fullmatch(r"[a-f0-9]{40}", value.get("sha1", ""))
    ):
        raise ValueError("Placement verification receipt has invalid digests")
    return value | {"receipt_key": key, "receipt_version": head["version"]}


async def validate_prior_placement(store: CaseVaultStore, *, member: dict,
                                   current: dict | None = None) -> dict:
    """Resolve a prior verified placement of the same pinned physical source/destination.

    Inputs: trusted planned prior_placement operation/home/version and member pins;
    optional freshly read current destination metadata. Output: exact retained
    verification receipt. Effects: provider reads only. Use for incremental plans,
    never to accept a caller's checksum or bare claim that a destination is equal.
    """
    prior = member.get("prior_placement")
    if (not isinstance(prior, dict) or not isinstance(prior.get("destination_version"), str)
            or not prior["destination_version"]):
        raise ValueError("Destination needs a persisted prior verified placement reference")
    receipt = await read_member_receipt(store, home=prior.get("home"),
                                       operation=prior.get("operation"), member=member,
                                       stage="verification")
    if not receipt or receipt["destination_version"] != prior["destination_version"]:
        raise ValueError("Prior placement reference differs from its verified receipt")
    if current is None:
        current = await store.head_optional(member["destination"])
    original = await store.head_optional(member["key"], member["b2_version"])
    if (not current or current["version"] != receipt["destination_version"]
            or current["size"] != member["size"] or not original
            or original["size"] != member["size"]):
        raise ValueError("Prior verified destination or retained original changed")
    return receipt


async def _uploads(store: CaseVaultStore, target: str) -> list[str]:
    """List uploads for one exact reserved key, following every provider page."""
    params = {"uploads": "", "prefix": target, "max-uploads": "1000"}
    result, seen = [], set()
    while True:
        root = _xml(await store.request("GET", "", params=params), "ListMultipartUploadsResult")
        for child in root:
            if child.tag.rsplit("}", 1)[-1] == "Upload" and _text(child, "Key") == target:
                upload_id = _text(child, "UploadId")
                if not upload_id or upload_id in result:
                    raise ObjectStoreError("B2 returned a missing or duplicate upload identifier")
                result.append(upload_id)
        if _text(root, "IsTruncated").lower() != "true":
            return result
        cursor = (_text(root, "NextKeyMarker"), _text(root, "NextUploadIdMarker"))
        if not cursor[0] or cursor in seen:
            raise ObjectStoreError("B2 multipart upload listing cursor did not advance")
        seen.add(cursor)
        params.update({"key-marker": cursor[0], "upload-id-marker": cursor[1]})


async def _parts(store: CaseVaultStore, target: str, upload_id: str) -> dict[int, dict]:
    """Read every retained part's provider size and ETag for interruption recovery."""
    params = {"uploadId": upload_id, "max-parts": "1000"}
    result, seen = {}, set()
    while True:
        root = _xml(await store.request("GET", target, params=params), "ListPartsResult")
        if _text(root, "UploadId") != upload_id or _text(root, "Key") != target:
            raise ObjectStoreError("B2 part listing named a different upload")
        for child in root:
            if child.tag.rsplit("}", 1)[-1] == "Part":
                number = int(_text(child, "PartNumber"))
                etag, size = _text(child, "ETag"), int(_text(child, "Size"))
                if number in result or not 1 <= number <= MAX_PARTS or not etag or size < 1:
                    raise ObjectStoreError("B2 returned an invalid or duplicate multipart part")
                result[number] = {"etag": etag, "size": size}
        if _text(root, "IsTruncated").lower() != "true":
            return result
        cursor = _text(root, "NextPartNumberMarker")
        if not cursor or cursor in seen:
            raise ObjectStoreError("B2 multipart part listing cursor did not advance")
        seen.add(cursor)
        params["part-number-marker"] = cursor


async def _multipart(store: CaseVaultStore, identity: dict, source_meta: dict,
                     preferred_size: int, heartbeat: Callable) -> str:
    """Copy one member in retained parts, reconciling uncertain initiation and completion.

    Requires exclusive destination ownership throughout retries. Interrupted
    uploads and their immutable receipts remain retained; nothing is aborted.
    """
    member, base = identity["member"], _prefix(identity)
    target = member["destination"]
    ranges = part_ranges(member["size"], preferred_size)
    intent = {"identity": identity, "ranges": [list(row) for row in ranges]}
    old_intent = await _receipt(store, base + "multipart-intent.json", identity)
    if old_intent and old_intent != intent:
        raise ValueError("Multipart size policy changed; resume the original plan")
    upload = await _receipt(store, base + "upload.json", identity)
    if not upload:
        active = await _uploads(store, target)
        if active and not old_intent:
            raise ValueError("Destination already has an unrelated unfinished upload")
        if len(active) > 1:
            raise ValueError("Multiple unfinished uploads require explicit reconciliation")
        if old_intent and not active:
            raise ObjectStoreError(
                "Multipart initiation is uncertain and no upload is visible; "
                "retry reconciliation without starting another upload"
            )
        await _save(store, base + "multipart-intent.json", intent, identity)
        if active:
            # This intent was persisted before initiation under the caller's exclusive lease.
            upload_id = active[0]
        else:
            root = _xml(await store.request("POST", target, params={"uploads": ""},
                        headers={**source_meta["copy_metadata"],
                                 "x-amz-meta-propria-transfer": _tag(identity)}),
                        "InitiateMultipartUploadResult")
            upload_id = _text(root, "UploadId")
            if not upload_id or _text(root, "Key") != target:
                raise ObjectStoreError("B2 did not return the reserved multipart upload")
        upload = {"identity": identity, "upload_id": upload_id}
        await _save(store, base + "upload.json", upload, identity)
    upload_id = upload["upload_id"]
    present = await _parts(store, target, upload_id)
    if set(present) - {row[0] for row in ranges}:
        raise ValueError("Upload contains parts outside the frozen transfer plan")
    source = quote(f"/{BUCKET}/{member['key']}", safe="/")
    source += "?" + canonical_query({"versionId": member["b2_version"]})
    completion = ET.Element("CompleteMultipartUpload")
    for number, start, end in ranges:
        heartbeat()
        key = base + f"parts/{number:05d}.json"
        saved = await _receipt(store, key, identity)
        actual = present.get(number)
        expected = {"identity": identity, "upload_id": upload_id,
                    "part_number": number, "start": start, "end": end}
        if saved and any(saved.get(k) != value for k, value in expected.items()):
            raise ValueError("Part receipt differs from the frozen transfer plan")
        if actual:
            if actual["size"] != end - start + 1 or (saved and saved["etag"] != actual["etag"]):
                raise ValueError("Retained multipart part differs from its receipt")
            etag = actual["etag"]
        else:
            if saved:
                raise ValueError("Receipted multipart part disappeared; reconcile provider state")
            root = _xml(await store.request("PUT", target,
                        params={"uploadId": upload_id, "partNumber": str(number)},
                        headers={"x-amz-copy-source": source,
                                 "x-amz-copy-source-range": f"bytes={start}-{end}"}),
                        "CopyPartResult")
            etag = _text(root, "ETag")
            if not etag:
                raise ObjectStoreError("B2 did not return the copied part ETag")
        await _save(store, key, expected | {"etag": etag}, identity)
        part = ET.SubElement(completion, "Part")
        ET.SubElement(part, "PartNumber").text = str(number)
        ET.SubElement(part, "ETag").text = etag
    heartbeat()
    current = await store.head_optional(target)
    if current:
        if current["operation"] != _tag(identity) or current["size"] != member["size"]:
            raise ValueError("Destination became occupied before multipart completion")
        return current["version"]
    if await store.has_retained_version(target):
        raise ValueError("Destination acquired a retained version before multipart completion")
    response = await store.request("POST", target, params={"uploadId": upload_id},
                                   headers={"content-type": "application/xml"},
                                   body=ET.tostring(completion, encoding="utf-8"))
    _xml(response, "CompleteMultipartUploadResult")
    version = response.headers.get("x-amz-version-id")
    if not version:
        raise ObjectStoreError("B2 did not confirm the completed destination version")
    return version


async def copy_member(store: CaseVaultStore, *, home: str, operation: str, member: dict,
                      heartbeat: Callable, part_size: int = DEFAULT_PART,
                      multipart_threshold: int = SINGLE_COPY_LIMIT) -> dict:
    """Copy one exact member and persist a replayable copy receipt without removing its source.

    Inputs: pinned member, reserved home/operation and synchronous heartbeat.
    Output: unverified copy receipt with exact destination version. Effects:
    B2 copy and immutable sidecars only. Schedule verify_member separately before
    catalog publication. Lower thresholds enable small, retained multipart fixtures.
    """
    identity = transfer_identity(home, operation, member)
    if store.bucket != BUCKET:
        raise ValueError("Placement store must use the approved Case Vault bucket")
    if type(multipart_threshold) is not int or not 0 <= multipart_threshold <= SINGLE_COPY_LIMIT:
        raise ValueError("Multipart threshold cannot exceed the provider single-copy limit")
    key = _prefix(identity) + "copy.json"
    old = await _receipt(store, key, identity)
    pinned = identity["member"]
    prior_receipt = None
    source = await store.head_optional(pinned["key"], pinned["b2_version"])
    if not source or source["size"] != pinned["size"]:
        raise ValueError("Pinned source version is absent or has a different length")
    current = await store.head_optional(pinned["destination"])
    if old:
        if not current or current["version"] != old["destination_version"]:
            raise ValueError("Receipted destination changed; reconcile its exact version")
        return await _save(store, key, old, identity)
    if pinned["key"] == pinned["destination"]:
        if not current or current["version"] != pinned["b2_version"]:
            raise ValueError("Already-placed source is no longer the current pinned version")
        version, method = pinned["b2_version"], "already_present"
    elif current:
        if current["operation"] == _tag(identity) and current["size"] == pinned["size"]:
            version, method = current["version"], "reconciled_copy"
        else:
            prior_receipt = await validate_prior_placement(store, member=member, current=current)
            version, method = current["version"], "verified_prior_placement"
    else:
        if await store.has_retained_version(pinned["destination"]):
            raise ValueError("Destination has retained versions; it is not an unused key")
        latest = await store.head_optional(pinned["key"])
        if not latest or latest["version"] != pinned["b2_version"]:
            raise ValueError("Source changed since selection; review its current version")
        intent_key = _prefix(identity) + "copy-intent.json"
        if await _receipt(store, intent_key, identity):
            raise ObjectStoreError(
                "Copy initiation is uncertain and no destination is visible; "
                "retry reconciliation without starting another copy"
            )
        if pinned["size"] <= multipart_threshold and await _receipt(
            store, _prefix(identity) + "multipart-intent.json", identity
        ):
            raise ValueError("An existing multipart transfer must resume its original copy policy")
        heartbeat()
        if pinned["size"] > multipart_threshold:
            version = await _multipart(store, identity, source, part_size, heartbeat)
            method = "multipart_copy"
        else:
            await _save(store, intent_key, {"identity": identity}, identity)
            version = await store.copy_version(pinned, _tag(identity))
            method = "copy_object"
    copied = await store.head_optional(pinned["destination"], version)
    if not copied or copied["size"] != pinned["size"]:
        raise ObjectStoreError("Copied destination length/version was not confirmed")
    receipt = {"identity": identity, "destination_version": version, "method": method,
               "state": "copied_unverified", "source_retained": True}
    if prior_receipt:
        receipt["prior_verification"] = {
            "receipt_key": prior_receipt["receipt_key"],
            "receipt_version": prior_receipt["receipt_version"],
        }
    return await _save(store, key, receipt, identity)


async def verify_member(store: CaseVaultStore, *, home: str, operation: str, member: dict,
                        copy_receipt: dict, heartbeat: Callable) -> dict:
    """Independently stream both pinned copies and retain their matching digest receipt.

    Inputs: exact transfer and prior copy receipt. Output: verified source and
    destination pins, content digests and receipt version. Effects: reads both
    full objects in bounded memory, writes one immutable receipt, removes nothing.
    Use this after copy_member; it does not publish catalog placement state.
    """
    identity = transfer_identity(home, operation, member)
    if store.bucket != BUCKET or copy_receipt.get("identity") != identity:
        raise ValueError("Copy receipt does not identify this transfer")
    persisted = await _receipt(store, _prefix(identity) + "copy.json", identity)
    if not persisted or any(copy_receipt.get(k) != value for k, value in persisted.items()):
        raise ValueError("Copy receipt does not match the persisted provider receipt")
    version = persisted["destination_version"]
    pinned = identity["member"]
    current = await store.head_optional(pinned["destination"])
    if not current or current["version"] != version:
        raise ValueError("Destination changed before independent verification")
    source_sha256, source_sha1 = await store.digest(
        pinned["key"], pinned["b2_version"], pinned["size"], heartbeat)
    target_sha256, target_sha1 = await store.digest(
        pinned["destination"], version, pinned["size"], heartbeat)
    if (source_sha256, source_sha1) != (target_sha256, target_sha1):
        raise ObjectStoreError("Source and destination bytes differ; both copies are retained")
    if member.get("sha1") and member["sha1"].lower() != source_sha1:
        raise ValueError("Pinned source bytes differ from the selected source checksum")
    current = await store.head_optional(pinned["destination"])
    original = await store.head_optional(pinned["key"], pinned["b2_version"])
    if not current or current["version"] != version or not original:
        raise ValueError("Source or current destination changed during verification")
    receipt = {"identity": identity, "destination_version": version,
               "sha256": source_sha256, "sha1": source_sha1, "state": "verified",
               "source_retained": True}
    return await _save(store, _prefix(identity) + "verification.json", receipt, identity)
