"""Publish and read portable AI topic projections through the existing Weaviate transport.

Inputs: explicit projection plan, configured collection and named-vector recipe.
Outputs: per-object verified/unknown receipts and generation-scoped phrase hits.
Effects: bounded Weaviate reads/upserts only; no PG, schema creation, source hashes,
deletes or provider dispatch. Use in one server Activity after source loading and
chunking; callers pass retained references, not these bodies, through Temporal.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

import httpx

from server.context_chunks.portable_ai import canonical, matches
from server.context_chunks.store import ChunkStore, StoreError, _text

PROPERTIES = [_text("text")] + [
    _text(name, "field")
    for name in (
        "record_kind",
        "master_id",
        "branch_id",
        "recipe",
        "content_key",
        "source_refs_json",
        "native_components_json",
        "segment_json",
        "prefix_context",
        "embedding_recipe",
    )
]


class PortableAIStore(ChunkStore):
    """Reuse ChunkStore batching/schema/read transport for explicit portable AI projections.

    Inputs: existing base URL, owned collection and named vector configuration.
    Outputs: store adapter. Effects: none at construction when HTTP is supplied.
    The inherited schema method is invoked only by the authorized fixture runner;
    application publishing never creates or migrates a collection automatically.
    """

    def __init__(
        self,
        base_url: str,
        collection: str,
        *,
        vector_name: str = "text_nim",
        http=None,
    ):
        """Bind explicit safe collection/vector names without selecting a fallback store.

        Inputs: configured transport/names. Output: adapter. Effects: client setup
        only. Choose an isolated class for synthetic integration, never a live alias.
        """
        if not re.fullmatch(
            r"[A-Z][A-Za-z0-9_]{0,127}", collection
        ) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", vector_name):
            raise ValueError("invalid projection collection or vector name")
        super().__init__(
            base_url,
            collection,
            vector_name=vector_name,
            http=http,
            properties=PROPERTIES,
            description="Portable AI context topic projection; never evidence. Native master locators remain authoritative.",
        )

    def read_object(self, object_id: str) -> dict | None:
        """Read one exact projection object with named vectors for retry reconciliation.

        Input: plan-derived UUID. Output: stored object or absent. Effects: one GET.
        Pick before upsert to reconcile unknown outcomes and avoid duplicate work.
        """
        from uuid import UUID

        UUID(object_id)
        response = self._http.get(
            f"{self.base}/v1/objects/{self.collection}/{object_id}?include=vector"
        )
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise StoreError(f"projection readback HTTP {response.status_code}")
        obj = response.json()
        if obj.get("id") != object_id or obj.get("class") != self.collection:
            raise StoreError("projection readback identity differs")
        return obj

    def vector_requirements(self, plan: dict, *, embedding_recipe: str) -> list[str]:
        """Read which exact chunk IDs need vectors from the separate embedding Activity.

        Inputs: bounded plan and embedding recipe. Output: missing/incompatible IDs.
        Effects: bounded object reads only. Choose before embedding, never dispatch
        a provider or compute a vector from inside the publication unit.
        """
        if not embedding_recipe or len(plan["chunks"]) > 256:
            raise ValueError("bounded plan and explicit embedding recipe are required")
        needed = []
        for chunk in plan["chunks"]:
            existing = self.read_object(chunk["id"]) or {}
            if existing.get("properties", {}).get(
                "embedding_recipe"
            ) != embedding_recipe or not existing.get("vectors", {}).get(
                self.vector_name
            ):
                needed.append(chunk["id"])
        return needed

    def publish(
        self, plan: dict, *, embedding_recipe: str, vectors: Mapping[str, list[float]]
    ) -> dict:
        """Upsert/reconcile exact chunks, reusing unchanged objects and available vectors.

        Inputs: prepared plan, explicit embedding recipe and precomputed vectors
        keyed by chunk ID, loaded from the separate embedding Activity's reference.
        Output: per-item receipt; only verified readbacks count as success. Effects:
        existing-object reads and Weaviate upserts only, never provider calls.
        No extraction/approval/integrity-state prerequisite. Unknown partial outcomes
        remain retryable through readback, not optimistic all-or-nothing claims.
        """
        if not embedding_recipe or len(plan["chunks"]) > 256:
            raise ValueError("bounded plan and explicit embedding recipe are required")
        receipts = []
        for chunk in plan["chunks"]:
            props = {**chunk["properties"], "embedding_recipe": embedding_recipe}
            action = "unknown"
            try:
                existing = self.read_object(chunk["id"])
                before = (existing or {}).get("properties", {})
                same = all(before.get(k) == v for k, v in props.items())
                vector = (existing or {}).get("vectors", {}).get(self.vector_name)
                reusable_vector = (
                    bool(vector) and before.get("embedding_recipe") == embedding_recipe
                )
                if same and reusable_vector:
                    action = "reused"
                else:
                    action = "metadata" if reusable_vector else "indexed"
                    if not reusable_vector:
                        vector = vectors.get(chunk["id"])
                    if not vector or any(
                        type(v) not in (int, float) or not math.isfinite(v)
                        for v in vector
                    ):
                        raise ValueError("invalid projection vector")
                    self.upsert(
                        [{"id": chunk["id"], "properties": props, "vector": vector}]
                    )
                    stored = self.read_object(chunk["id"])
                    if stored is None or any(
                        stored.get("properties", {}).get(k) != v
                        for k, v in props.items()
                    ):
                        raise StoreError("projection write did not read back exactly")
                receipts.append(
                    {"id": chunk["id"], "status": "verified", "action": action}
                )
            except (
                StoreError,
                httpx.HTTPError,
                ValueError,
                TypeError,
                KeyError,
            ) as error:
                receipts.append(
                    {
                        "id": chunk["id"],
                        "status": "failed_or_unknown",
                        "action": action,
                        "error_type": type(error).__name__,
                    }
                )
        return {
            "master_id": plan["master_id"],
            "generation": plan["generation"],
            "collection": self.collection,
            "items": receipts,
            "verified": sum(r["status"] == "verified" for r in receipts),
            "complete": bool(receipts)
            and all(r["status"] == "verified" for r in receipts),
            "empty_projection": not receipts,
            "unindexed_blocks": plan.get("unindexed_blocks", []),
            "origin": "ai",
            "promotion_policy": "forbidden",
        }

    def search(
        self, plan: dict, query: str, *, limit: int = 20, branch_id: str | None = None
    ) -> list[dict]:
        """Search only explicit generation membership and verify returned projection bytes.

        Inputs: loaded generation plan, phrase, optional branch and bounded limit.
        Output: topic results with exact portable-source occurrences. Effects: one
        BM25 read; no embeddings or indexing. Membership/branch filters run before
        ranking, so stale generations cannot consume current top-k slots.
        """
        if (
            not query.strip()
            or len(query) > 200
            or type(limit) is not int
            or not 1 <= limit <= 50
        ):
            raise ValueError("bounded phrase/page required")
        selected = {
            c["id"]: c
            for c in plan["chunks"]
            if branch_id is None or c["properties"]["branch_id"] == branch_id
        }
        if not selected:
            return []
        filters = {
            "operator": "And",
            "operands": [
                {
                    "path": ["master_id"],
                    "operator": "Equal",
                    "valueText": plan["master_id"],
                },
                {
                    "path": ["record_kind"],
                    "operator": "Equal",
                    "valueText": "ai_master_topic",
                },
                {
                    "operator": "Or",
                    "operands": [
                        {"path": ["id"], "operator": "Equal", "valueText": key}
                        for key in selected
                    ],
                },
            ],
        }
        fields = " ".join(p["name"] for p in PROPERTIES)
        # Existing transport's dict-to-GraphQL encoder preserves literal strings.
        from server.context_chunks.store import _gql

        graph = (
            "{ Get { "
            + self.collection
            + f'(limit:{limit},bm25:{{query:{canonical(query)},properties:["text"]}},where:{_gql(filters)})'
            + " { "
            + fields
            + " _additional { id score } } } }"
        )
        data = self._graphql(graph)
        rows = data["Get"][self.collection] or []
        found = {}
        for row in rows:
            key = row["_additional"]["id"]
            if key not in selected or any(
                row.get(k) != v for k, v in selected[key]["properties"].items()
            ):
                raise StoreError(
                    "search returned stale or out-of-scope projection data"
                )
            found[key] = row
        mapped = matches(
            {**plan, "chunks": [selected[key] for key in found]},
            query,
            branch_id=branch_id,
        )
        return [
            {
                **hit,
                "collection": self.collection,
                "score": found[hit["object_id"]]["_additional"].get("score"),
            }
            for hit in mapped
        ]
