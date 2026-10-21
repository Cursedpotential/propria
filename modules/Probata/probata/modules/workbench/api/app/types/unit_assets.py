"""Resolve retained attachment references without guessing by basename.

Inputs: stored native attachment fields and configured source roots. Outputs:
source coordinates and descriptors. Pure; no I/O, ingestion or identity edits.
Byline: ChatGPT, 2026-10-18.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import posixpath
from typing import Any


def opaque(value: list[Any]) -> str:
    """Encode stable locator coordinates; this identifier grants no access.

    Input: JSON coordinates. Output: URL-safe identity. Pure; callers recheck scope.
    """
    return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).decode().rstrip("=")


def locate(source_ref: str, roots: dict) -> tuple[Any, str]:
    """Map an exact retained locator to the most-specific configured root.

    Inputs: locator and existing root registry. Output: root and relative key.
    Pure; never substitutes buckets, drops directories or decodes percent escapes.
    """
    matches = [root for root in roots.values() if source_ref.startswith(root.root_ref)]
    if not matches:
        raise ValueError("This source location is not in the configured source roots")
    root = max(matches, key=lambda item: len(item.root_ref))
    key = source_ref[len(root.root_ref):]
    if not key or key.startswith("/") or any(x in {".", ".."} for x in key.split("/")) or any(c in key for c in "\x00\r\n\\"):
        raise ValueError("The retained source locator is not an exact object key")
    return root, key


def reference_uri(value: str, source_key: str) -> str | None:
    """Resolve export-relative or member-relative media using the full source path.

    Inputs: native URI and its raw source file. Output: one deterministic locator
    or None. Pure; external links, ambiguous roots and escaping paths stay unresolved.
    """
    if not value or any(c in value for c in "\x00\r\n\\"):
        return None
    if "://" in value:
        return value if not value.lower().startswith(("http://", "https://", "file://", "data:")) else None
    if value.startswith(("/", "data:", "javascript:")) or "://" not in source_key:
        return None
    scheme, rest = source_key.split("://", 1)
    bucket, sep, path = rest.partition("/")
    if not sep:
        return None
    # The ELT source locator can name a derived thread. Relative export references
    # still belong to the original export, not an arbitrarily guessed basename.
    source_path = path.split(".derived/", 1)[0]
    base = posixpath.dirname(source_path)
    boundary = base
    for marker in ("your_facebook_activity/messages/", "messages/"):
        segment = "/" + marker
        at = ("/" + source_path).find(segment)
        if at >= 0:
            export_prefix = ("/" + source_path)[:at].lstrip("/")
            boundary = export_prefix
            if value.startswith(marker):
                base = export_prefix
            elif value.startswith("messages/") and marker.startswith("your_facebook_activity/"):
                base = posixpath.join(export_prefix, "your_facebook_activity")
            break
    target = posixpath.normpath(posixpath.join(base, value))
    if target == ".." or target.startswith("../") or (boundary and not target.startswith(boundary + "/")):
        return None
    return f"{scheme}://{bucket}/{target}"


def descriptors(row: dict) -> list[dict]:
    """Expose each retained attachment occurrence with its raw-record anchor.

    Input: one normalized row's lineage-backed raw attachment arrays. Output:
    separate occurrence descriptors, not deduplicated files. Pure; no byte claims.
    """
    items = []
    for raw in row.get("raw_attachments") or []:
        native = raw.get("native_attachments")
        metadata = raw.get("metadata_attachments")
        # These are alternative producer representations, not independent files.
        lane = "native_fields" if isinstance(native, list) and native else "native_metadata"
        entries = native if lane == "native_fields" else metadata
        if not isinstance(entries, list):
            continue
        for ordinal, entry in enumerate(entries):
            fields = entry if isinstance(entry, dict) else {"uri": entry} if isinstance(entry, str) else {}
            uri = fields.get("uri") or fields.get("source_locator_ref")
            uri = uri if isinstance(uri, str) else None
            source_ref = reference_uri(uri or "", raw["raw_source_key"])
            filename = fields.get("name") or fields.get("filename") or (uri.rsplit("/", 1)[-1] if uri else None)
            filename = filename if isinstance(filename, str) else None
            media = fields.get("mime") or fields.get("media_type") or mimetypes.guess_type(filename or "")[0]
            items.append({
                "id": opaque([raw["raw_record_id"], lane, ordinal]),
                "record_id": row["id"], "raw_record_id": raw["raw_record_id"],
                "source_version_id": raw["raw_source_version_id"], "generation_id": row["generation_id"],
                "ordinal": ordinal, "filename": filename, "media_type": media if isinstance(media, str) else None,
                "original_uri": uri, "source_ref": source_ref, "raw_source_key": raw["raw_source_key"],
                "reference_status": "resolved_locator" if source_ref else "unresolved_locator",
                "basis": lane, "metadata": entry,
            })
    return items
