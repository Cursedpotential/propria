"""Semantica worker and downstream projection wiring (design/local).

Placement decision (BOARD 2026-07-01, ADR ~0035), REVISED per ADR-0036
(accepted 2026-07-29) and ADR-0040 / HANDOFF-2026-07-27:

ADR-0043 is authoritative: the Semantica WORKER accepts immutable normalized
batches and emits candidates only. It receives no store credentials. The
helpers below describe later approved projection; they are not passed to
``server.analysis.semantica_worker``.

  * Vector projection → none here. The former vector store is dead (owner
    2026-11-24; see docs/DEAD-PIVOTED.md); vectors live in SurrealDB.
  * Graph projection → none here. Neo4j and Graphiti are dead (owner
    2026-11-09; see docs/DEAD-PIVOTED.md); the graph store config was removed
    2026-11-29.
  * Seed-first    → before Semantica extracts, we SEED it from Postgres: the
    behavioral ontology (reference.behavior_category / detection_pattern) and any
    resolved registry.entity rows. Semantica extends the seeded ontology rather
    than inventing a parallel one.

NET-NEW VALUE Semantica adds (why wire it at all): cross-source CONFLICT
detection, dedup, and decision-provenance over the evidence — lanes the current
custody->parse->normalize path does not cover.

This module builds config DICTS only. It performs NO writes and bakes NO
secrets. Worker deployment and all projection activation remain approval-gated.

> Byline: Claude Code · Fable 5 · 2026-07-29 — ADR-0036/0040 rewrite: vector
> lane (4096-d) and isolated evidence/memory databases. Its original
> direct-writer assignment is superseded by ADR-0043 and the correction below.
> Byline: Codex · GPT-5 · 2026-08-16 — ADR-0043 correction: worker is
> credential-free and candidate-only; graph/vector configs are projector-only.
> Byline: Claude Code · Opus 5.5 · 2026-11-25 — the vector projector config and its key name removed (that store
> is dead, owner 2026-11-24).
> Byline: Claude Code · Sonnet 5.5 · 2026-11-29 — Neo4j graph projector config removed (Neo4j dead, TASK-260).
"""

from __future__ import annotations

from typing import Any


def seed_config() -> dict[str, Any]:
    """Seed-first: Postgres ontology/entities feed Semantica before extraction."""
    return {
        "seed_from": "postgres",
        "ontology_tables": [
            "reference.behavior_category",  # 153 categories (polarity/severity/mcl)
            "reference.detection_pattern",  # 512 patterns
            "reference.pattern_lexicon",  # 51 terms (sealed stay REDACTED until out-of-band loader)
        ],
        "entity_tables": ["registry.entity", "registry.entity_alias"],
        "seal_policy": "skip_sealed_lexicon",  # never pull REDACTED placeholders into the graph
        "extend_not_replace": True,
    }


def worker_wiring() -> dict[str, Any]:
    """Credential-free governed extraction worker contract (ADR-0043)."""
    return {
        "adr": "0043 (governed extraction worker)",
        "mode": "candidate_only",
        "input": "immutable_normalized_batch",
        "runtime": "server.analysis.semantica_worker.SemanticaPatternWorker",
        "candidate_tables": [
            "working.candidate_entity",
            "working.candidate_fact",
            "working.candidate_event",
        ],
        "store_credentials": [],
        "forbidden_writes": ["evidence.*", "surrealdb"],
        "fabricated_adjacency": False,
        "deploy": "APPROVALS-gated; fixture/in-process adapter only",
    }


def projection_wiring() -> dict[str, Any]:
    """Later approved projectors; not imported or passed to the worker."""
    return {
        "adr": "0043 (approval first)",
        "mode": "approved_candidate_projection",
        "seed": seed_config(),
        "deploy": "APPROVALS-gated; worker cannot load this config",
    }


def full_wiring() -> dict[str, Any]:
    """Back-compatible name now resolving to the safe worker contract."""
    return worker_wiring()


def secrets_referenced() -> list[str]:
    """The worker contract references no secret or credential."""
    return []


if __name__ == "__main__":  # pragma: no cover
    import json

    print(json.dumps(full_wiring(), indent=2))
