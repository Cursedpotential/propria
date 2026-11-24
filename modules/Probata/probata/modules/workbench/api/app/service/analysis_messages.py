"""Read the published message projection with links to its selected raw occurrences."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from urllib.parse import urlencode

from app.repo.analysis_store import AnalysisStore, plain
from app.service.analysis_timeline import _rows

_PAGE = """
SELECT id, occurred_at, body, platform, kind,
    thread.selection.anchor AS source_anchor,
    thread.selection.decided_value.v AS selection,
    fn::sbr_label([sender]) AS sender,
    (SELECT record_sha256, kept_in FROM $parent.sms_records) AS sms_raw,
    (SELECT record_sha256, kept_in FROM $parent.mms_records) AS mms_raw,
    (SELECT package_id, occurrence_id, version_id, generation, context_ordinal, source_pos,
        b2_version_id, byte_start, byte_end, record_sha256
        FROM array::concat($parent.facebook_messenger_json_records ?? [],
                           $parent.facebook_messenger_html_records ?? [])) AS messenger_raw
FROM message
WHERE thread.selected = true AND thread.selection.verdict = 'select'
    AND (IF kind IN ['sms', 'mms'] {
        thread.selection.anchor.generation_key IN array::flatten(
            array::concat(sms_records.kept_in ?? [], mms_records.kept_in ?? [])
        ).generation_key
    } ELSE {
        array::len(array::concat(facebook_messenger_json_records ?? [], facebook_messenger_html_records ?? [])) > 0
    })
ORDER BY occurred_at ASC, id ASC LIMIT $limit START $offset;
"""


def original_record_url(
    ordinal: int, coordinates: Mapping[str, str], *, sha256: str | None = None,
) -> str:
    """Use the version-pinned original reader shared with the SBV Analysis copy."""
    pins = dict(coordinates)
    if sha256:
        pins["sha256"] = sha256
    return f"/api/context-reader/records/{ordinal}/original?{urlencode(pins)}"


def _phone_sources(row: Mapping) -> Iterator[dict]:
    anchor = row.get("source_anchor") or {}
    selection = row.get("selection") or {}
    pins = {
        "unit_id": anchor.get("package_id"),
        "occurrence_id": selection.get("occurrence_id"),
        "version_id": selection.get("version_id"),
        "generation_id": anchor.get("generation"),
    }
    if not all(pins.values()):
        return
    for raw in (row.get("sms_raw") or []) + (row.get("mms_raw") or []):
        for kept in raw.get("kept_in") or []:
            if any(kept.get(key) != anchor.get(key) for key in (
                "package_id", "generation", "generation_key", "b2_version_id",
            )):
                continue
            for occurrence in kept.get("occurrences") or []:
                ordinal = occurrence.get("context_ordinal")
                position = occurrence.get("source_pos")
                if type(ordinal) is int and position == f"element:{ordinal}" and raw.get("record_sha256"):
                    yield {
                        "url": original_record_url(ordinal, pins, sha256=raw["record_sha256"]),
                        "position": position,
                        "byte_start": None,
                        "byte_end": None,
                    }


def _messenger_sources(row: Mapping) -> Iterator[dict]:
    anchor = row.get("source_anchor") or {}
    selection = row.get("selection") or {}
    selected = {
        (source["occurrence_id"], source["version_id"], source["generation_id"], source["b2_version"])
        for source in selection.get("sources") or []
    }
    for raw in row.get("messenger_raw") or []:
        occurrence, version, generation, provider = (
            raw.get(key) for key in ("occurrence_id", "version_id", "generation", "b2_version_id")
        )
        if (
            not anchor.get("package_id")
            or raw.get("package_id") != anchor["package_id"]
            or (occurrence, version, generation, provider) not in selected
        ):
            continue
        yield {
            "url": original_record_url(raw["context_ordinal"], {
                "unit_id": anchor["package_id"], "occurrence_id": occurrence,
                "version_id": version, "generation_id": generation,
            }),
            "position": raw["source_pos"],
            "byte_start": raw["byte_start"],
            "byte_end": raw["byte_end"],
        }


async def read_messages(store: AnalysisStore, limit: int, offset: int) -> dict:
    rows = _rows(plain(await store.query(_PAGE, {"limit": limit + 1, "offset": offset})))
    items = []
    for row in rows[:limit]:
        phone = row["kind"] in {"sms", "mms"}
        sources = list(_phone_sources(row) if phone else _messenger_sources(row))
        if sources:
            items.append({
                "id": row["id"],
                "occurred_at": row.get("occurred_at"),
                "sender": row["sender"],
                "body": row.get("body"),
                "medium": row["kind"] if phone else row["platform"],
                "sources": sources,
            })
    return {"items": items, "next_offset": offset + limit if len(rows) > limit else None}
