"""Browse actual unit files, including files with no imported PG representation.

Inputs: an existing selected unit and explicit nested folder. Outputs: original
file inventory and existing source-reader descriptors. Reads only; no reimport.
Byline: ChatGPT, 2026-10-18.
"""
from __future__ import annotations

import asyncio
import base64
import json
import mimetypes
from datetime import datetime, timezone
from urllib.parse import urlencode

from app.repo import object_store_client as store
from app.repo.source_unit_marks import read_all, UnitMarkStoreError
from app.service import imported, imported_units
from app.service.source_inspection import preview_source, SourceInspectionError
from app.types.source_inspection import SourceInspectionRequest
from app.types.unit_assets import locate, opaque


def _marks(source_ref: str) -> tuple[list[dict], str]:
    """Read already-saved ancestor units; a missing store is not an empty inventory.

    Input: selected source ref. Output: enclosing marks and coverage state.
    Read-only; no folder is designated atomic by opening this view.
    """
    try:
        marks = [mark for mark in read_all() if source_ref == str(mark.get("unit_root", "")).rstrip("/")
                 or source_ref.startswith(str(mark.get("unit_root", "")).rstrip("/") + "/")]
        return sorted(marks, key=lambda mark: len(mark["unit_root"])), "available"
    except (UnitMarkStoreError, OSError):
        return [], "unavailable"


async def file_scope(source_id: str) -> dict:
    """Resolve original-file scope without conflating it with normalized coverage.

    Input: import ID. Output: registered read scope plus a structural or owner-marked
    original directory. Reads summaries and saved marks; no full-corpus scan.
    """
    scope = await imported_units.resolve(source_id)
    selected = next(item for item in scope["members"] if item["id"] == source_id)
    marks, status = await asyncio.to_thread(_marks, selected["export_key"])
    directory = scope["root"] if scope["membership_basis"] == "registered_facebook_folder" else None
    if directory is None and marks:
        directory = marks[-1]["unit_root"].rstrip("/")
    return {"scope": scope, "selected": selected, "directory": directory,
            "ancestor_units": marks, "unit_marks_status": status}


def _cursor(token: str | None, expected: str) -> str | None:
    """Check listing continuation against the exact unit and folder.

    Input: opaque page cursor. Output: provider continuation. Pure; no scope widening.
    """
    if token is None:
        return None
    try:
        scope, cursor = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
        if scope != expected or not isinstance(cursor, str) or not cursor:
            raise ValueError()
        return cursor
    except (ValueError, TypeError, UnicodeError):
        raise imported.ImportedError("This file cursor belongs to a different folder", 422) from None


async def files(source_id: str, folder: str, cursor: str | None, limit: int) -> dict:
    """List one actual folder page, retaining directories and import-state links.

    Inputs: import ID, nested relative folder, cursor and limit. Output: live listing
    with provider metadata and exact import associations. Read-only, no byte reads.
    """
    context = await file_scope(source_id)
    directory = context["directory"]
    if folder and (folder.startswith("/") or any(x in {".", ".."} for x in folder.split("/"))
                   or any(c in folder for c in "\\\x00\r\n")):
        raise imported.ImportedError("Choose a folder inside this unit", 422)
    if folder and directory is None:
        raise imported.ImportedError("This source has no recorded directory unit", 422)
    target = directory.rstrip("/") + "/" + folder.strip("/") + "/" if directory else context["selected"]["export_key"]
    if directory and not folder:
        target = directory.rstrip("/") + "/"
    try:
        # locate() expects an object key; directory sentinels are removed before I/O.
        root, key = locate(target + "__unit_listing__" if directory else target, store.SOURCE_ROOTS)
        prefix = key.removesuffix("__unit_listing__") if directory else key
        provider_cursor = _cursor(cursor, target)
        if directory:
            page = await asyncio.to_thread(store.list_source_objects, root_id=root.root_id,
                                            prefix=prefix, continuation_token=provider_cursor, max_keys=limit)
        else:
            head = await asyncio.to_thread(store.head_source_object, root.root_id, key)
            page = {"Contents": [{"Key": key, "Size": head["ContentLength"], "ETag": head["ETag"], "LastModified": head.get("LastModified")} ]}
    except ValueError as error:
        raise imported.ImportedError(str(error), 422) from None
    except RuntimeError:
        raise imported.ImportedError("Original-file listing is unavailable; imported messages remain readable", 503) from None
    exports, _ = await imported._exports()
    by_ref = {item["export_key"]: item for item in exports}
    result = []
    for obj in page.get("Contents", []):
        k = str(obj.get("Key", ""))
        if not k or k.endswith("/"):
            continue
        if (directory and not k.startswith(prefix)) or (not directory and k != key):
            raise imported.ImportedError("The source listing returned an unrelated key", 502)
        ref = root.source_ref(k)
        known = by_ref.get(ref)
        entry = {"name": k.rsplit("/", 1)[-1], "source_ref": ref, "key": k,
                 "byte_length": obj.get("Size"), "etag": obj.get("ETag"),
                 "last_modified": imported._iso(obj.get("LastModified")),
                 "media_type": mimetypes.guess_type(k)[0] or "application/octet-stream",
                 "imported_source_id": known["id"] if known else None,
                 "import_state": "registered" if known else "not_registered"}
        entry["preview_href"] = f"/api/imported/sources/{source_id}/unit/file-preview?" + urlencode({"source_ref": ref, "etag": obj.get("ETag") or ""})
        result.append(entry)
    folders = []
    base = locate(directory.rstrip("/") + "/__unit_listing__", store.SOURCE_ROOTS)[1].removesuffix("__unit_listing__") if directory else ""
    for item in page.get("CommonPrefixes", []):
        child = str(item.get("Prefix", ""))
        if not child.startswith(prefix) or child == prefix:
            raise imported.ImportedError("The source listing returned an unrelated directory", 502)
        folders.append({"name": child.rstrip("/").rsplit("/", 1)[-1], "folder": child[len(base):], "source_ref": root.source_ref(child)})
    truncated = bool(page.get("IsTruncated"))
    next_token = page.get("NextContinuationToken")
    if truncated and not next_token:
        raise imported.ImportedError("The source listing is incomplete without a continuation cursor", 502)
    return {"items": result, "folders": folders, "next_cursor": opaque([target, next_token]) if truncated else None,
            "directory_ref": directory, "folder": folder, "read_at": datetime.now(timezone.utc).isoformat(),
            "ancestor_units": context["ancestor_units"], "unit_marks_status": context["unit_marks_status"],
            "coverage": "Live original-file listing, not an assertion that every referenced attachment was supplied.",
            "complete": not truncated, "basis": "live_source_listing"}


def preview_locator(source_ref: str, expected_etag: str | None = None) -> dict:
    """Use the existing source reader, with version/ETag pins and no hash gate.

    Input: validated retained locator. Output: original-reader descriptor or a
    precise missing/unavailable state. HEAD only; actual bytes stream on viewing.
    """
    try:
        root, key = locate(source_ref, store.SOURCE_ROOTS)
    except ValueError:
        return {"status": "unresolved", "detail": "The retained location is not a configured source object"}
    try:
        head = store.head_source_object(root.root_id, key)
        request = SourceInspectionRequest(root_id=root.root_id, key=key, source_ref=source_ref,
            expected_byte_length=int(head["ContentLength"]), expected_etag=expected_etag or head["ETag"],
            expected_provider_version_id=head.get("VersionId") if head.get("VersionId") not in (None, "null") else None)
        data = preview_source(request, mode="LIVE").model_dump(mode="json")
        return {"status": "available", "descriptor": data,
                "version_basis": "Current original HEAD pinned for this read; not a comparison with the historical ingestion bytes."}
    except (KeyError, TypeError, ValueError):
        return {"status": "unavailable", "detail": "The source provider returned incomplete object metadata"}
    except SourceInspectionError as error:
        return {"status": "changed" if error.status_code == 409 else "unavailable", "detail": error.detail}
    except RuntimeError as error:
        cause = error.__cause__
        code = getattr(cause, "response", {}).get("Error", {}).get("Code")
        return {"status": "missing" if code in {"404", "NoSuchKey", "NotFound"} else "unavailable",
                "detail": "The referenced original is missing" if code in {"404", "NoSuchKey", "NotFound"} else "The source provider could not confirm this file"}


async def preview_file(source_id: str, source_ref: str, etag: str | None) -> dict:
    """Open a file only within the selected original-file unit.

    Inputs: import and listed locator/ETag. Output: existing reader descriptor.
    Read-only; no caller-selected bucket or arbitrary external media fetch.
    """
    context = await file_scope(source_id)
    directory = context["directory"]
    if not (source_ref.startswith(directory.rstrip("/") + "/") if directory else source_ref == context["selected"]["export_key"]):
        raise imported.ImportedError("This file does not belong to the selected unit", 422)
    return await asyncio.to_thread(preview_locator, source_ref, etag)
