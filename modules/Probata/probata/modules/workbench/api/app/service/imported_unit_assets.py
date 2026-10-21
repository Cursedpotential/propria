"""Attach source-linked media to imported messages and the unit-wide gallery.

Inputs: authoritative unit/record coordinates. Outputs: retained references and
existing original-reader descriptors. Reads only; no extraction, hashing or copying.
Byline: ChatGPT, 2026-10-18.
"""
from __future__ import annotations

import asyncio
import base64
import json
from uuid import UUID

from app.repo import imported_unit_assets_pg as pg
from app.service import imported, imported_units
from app.service.imported_unit_files import preview_locator
from app.types.unit_assets import descriptors, opaque


def _with_links(source_id: str, row: dict) -> list[dict]:
    """Bind each retained occurrence to a scoped preview read, not an arbitrary URL.

    Input: exact normalized/raw row. Output: attachment descriptors. Pure.
    """
    return [dict(item, preview_href=f"/api/imported/sources/{source_id}/unit/records/{row['id']}/attachments/{item['id']}")
            for item in descriptors(row)]


async def attach_to_page(source_id: str, result: dict) -> dict:
    """Add lineage-backed attachment descriptors to one existing message page.

    Inputs: scoped message result. Output: same records plus actual attachment
    references. One bounded PG read; media failures never hide readable messages.
    """
    messages = result.get("items", [])
    if not messages:
        return result
    try:
        rows = await asyncio.to_thread(pg.records, imported.live_matter(), [item["id"] for item in messages])
        indexed = {row["id"]: row for row in rows}
        for item in messages:
            row = indexed.get(item["id"])
            if row is not None and row["generation_id"] != (item.get("attribution") or {}).get("generation_id"):
                raise imported.ImportedError("Media references did not match the displayed record generation", 502)
            item["attachment_items"] = _with_links(source_id, row) if row else []
            item["attachment_read_status"] = "available" if row else "no_lineage_readback"
            item["attachments"] = max(item.get("attachments", 0), len(item["attachment_items"]))
    except imported.ImportedError:
        for item in messages:
            item["attachment_items"] = []
            item["attachment_read_status"] = "unavailable"
    return result


async def gallery(source_id: str, thread_id: str | None, member_id: str | None,
                  cursor: str | None, limit: int) -> dict:
    """Read media references across the whole selected unit, not the visible page.

    Inputs: source, optional member/thread, cursor. Output: gallery occurrences and
    explicit coverage. SELECT only; unknown or failed media stay inspectable.
    """
    scope = await imported_units.resolve(source_id, thread_id)
    keys = {item["export_key"] for item in scope["members"] if member_id is None or item["id"] == member_id}
    if not keys:
        raise imported.ImportedError("This member is outside the selected unit", 422)
    generations = sorted({row["generation_id"] for row in scope["inventory"] if row["generation_id"]
                          and row["export_key"] in keys and (scope["conversation"] is None or row["conv"] == scope["conversation"])})
    identity = [source_id, scope["generation_signature"], thread_id, member_id]
    after = None
    if cursor:
        try:
            bound, value = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
            if bound != identity:
                raise imported.ImportedError("The media selection changed; refresh this gallery", 409)
            after = str(UUID(value))
        except (ValueError, TypeError, UnicodeError, AttributeError):
            raise imported.ImportedError("Invalid media cursor", 422) from None
    rows = await asyncio.to_thread(pg.page, imported.live_matter(), generations, after, limit) if generations else []
    more, rows = len(rows) > limit, rows[:limit]
    if any(row["generation_id"] not in generations for row in rows):
        raise imported.ImportedError("The media query returned an unrelated generation", 502)
    return {"items": [item for row in rows for item in _with_links(source_id, row)],
            "next_cursor": opaque([identity, rows[-1]["id"]]) if more and rows else None,
            "read_at": scope["read_at"], "generation_signature": scope["generation_signature"],
            "coverage": "Retained normalization-to-raw attachment references across the selected generations. Missing lineage and unimported message references are not counted as absent files."}


async def preview(source_id: str, record_id: str, attachment_id: str) -> dict:
    """Resolve one retained attachment through its actual source message.

    Inputs: unit, normalized record UUID and raw attachment identity. Output:
    version-pinned original reader or unresolved state. HEAD only, never remaps.
    """
    record = await imported_units.get_record(source_id, record_id)
    rows = await asyncio.to_thread(pg.records, imported.live_matter(), [record_id])
    row = next((item for item in rows if item["id"] == record_id and item["generation_id"] == record["generation_id"]), None)
    item = next((item for item in descriptors(row or {}) if item["id"] == attachment_id), None)
    if item is None:
        raise imported.ImportedError("This attachment is not retained for the selected record", 404)
    if not item["source_ref"]:
        return {"status": "unresolved", "detail": "The native attachment has no resolvable original-file locator", "attachment": item}
    return dict(await asyncio.to_thread(preview_locator, item["source_ref"]), attachment=item)
