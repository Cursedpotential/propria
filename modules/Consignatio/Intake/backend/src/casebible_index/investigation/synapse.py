"""Project source-pinned graph inspection using Synapse's bounded graph mechanics.

Adapted from jawciu/synapse e0be1ca519c48cb294e6f62a4c11b69244d1c280,
reflect/graph_store.py (co-occurrence, connectivity and source drilldown).
Inputs: existing normalized context. Outputs: immutable attributed graph snapshots.
Effects: explicit SurrealFS publication only; choose without therapeutic inference.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter

from ..context.store import ContextConflict, ContextStoreError

VERSION = "synapse-context-graph/v1"
MAX_RECORDS = 500
MAX_BYTES = 2 * 1024 * 1024


def canonical(value: object) -> str:
    """Encode deterministic bounded JSON; return text without I/O for retry comparison."""
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def operation_key(request: dict) -> str:
    """Identify an exact scoped graph request; return a digest without creating identities.

    Inputs: authenticated subject and existing source/parser selection. Outputs: key.
    Effects: none; choose for retry reuse, never source or case identity.
    """
    fields = ("subject", "matter_id", "unit_id", "occurrence_id", "version_id", "generation_id")
    values = [request.get(k) for k in fields]
    if any(not isinstance(v, str) or not v.strip() or len(v) > 512 for v in values):
        raise ValueError("Exact authenticated subject and source/generation selection required")
    return hashlib.sha256(canonical([VERSION, *values]).encode()).hexdigest()


async def build_snapshot(store, request: dict) -> dict:
    """Build bounded inspection from one stored generation and explicit assertions.

    Inputs: scoped repository and exact selection. Outputs: graph with native citations.
    Effects: repository reads only; choose before publication, with no model inference.
    """
    operation_key(request)
    args = [request[k] for k in ("matter_id", "occurrence_id", "version_id")]
    source = await store.get_source(*args)
    generation = await store.get_generation(*args, request["generation_id"])
    if source is None or generation is None or source.unit_id != request["unit_id"]:
        raise ValueError("Selected source/unit/generation is unavailable")
    page = await store.list_records(*args, request["generation_id"], limit=MAX_RECORDS)
    if page["next_after_ordinal"] is not None:
        raise ValueError(
            "Generation exceeds bounded graph window; select a smaller processing unit"
        )
    records = page["items"]
    if len(canonical(records).encode()) > MAX_BYTES:
        raise ValueError("Graph source window exceeds byte bound")
    pin = {
        "source": source.model_dump(mode="json"),
        "generation": generation.model_dump(mode="json"),
    }
    nodes, assertions, unsupported = [], [], []
    for row in records:
        citation = {
            "native_id": row["native_id"],
            "ordinal": row["ordinal"],
            "locator": row["locator"],
        }
        nodes.append(
            {
                "id": row["native_id"],
                "kind": row["kind"],
                "role": row.get("role"),
                "citation": citation,
                "occurred_at": row.get("occurred_at"),
                "known_at": row.get("known_at"),
                "raw_time": row.get("raw_time"),
            }
        )
        if row["kind"] not in {"ctx_statement", "ctx_relationship_assertion"}:
            continue
        claim = row.get("native", {}).get("assertion")
        if not isinstance(claim, dict):
            unsupported.append({"citation": citation, "reason": "missing explicit assertion"})
            continue
        quote = claim.get("support_quote")
        if not isinstance(quote, str) or not quote or quote not in (row.get("content") or ""):
            unsupported.append({"citation": citation, "reason": "exact support quote unavailable"})
            continue
        assertions.append(
            {
                "id": row["native_id"],
                "kind": row["kind"],
                "claim": claim,
                "citation": citation,
                "status": "unreviewed_candidate",
            }
        )
    # Co-occurrence is counted once per source record, never asserted as causality.
    pairs = Counter()
    degree = Counter()
    edges = []
    ids = {n["id"] for n in nodes}
    for row in records:
        for parent in sorted(set(row.get("parent_native_ids") or [])):
            if parent in ids:
                edges.append(
                    {
                        "kind": "native_parent",
                        "source": parent,
                        "target": row["native_id"],
                        "asserted_fact": False,
                    }
                )
                degree[parent] += 1
                degree[row["native_id"]] += 1
        names = sorted(
            set(
                x
                for x in row.get("native", {}).get("explicit_entity_refs", [])
                if isinstance(x, str) and x
            )
        )
        if len(names) > 30:
            raise ValueError("Explicit entity references exceed per-record bound")
        for i, name in enumerate(names):
            for other in names[i + 1 :]:
                pairs[(name, other)] += 1
    return {
        "contract": VERSION,
        "operation_key": operation_key(request),
        "pin": pin,
        "nodes": nodes,
        "edges": edges,
        "assertions": assertions,
        "unsupported": unsupported,
        "co_occurrences": [
            {"a": a, "b": b, "source_record_count": count}
            for (a, b), count in sorted(pairs.items())
        ],
        "connectivity": [{"id": key, "degree": count} for key, count in degree.most_common()],
        "coverage": {
            "source_records": len(records),
            "complete_generation": True,
            "relationship_inference": False,
            "model_extraction": "not_run",
            "predicate_catalog": "37 families / 432 unique; mapping not implied",
        },
    }


def snapshot_path(binding, request: dict) -> str:
    """Return an actor-private immutable derived locator; no I/O or caller path selection."""
    return f"/home/{binding.actor}/synapse/{operation_key(request)}.json"


async def publish_snapshot(fs, binding, request: dict, snapshot: dict) -> dict:
    """Add one actual derivative payload through SurrealFS and read it back.

    Inputs: bound filesystem, exact request, computed snapshot. Outputs: compact receipt.
    Effects: add-only filesystem write; caller holds existing shared workspace lock.
    Choose for publication, never silently repair a read.
    """
    from ..projections.surrealfs_units import _mkdir_tree

    path = snapshot_path(binding, request)
    text = canonical(snapshot)
    if len(text.encode()) > MAX_BYTES:
        raise ValueError("Derived graph exceeds byte bound")
    if await fs.exists(path):
        if await fs.read_text(path) != text:
            raise ContextConflict("Existing graph generation has different content")
    else:
        await _mkdir_tree(fs, path.rsplit("/", 1)[0])
        await fs.write_text(path, text)
    if await fs.read_text(path) != text:
        raise ContextStoreError("Graph payload readback differs")
    return receipt(path, snapshot, text)


def receipt(path: str, snapshot: dict, text: str) -> dict:
    """Describe actual payload readback with bounded references/counts and no source bodies."""
    return {
        "status": "verified",
        "path": path,
        "operation_key": snapshot["operation_key"],
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "node_count": len(snapshot["nodes"]),
        "assertion_count": len(snapshot["assertions"]),
    }


async def read_snapshot(fs, binding, request: dict) -> tuple[dict, dict]:
    """Read an existing actor/source-scoped payload; return it and a digest receipt.

    Inputs: trusted binding and exact selection. Outputs: persisted graph and receipt.
    Effects: reads only; choose for cold reopen and independent verification.
    """
    path = snapshot_path(binding, request)
    if not await fs.exists(path):
        raise ValueError("Graph snapshot is not published")
    text = await fs.read_text(path)
    if len(text.encode()) > MAX_BYTES:
        raise ValueError("Persisted graph exceeds byte bound")
    snapshot = json.loads(text)
    if (
        snapshot.get("operation_key") != operation_key(request)
        or snapshot.get("contract") != VERSION
    ):
        raise ContextConflict("Persisted graph selection differs")
    return snapshot, receipt(path, snapshot, text)


def rank_vectors(query: list[float], candidates: list[dict], limit: int = 10) -> list[dict]:
    """Rank an already scope-filtered embedding batch by cosine distance.

    Inputs: one query vector and bounded source-pinned candidate vectors. Outputs: scores.
    Effects: none; choose after repository authorization, never as an unscoped fallback.
    """
    if not query or not 1 <= limit <= 50 or len(candidates) > MAX_RECORDS:
        raise ValueError("Invalid bounded vector search")

    def norm(vector):
        if len(vector) != len(query) or any(not math.isfinite(x) for x in vector):
            raise ValueError("Embedding dimensions/values differ")
        size = math.sqrt(sum(x * x for x in vector))
        if size == 0:
            raise ValueError("Zero embedding")
        return size

    qnorm = norm(query)
    ranked = []
    for item in candidates:
        vector = item["embedding"]
        distance = 1 - sum(a * b for a, b in zip(query, vector, strict=True)) / (
            qnorm * norm(vector)
        )
        ranked.append({k: v for k, v in item.items() if k != "embedding"} | {"distance": distance})
    return sorted(ranked, key=lambda row: row["distance"])[:limit]
