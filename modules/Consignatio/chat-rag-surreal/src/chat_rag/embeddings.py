"""Remote OpenAI-compatible embedder (model from the required EMBEDDING_MODEL setting, no default). No local model, ever.

Swap the model by env (EMBEDDING_ENDPOINT / MODEL / DIMENSIONS / API_KEY); the vector index dimension follows
EMBEDDING_DIMENSIONS. Never sends a `dimensions` parameter (NIM rejects anything but the native size).
Inputs are sanitised because one bad input fails the whole NIM batch: the literal text `data:image/` is rewritten and
blank strings get a placeholder.

Byline: Claude Code · Sonnet 5.5 · 2026-11-04
"""
from __future__ import annotations

from langchain_core.embeddings import Embeddings
from openai import OpenAI

from .config import Config

BATCH = 64
BLANK = "(empty)"


def sanitize(text: str, max_chars: int) -> str:
    text = text.replace("data:image/", "data: image/")
    text = text[:max_chars]
    return text if text.strip() else BLANK


class RemoteEmbeddings(Embeddings):
    def __init__(self, cfg: Config):
        self._cfg = cfg
        self._client = OpenAI(base_url=cfg.embedding_endpoint, api_key=cfg.embedding_api_key, timeout=120, max_retries=3)

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        out: list[list[float]] = []
        extra = {"input_type": input_type} if input_type else None
        for i in range(0, len(texts), BATCH):
            batch = [sanitize(t, self._cfg.embedding_max_chars) for t in texts[i : i + BATCH]]
            resp = self._client.embeddings.create(model=self._cfg.embedding_model, input=batch, extra_body=extra)
            vectors = [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
            if len(vectors) != len(batch) or any(len(v) != self._cfg.embedding_dimensions for v in vectors):
                raise RuntimeError(
                    f"embedder returned {len(vectors)} vectors of dim {len(vectors[0]) if vectors else 0}; "
                    f"expected {len(batch)} x {self._cfg.embedding_dimensions} (check EMBEDDING_DIMENSIONS)"
                )
            out.extend(vectors)
        return out

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, self._cfg.embedding_doc_input_type)

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], self._cfg.embedding_query_input_type)[0]
