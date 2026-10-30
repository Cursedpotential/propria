"""Adapt INITE Brain's fact-centric retrieval without a model or a second service.

Adapted from inite-ai/inite-brain-service, commit
5ee96b159f31d3830187c4e784bc5acbe763ba17,
src/search/internals/fact-centric.ts and where-builder.ts.
SPDX-License-Identifier: AGPL-3.0-or-later
Inputs are stored assertions, not generated claims. Original source references,
qualifications, validity, recorded times and review states pass through unchanged.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any


def select_fact_centric(
    buckets: Sequence[Mapping[str, Any]], budget: int = 40,
    *, priority: Sequence[str] = (), limit: int = 20,
) -> list[dict[str, Any]]:
    """Select globally ranked facts while preserving the upstream entity priority.

    Inputs: entityId/facts buckets whose fact rows carry actual retrieval scores.
    Output: selected buckets with original fact payloads and provenance intact.
    Effects: none; use after retrieval, without letting early entity limits hide facts.
    """
    if not 1 <= budget <= 200 or not 1 <= limit <= 100:
        raise ValueError("Invalid fact retrieval size")
    flat = [(bucket, fact) for bucket in buckets for fact in bucket.get("facts", ())]
    flat.sort(key=lambda item: float(item[1].get("score", 0)), reverse=True)
    rebuilt: dict[str, dict[str, Any]] = {}
    best: dict[str, float] = {}
    for bucket, fact in flat[:budget]:
        key = str(bucket["entityId"])
        if key not in rebuilt:
            rebuilt[key] = {**bucket, "facts": []}
            best[key] = float(fact.get("score", 0))
        rebuilt[key]["facts"].append(dict(fact))
    rank = {key: position for position, key in enumerate(priority)}
    keys = sorted(rebuilt, key=lambda key: (rank.get(key, float("inf")), -best[key]))
    return [rebuilt[key] for key in keys[:limit]]


def visible_at(fact: Mapping[str, Any], *, known_at: datetime | None = None,
               valid_at: datetime | None = None, include_retracted: bool = False) -> bool:
    """Apply Brain's recorded/valid interval closure to exact stored assertion times.

    Inputs: Brain temporal fields and optional explicit query instants. Output: visibility.
    Effects: none; unknown bounds remain unknown and relative dates are never invented.
    """
    def instant(value: Any) -> datetime | None:
        if value is None:
            return None
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("Knowledge timestamps must include a timezone")
        return parsed

    if known_at is not None:
        at = instant(known_at)
        recorded = instant(fact.get("recordedAt"))
        retracted = instant(fact.get("retractedAt"))
        if recorded is None or recorded > at or (retracted is not None and retracted <= at):
            return False
    elif not include_retracted and fact.get("retractedAt") is not None:
        return False
    if valid_at is not None:
        at = instant(valid_at)
        start, end = instant(fact.get("validFrom")), instant(fact.get("validTo"))
        if (start is not None and start > at) or (end is not None and end <= at):
            return False
    return True


def competing_assertions(facts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Return explicitly contested stored facts with every alternative and source retained.

    Inputs: source-linked Brain assertion rows. Output: entity/predicate/qualifier groups.
    Effects: none; differing text alone never establishes a contradiction or changes truth.
    """
    import json
    groups: dict[str, list[dict[str, Any]]] = {}
    for fact in facts:
        key = json.dumps([str(fact.get("entityId", "")), fact.get("predicate"),
                          fact.get("qualifiers")], sort_keys=True, default=str)
        groups.setdefault(key, []).append(dict(fact))
    return [{"assertions": group, "status": "competing", "resolved": False}
            for group in groups.values() if any(row.get("status") == "competing" for row in group)]
