"""Chunker settings and the NIM embedder's configuration. Secrets are read from a mounted file, never printed.

Byline: Claude Code · Sonnet 5.5 · 2026-10-02; Claude Code · Opus 5.5 · 2026-11-25 (the search-collection settings left
with the dead vector store, owner 2026-11-24; the embedder config is its own, read from the shared embedding registry)
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from server.core.embedding_model import embedding_settings

_embedding = embedding_settings()
EMBED_MODEL = _embedding.model
EMBED_DIMENSIONS = _embedding.dimensions
EMBED_INPUT_TYPE = _embedding.input_type("passage")  # chunks are stored text: the passage side
# One NIM request embeds a whole batch (probed 2026-09-18 and 2026-09-26: a real array in, N vectors out).
EMBED_BATCH = 32
# The Case Bible writers' and the Go embedder's 8000-character cut for one input.
MAX_INPUT_CHARS = 8000

# The Neural chunker classifies only the first ~512 tokens of what it is given (measured 2026-10-02 on transformers
# 5.17/5.18: a 1000-message thread came back as 3 chunks, every split inside the first window), so a thread is fed to it
# in overlapping windows of at most this many model tokens (chunker.WindowedNeural).
NEURAL_WINDOW_TOKENS = 450
# A chunk longer than this is cut into even parts by message, so the whole chunk fits the embedder's 8000-character
# input (nim_input cuts there). 0 disables it.
MAX_CHUNK_CHARS = 7500

DEFAULT_CHUNKER = "neural_distilbert"
# Every chunk reaches at least this many messages into the next chunk (owner 2026-10-02).
DEFAULT_OVERLAP = 2


@dataclass(frozen=True)
class EmbedConfig:
    """The NIM passage embedder's settings: the shared registry's model, endpoint and dimensions, and the key."""

    embed_base_url: str
    embed_model: str = EMBED_MODEL
    embed_batch: int = EMBED_BATCH
    api_key: str = field(default="", repr=False)
    embed_dimensions: int = EMBED_DIMENSIONS
    embed_input_type: str = EMBED_INPUT_TYPE


def load_embed_config(env: Mapping[str, str] | None = None) -> EmbedConfig:
    """Use the shared inference URL and credential, retaining the registry's vector identity."""
    env = os.environ if env is None else env
    base = env.get("LITELLM_BASE_URL", "").strip().rstrip("/")
    key_file = env.get("LITELLM_API_KEY_FILE", "").strip()
    if not base or not key_file:
        raise RuntimeError("Set LITELLM_BASE_URL and LITELLM_API_KEY_FILE for passage embeddings")
    try:
        key = Path(key_file).read_text(encoding="utf-8").strip()
    except OSError:
        raise RuntimeError("LITELLM_API_KEY_FILE is unreadable") from None
    if not key:
        raise RuntimeError("LITELLM_API_KEY_FILE is empty")
    embedding = embedding_settings(env)
    return EmbedConfig(
        embed_base_url=base,
        embed_model=embedding.model,
        embed_dimensions=embedding.dimensions,
        embed_input_type=embedding.input_type("passage"),
        api_key=key,
    )
