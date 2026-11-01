"""Bounded graph inspection through the EXISTING pinned Neo4j adapter.

Graph vocabulary comes from the 37-family source-defined catalog;
it must not be used to invent unsupported relationships.
Use server.analysis.retained_graph.RetainedGraph (v3) with
a resolver-verified ResultPin, LaneMapping and projection ID.
No raw Cypher, inferred person edges, Surreal promotion or second store.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

ALLOWED_FAMILIES = frozenset({
    "people", "places", "organizations", "events", "statements", "relationships"
})


class GraphSelectionError(ValueError):
    """A selected graph generation or requested candidate is not valid."""


def browse_retained_graph(
    graph: Any, pin: Any, projection_id: str, *,
    after: str = "", limit: int = 25, family: str | None = None,
) -> dict[str, Any]:
    """Use the proven v3 exact-pin, exact-lane Neo4j page path.

    The graph must be an already-scoped RetainedGraph; the pin must have been
    authorized by the owning Workbench collection registry.
    """
    if not projection_id or len(projection_id) > 128 or (
        family is not None and family not in ALLOWED_FAMILIES
    ):
        raise GraphSelectionError("Explicit retained projection and supported family are required")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise GraphSelectionError("Graph page size must be between 1 and 50")
    if not isinstance(after, str) or len(after) > 300:
        raise GraphSelectionError("Graph cursor is invalid")
    page = graph.page(pin, projection_id, after=after, limit=limit, family=family)
    if not isinstance(page, Mapping) or not isinstance(page.get("items"), list):
        raise GraphSelectionError("Graph returned an invalid retained page")
    items = []
    for row in page["items"]:
        if not isinstance(row, Mapping):
            raise GraphSelectionError("Graph row is malformed")
        # Retain the original reified candidate: a relationship is not
        # established as a factual person-to-person edge by extraction.
        items.append({
            "candidate_id": row["id"],
            "family": row["family"],
            "status": row["status"],
            "reason": row.get("reason", ""),
            "locator": row["locator"],
            "candidate": row["candidate"],
        })
    return {
        "store": "neo4j/dozerdb",
        "status": "read_only",
        "projection_id": projection_id,
        "lane": graph.mapping.lane,
        "items": items,
        "total": page["total"],
        "loaded": page["loaded"],
        "remaining": page["remaining"],
        "next": page.get("next"),
        "pin": page["pin"],
        "metadata": page["metadata"],
        "warning": "Graph candidates have not been adjudicated or sent to Surreal.",
    }


def inspect_retained_assertion(
    graph: Any, pin: Any, projection_id: str, candidate_id: str,
) -> dict[str, Any]:
    """Read one exact candidate and literal endpoint closure; do not expand neighbors."""
    if not projection_id or not candidate_id or len(candidate_id) > 128:
        raise GraphSelectionError("Exact projection and candidate IDs are required")
    detail = graph.inspect(pin, projection_id, candidate_id)
    if (not isinstance(detail, Mapping) or detail.get("projection_id") != projection_id
            or not isinstance(detail.get("endpoints"), list)):
        raise GraphSelectionError("Retained assertion readback does not match its selection")
    return {
        "store": "neo4j/dozerdb",
        "status": "read_only",
        "candidate": detail["candidate"],
        "endpoints": detail["endpoints"],
        "projection_id": detail["projection_id"],
        "lane": detail["lane"],
        "selection_state": detail["selection_state"],
    }
