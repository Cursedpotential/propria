"""Reuse the configured free-route NVIDIA NIM embedding client for datasets.

Inputs: bounded text and explicitly selected existing model. Outputs: verified
vectors and model identity. Effects: configured NIM HTTP calls only; never chooses
a paid alternate provider or changes any global model configuration.
"""

import math
import os

from .store import DatasetError


async def embed_exact(client, texts: list[str], input_type: str) -> list[list[float]]:
    """Embed whole inputs using NIM's explicit no-truncation contract.

    Inputs: configured existing client, bounded texts and query/passage type.
    Outputs: index-ordered dimension-checked vectors. Effects: one existing NIM
    request; oversized provider input fails instead of silently losing source text.
    API: https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-embed-1b-infer
    """
    body = await client._post(
        "/embeddings",
        {
            "model": client.embed_model,
            "input": texts,
            "input_type": input_type,
            "encoding_format": "float",
            "truncate": "NONE",
        },
    )
    data = body.get("data", [])
    if (
        not isinstance(data, list)
        or len(data) != len(texts)
        or sorted(item.get("index", -1) for item in data) != list(range(len(texts)))
    ):
        raise DatasetError("NIM embedding result indices differ from the input batch", 503)
    vectors = [item.get("embedding") for item in sorted(data, key=lambda item: item["index"])]
    if any(not isinstance(vector, list) or len(vector) != client.dimensions for vector in vectors):
        raise DatasetError("NIM embedding dimensions differ from the configured route", 503)
    return [[float(item) for item in vector] for vector in vectors]


async def embed_texts(
    texts: list[str], model_id: str | None = None, *, query=False
) -> tuple[list[list[float]], str]:
    """Embed bounded passages or one query with the existing NIM credentials/model.

    Inputs: text batch and explicit optional model. Outputs: finite nonzero vectors
    and actual model ID. Effects: remote embedding only; absent credentials/provider
    errors remain explicit failures, with no keyword or alternate-provider fallback.
    """
    from ..nim import NimClient
    from ..secrets import get_secret

    configured = os.getenv("NIM_EMBED_MODEL", "").strip()
    if not configured or model_id and model_id != configured:
        raise DatasetError("Dataset embedding model must match the configured NIM route", 503)
    key = get_secret("NVIDIA_API_KEY")
    if not key:
        raise DatasetError("Existing NIM embedding credential is unavailable", 503)
    if any(not isinstance(text, str) or len(text) > 7500 for text in texts):
        raise DatasetError("Dataset embedding input exceeds the explicit 7500-character limit", 413)
    async with NimClient(
        api_key=key,
        base_url=os.getenv("NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        embed_model=configured,
        summary_model="",
        dimensions=int(os.getenv("NIM_EMBED_DIMENSIONS", "2048")),
        timeout_seconds=90,
        max_retries=2,
        max_concurrency=2,
    ) as client:
        if query:
            if len(texts) != 1:
                raise DatasetError("Query embedding requires exactly one query", 422)
            vectors = await embed_exact(client, texts, "query")
        else:
            vectors = []
            # Bound in-flight work instead of scheduling every dataset batch at once.
            for start in range(0, len(texts), 16):
                vectors.extend(await embed_exact(client, texts[start : start + 16], "passage"))
    if len(vectors) != len(texts) or any(
        not vector or not all(math.isfinite(x) for x in vector) or sum(x * x for x in vector) <= 0
        for vector in vectors
    ):
        raise DatasetError("Dataset embedding provider returned invalid vectors", 503)
    return vectors, configured
