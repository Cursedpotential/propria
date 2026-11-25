"""Adapt existing Intake read results without network, indexing or guessed identities.

Inputs are existing API result objects; outputs are bounded ReadHit objects with supplied citations.
Use with injected read legs; these adapters neither query a store nor confer evidence authority.
Byline: Codex · GPT-6.1-Sol · 2026-10-06.
"""

from __future__ import annotations

import math
from typing import Any, Literal

from server.core.retrieval_contracts import Citation, ReadHit


def intake_hits(
    payload: dict[str, Any],
    *,
    mode: Literal["keyword", "hybrid", "vector"] = "keyword",
) -> list[ReadHit]:
    """Convert /filesystem/search results to cited hits without I/O; preserve IDs and available vault locators.

    Inputs are the existing response and actual mode; output is ReadHit, with negative distance for pure vector.
    Missing required fields fail the leg rather than inventing a source/version/hash mapping.
    """
    return [
        ReadHit(
            text=row["text"],
            score=ranking_score(row, mode),
            citation=Citation(
                collection=payload["collection"],
                object_id=row["object_id"],
                source_id=row["source_id"],
                document_id=row["document_id"],
                chunk_id=row["chunk_id"],
                vector_name=payload.get("target_vector"),
                locator={key: row[key] for key in ("source_path", "vault_key", "resolution") if row.get(key)},
            ),
        )
        for row in payload["hits"]
    ]


def ranking_score(additional: dict[str, Any], mode: Literal["keyword", "hybrid", "vector"]) -> float:
    """Adapt provider score/distance to a finite descending-order score without inventing a ranking algorithm.

    Inputs are the upstream result's score/distance metadata and actual query mode; output is score or negative distance.
    Pure vector requires distance. Pick this before library RRF; no normalization, fallback or I/O occurs.
    """
    score = -float(additional["distance"]) if mode == "vector" else float(additional["score"])
    if not math.isfinite(score):
        raise ValueError("nonfinite upstream ranking metadata")
    return score
