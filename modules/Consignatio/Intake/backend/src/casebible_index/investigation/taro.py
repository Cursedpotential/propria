"""Taro-style, source-pinned investigation of ACTUAL retained Surreal context.

Adapted design: j-d0g/taro commit 5dbe31de0419aae2692bc4a447fde9b7b45a607c
(taro-api/src/tools/fs_tools.py, MIT; complete license in investigation/licenses).

This deliberately does not fabricate entities, graph edges, temporal claims,
knowledge assertions, or evidence. Graph candidate edges belong to the
existing server.analysis.retained_graph Neo4j projection, not to this reader.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

MAX_SCAN = 500
MAX_RESULTS = 50
EXCERPT_CHARS = 650


class InvestigationInvalid(ValueError):
    """Unbound scope or invalid bounded request; not a database outage."""


def _value(value: Any) -> dict[str, Any]:
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else dict(value)


def _pin(source: Any, generation: Any) -> dict[str, Any]:
    s, g = _value(source), _value(generation)
    return {
        "source": {k: s.get(k) for k in (
            "matter_id", "unit_id", "occurrence_id", "version_id",
            "provider_version_id", "source_ref", "source_kind", "attribution"
        )},
        "generation": {k: g.get(k) for k in (
            "generation_id", "parser_id", "parser_version"
        )},
    }


def _record(record: Mapping[str, Any], scope: Mapping[str, str]) -> dict[str, Any]:
    return {
        "native_id": record["native_id"],
        "ordinal": record["ordinal"],
        "kind": record["kind"],
        "role": record.get("role"),
        "content": record.get("content"),
        "occurred_at": record.get("occurred_at"),
        "known_at": record.get("known_at"),
        "raw_time": record.get("raw_time"),
        "locator": record["locator"],
        "parent_native_ids": list(record.get("parent_native_ids") or []),
        "branch_id": record.get("branch_id"),
        "source_pin": dict(scope),
    }


async def inspect_generation(
    store: Any, matter_id: str, occurrence_id: str,
    version_id: str, generation_id: str, *,
    query: str | None = None, after_ordinal: int = -1,
    scan_limit: int = 250, limit: int = 25,
) -> dict[str, Any]:
    """Inspect an exact Surreal generation, preserving source locators and pagination.

    Text query is a *literal local filter* over stored record content, NOT a
    keyword index or semantic inference. Every returned item is backed by an
    exact immutable source/version/generation. Cursor scans are bounded;
    no-hit is distinguished from incomplete scan and source absence.
    """
    if (not all(isinstance(x, str) and x.strip() for x in (
            matter_id, occurrence_id, version_id, generation_id))
            or len(max((matter_id, occurrence_id, version_id, generation_id), key=len)) > 512):
        raise InvestigationInvalid("An exact matter, occurrence, source version and generation are required")
    if type(after_ordinal) is not int or after_ordinal < -1:
        raise InvestigationInvalid("after_ordinal must be -1 or a stored ordinal")
    if (type(scan_limit) is not int or not 1 <= scan_limit <= MAX_SCAN
            or type(limit) is not int or not 1 <= limit <= MAX_RESULTS):
        raise InvestigationInvalid("scan_limit or limit outside bounded range")
    if query is not None and (not isinstance(query, str) or not query.strip() or len(query) > 500):
        raise InvestigationInvalid("Nonempty search text of at most 500 characters required")
    source = await store.get_source(matter_id, occurrence_id, version_id)
    if source is None:
        return {"status": "source_missing", "items": [], "searched_count": 0,
                "next_after_ordinal": None}
    generation = await store.get_generation(matter_id, occurrence_id, version_id, generation_id)
    if generation is None:
        return {"status": "generation_missing", "pin": {"source": _value(source)},
                "items": [], "searched_count": 0, "next_after_ordinal": None}
    pin = _pin(source, generation)
    # Fetch one bounded window in exact source order. Filter locally, explicitly.
    page = await store.list_records(
        matter_id, occurrence_id, version_id, generation_id,
        after_ordinal=after_ordinal, limit=scan_limit,
    )
    records = page["items"]
    q = query.casefold() if query else None
    matched = [
        _record(record, pin["source"] | pin["generation"])
        for record in records
        if q is None or q in (record.get("content") or "").casefold()
    ]
    limited = matched[:limit]
    for record in limited:
        content = record.get("content")
        if isinstance(content, str) and len(content) > EXCERPT_CHARS:
            record["content"] = content[:EXCERPT_CHARS]
            record["content_truncated"] = True
    # Cursor always consumes the scanned window, not just matching items.
    # With more matches inside the window, use the exact last returned
    # ordinal so the next request cannot drop matches.
    more_in_page = len(matched) > len(limited)
    cursor = (limited[-1]["ordinal"] if more_in_page and limited else
              page.get("next_after_ordinal"))
    return {
        "status": "ok", "pin": pin,
        "operation": "literal_find" if q is not None else "source_ls",
        "items": limited, "searched_count": len(records),
        "matched_in_scan": len(matched), "returned_count": len(limited),
        "bounded_scan": True,
        "next_after_ordinal": cursor,
        "more_in_scanned_window": more_in_page,
        "complete_generation": cursor is None and not more_in_page,
        "graph_status": "No graph edges inferred; retained graph uses its separate, pinned Neo4j projection",
    }


def explicit_assertions(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expose only typed assertion candidates that already exist in native data.

    A message mentioning a person is not automatically an identity or relationship
    assertion. Unrecognized stored records remain source content, not claims.
    """
    out = []
    for record in records:
        if record.get("kind") not in {"ctx_statement", "ctx_relationship_assertion"}:
            continue
        native = record.get("native")
        if not isinstance(native, Mapping):
            continue
        claim = native.get("assertion")
        if not isinstance(claim, Mapping) or not isinstance(claim.get("source_spans"), list):
            continue
        out.append({"record": record["native_id"], "kind": record["kind"],
                    "claim": dict(claim), "locator": record["locator"],
                    "status": "unreviewed_candidate"})
    return out
