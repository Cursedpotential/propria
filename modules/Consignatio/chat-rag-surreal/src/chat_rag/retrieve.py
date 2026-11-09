"""Hybrid retriever: HNSW vector + BM25 fused in SurrealDB (search::rrf), then a graph hop.

Adapted from the blog's two retrieval paths (vector search over conversations; keyword graph lookup) by running both
in one query and adding the neighbours the graph gives: other chunks that share an entity with a hit, and the turns
right before and after a hit in the same session. Every returned Document says how it was found in
metadata["via"] and carries its source locator (source_path, seq) so a hit opens at the exact turn.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever

from .store import run


class HybridRetriever(BaseRetriever):
    conn: object
    embeddings: Embeddings
    k: int = 8
    graph_k: int = 4
    adjacent: bool = True
    filter_platform: str | None = None

    model_config = {"arbitrary_types_allowed": True}

    def _fused(self, query: str) -> list[dict]:
        vec = self.embeddings.embed_query(query)
        where = "AND metadata.platform = $platform" if self.filter_platform else ""
        res = run(
            self.conn,
            f"""
            LET $vs = SELECT id, vector::distance::knn() AS distance FROM chunk
                WHERE vector <|{self.k * 3},64|> $vec {where};
            LET $ft = SELECT id, search::score(0) AS score FROM chunk
                WHERE text @0,OR@ $text {where} ORDER BY score DESC LIMIT {self.k * 3};
            LET $fused = search::rrf([$vs, $ft], {self.k}, 60);
            SELECT id, text, metadata, rrf_score AS score,
                (id IN $vs.id) AS in_vec, (id IN $ft.id) AS in_bm25
                FROM chunk WHERE id IN $fused.id;
            """,
            {"vec": vec, "text": query, "platform": self.filter_platform},
        )
        return sorted(res[-1], key=lambda r: -(r.get("score") or 0))

    def _doc(self, row: dict, via: str) -> Document:
        meta = dict(row["metadata"])
        meta.update({"via": via, "chunk_id": str(row["id"]), "score": row.get("score")})
        return Document(id=str(row["id"]), page_content=row["text"], metadata=meta)

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        hits = self._fused(query)
        docs = []
        for r in hits:
            via = "+".join(v for v, on in (("vector", r.get("in_vec")), ("bm25", r.get("in_bm25"))) if on)
            docs.append(self._doc(r, via or "fused"))
        seen = {d.metadata["chunk_id"] for d in docs}
        if not hits:
            return docs

        ids = [r["id"] for r in hits]
        shared = run(
            self.conn,
            f"""
            LET $ents = array::distinct((SELECT VALUE out FROM mentions WHERE in IN $ids));
            SELECT in AS id, count() AS shared FROM mentions
                WHERE out IN $ents AND in NOT IN $ids GROUP BY in ORDER BY shared DESC LIMIT {self.graph_k};
            """,
            {"ids": ids},
        )[-1]
        if shared:
            rows = run(
                self.conn, "SELECT id, text, metadata FROM chunk WHERE id IN $ids", {"ids": [s["id"] for s in shared]}
            )[0]
            for r in rows:
                if str(r["id"]) not in seen:
                    docs.append(self._doc(r, "graph:shared-entity"))
                    seen.add(str(r["id"]))

        if self.adjacent:
            for r in hits:
                m = r["metadata"]
                near = run(
                    self.conn,
                    """SELECT id, text, metadata FROM chunk WHERE metadata.session_id = $sid
                       AND metadata.seq IN [$a, $b] AND metadata.part = 0""",
                    {"sid": m["session_id"], "a": m["seq"] - 1, "b": m["seq"] + 1},
                )[0]
                for n in near:
                    if str(n["id"]) not in seen:
                        docs.append(self._doc(n, "graph:adjacent-turn"))
                        seen.add(str(n["id"]))
        return docs
