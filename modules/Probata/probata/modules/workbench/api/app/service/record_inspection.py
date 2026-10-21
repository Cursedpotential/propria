"""Inspect raw-to-normalized lineage and neighboring messages for a selected record.

Inputs: existing source/record coordinates. Outputs: source-linked readbacks.
Reads only; neither raw-record equality nor a context window validates ingestion.
Byline: ChatGPT, 2026-10-18.
"""
import asyncio
import hashlib
import json
from datetime import datetime, timezone

from app.repo import record_inspection_pg as pg
from app.service import imported, imported_units, imported_unit_assets


def _now() -> str:
    """Timestamp this read, not the source event; no external effects."""
    return datetime.now(timezone.utc).isoformat()


async def lineage(source_id: str, record_id: str, *, generation_id: str | None,
                  after_id: str | None, limit: int) -> dict:
    """Read paged raw parents of one authorized current or historical PG record.

    Inputs: source/record IDs, optional generation pin and lineage cursor. Output:
    stored raw parents and full normalized payload, without claiming source-byte proof.
    SELECT only; a failure is not converted to an empty successful comparison.
    """
    record = await imported_units.get_record(source_id, record_id)
    generation = record["generation_id"]
    if generation_id is not None and generation_id != generation:
        raise imported.ImportedError("The record generation changed; reopen its comparison", 409)
    rows = await asyncio.to_thread(pg.lineage_page, imported.live_matter(), record_id,
                                  generation, after_id, limit)
    if any(row["normalized_record_id"] != record_id or
           row["normalized_generation_id"] != generation for row in rows):
        raise imported.ImportedError("Raw lineage did not match the selected record generation", 502)
    more, page = len(rows) > limit, rows[:limit]
    return {"record": record, "items": page,
            "total_links": rows[0]["total_links"] if rows else (0 if not after_id else None),
            "next_cursor": page[-1]["lineage_id"] if more and page else None,
            "read_at": _now(), "original_bytes_verified": False,
            "basis": "Retained parser fields and recorded normalization lineage; original object bytes were not reread.",
            "comparison_status": "available" if page else ("end_of_lineage" if after_id else "no_retained_lineage")}


async def context(source_id: str, record_id: str, *, pivot_id: str | None,
                  revision: str | None, radius: int) -> dict:
    """Read and page surrounding messages without resetting the main workspace.

    Inputs: selected record, optional neighboring pivot and returned revision pin.
    Output: source-aware SBV rows and independent current/historical context scope.
    SELECT only. Historical context never mixes the old generation with current parts.
    """
    scope = await imported_units.resolve(source_id)
    record = await imported_units.get_record(source_id, record_id)
    if record["record_type"] != "message":
        raise imported.ImportedError("This record is not a normalized message", 422)
    current = {row["generation_id"] for row in scope["inventory"] if row["generation_id"]}
    historical = record["generation_id"] not in current
    generations = sorted([record["generation_id"]] if historical else current)
    whole_unit = scope["membership_basis"] == "registered_facebook_folder" and not historical
    fingerprint = hashlib.sha256(json.dumps([source_id, record_id, generations, whole_unit]).encode()).hexdigest()
    if revision is not None and revision != fingerprint:
        raise imported.ImportedError("The context generation set changed; reopen the selected record", 409)
    rows = await asyncio.to_thread(pg.context_window, imported.live_matter(), generations,
                                   record_id, pivot_id or record_id, whole_unit, radius)
    if not rows:
        raise imported.ImportedError("The requested message is outside this context window's generation or conversation", 404)
    sources = {member["export_key"]: member for member in scope["members"]}
    if any(row["generation_id"] not in generations or row["export_key"] not in sources for row in rows):
        raise imported.ImportedError("The context read crossed its source or generation scope", 502)
    people = await asyncio.to_thread(imported._people)
    items = []
    for row in rows:
        source = sources[row["export_key"]]
        item = imported._message(row, people, source["owner"])
        if row["projection_kind"] == "mixed":
            item["party"] = None
        item["projection_kind"] = row["projection_kind"]
        item["source"] = {"id": source["id"], "file_name": source["file_name"],
                          "source_key": row["source_key"], "export_key": row["export_key"],
                          "thread_id": imported.encode_id(row["export_key"], row["conv"])}
        items.append(item)
    result = {"items": items, "record_id": record_id, "pivot_id": pivot_id or record_id,
              "revision": fingerprint, "read_at": _now(),
              "scope": "historical_generation" if historical else ("current_unit" if whole_unit else "current_conversation"),
              "generation_ids": generations, "first_position": rows[0]["position"],
              "last_position": rows[-1]["position"], "total_records": rows[0]["total_records"],
              "previous_pivot": rows[0]["id"] if rows[0]["position"] > 1 else None,
              "next_pivot": rows[-1]["id"] if rows[-1]["position"] < rows[-1]["total_records"] else None}
    return await imported_unit_assets.attach_to_page(source_id, result)
