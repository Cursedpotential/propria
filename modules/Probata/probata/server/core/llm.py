"""Shared model client with an independently configurable decision provider.

Configuration: ``LITELLM_BASE_URL`` (required) and optional
``LITELLM_API_KEY_FILE`` (a file holding the proxy key; read on every call so rotation needs no restart).
Failures raise ``LLMError`` carrying the proxy's status and body; nothing is retried or swallowed.

Byline: Claude Code · Opus 5.5 · 2026-10-31 -- replaces the Agno model chain (settings, registry, embedder, reranker).
"""

from __future__ import annotations

import asyncio
import os
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx


class LLMError(RuntimeError):
    """A LiteLLM call failed or the client is not configured; the message names the cause."""


def _base_url() -> str:
    """Return LITELLM_BASE_URL without a trailing slash, or raise LLMError when it is unset."""
    url = os.environ.get("LITELLM_BASE_URL", "").strip().rstrip("/")
    if not url:
        raise LLMError("LITELLM_BASE_URL is not set; model calls go through the LiteLLM proxy")
    return url


def _headers() -> dict[str, str]:
    """Read the mounted credential on every request, or use the configured process key."""
    headers = {"Content-Type": "application/json"}
    key_file = os.environ.get("LITELLM_API_KEY_FILE", "").strip()
    if key_file:
        try:
            key = Path(key_file).read_text(encoding="utf-8").strip()
        except OSError as error:
            raise LLMError(f"LITELLM_API_KEY_FILE is unreadable: {error}") from None
    else:
        key = os.environ.get("LITELLM_API_KEY", "").strip()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _post(path: str, body: dict[str, Any], timeout: float | None) -> dict[str, Any]:
    """POST ``body`` to the proxy and return its JSON object; raise LLMError with status and body on failure."""
    try:
        response = httpx.post(f"{_base_url()}{path}", headers=_headers(), json=body, timeout=timeout)
    except httpx.HTTPError as error:
        raise LLMError(f"LiteLLM request to {path} failed: {type(error).__name__}: {error}") from None
    if response.status_code != 200:
        raise LLMError(f"LiteLLM {path} returned {response.status_code}: {response.text}")
    try:
        return response.json()
    except ValueError:
        raise LLMError(f"LiteLLM {path} returned a non-JSON body: {response.text}") from None


def chat(model: str, messages: list[dict[str, Any]], *, timeout: float | None = None, **params: Any) -> str:
    """Return the assistant text for a chat completion.

    Inputs: proxy model alias, OpenAI-format messages and extra parameters (temperature, response_format...).
    Output: the first choice's message content. Side effects: one HTTP call to the proxy.
    Pick this for every text generation; use ``embed`` for vectors.
    """
    data = _post("/chat/completions", {"model": model, "messages": messages, **params}, timeout)
    try:
        return data["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise LLMError(f"LiteLLM chat response has no message content: {data}") from None


def decision_model() -> str:
    """Resolve the decision model for new SMS and contextual decisions.

    Existing Temporal runs keep their original model pin.
    """
    return os.getenv("DECISION_MODEL", "").strip() or os.getenv("SMS_DISCOURSE_DECISION_MODEL", "").strip()


def decision_provider() -> str:
    return os.getenv("DECISION_PROVIDER", "litellm").strip().lower()


def decide(
    model: str, state: str, questions: dict[str, Any], *, timeout: float | None = None,
) -> dict[str, Any]:
    """Use one provider for every decision consumer, preserving workflow model pins."""
    provider = decision_provider()
    if provider == "openrouter":
        from server.core.openrouter_decisions import request_decisions
        return request_decisions(model, state, questions, timeout)
    if provider != "litellm":
        raise LLMError("Unknown decision provider")
    return _post("/systemone", {"model": model, "state": state, "questions": questions}, timeout)


def embed(model: str, texts: list[str], *, timeout: float | None = None, **params: Any) -> list[list[float]]:
    """Return one embedding vector per input text, in input order.

    Inputs: proxy embedding alias and the texts. Output: list of float vectors.
    Side effects: one HTTP call to the proxy. Pick this for every embedding; use ``chat`` for generation.
    """
    data = _post("/embeddings", {"model": model, "input": texts, **params}, timeout)
    try:
        rows = sorted(data["data"], key=lambda row: row["index"])
        vectors = [row["embedding"] for row in rows]
    except (KeyError, TypeError):
        raise LLMError(f"LiteLLM embeddings response is malformed: {data}") from None
    if len(vectors) != len(texts):
        raise LLMError(f"LiteLLM returned {len(vectors)} embeddings for {len(texts)} inputs")
    return vectors


async def embed_one(text: str, *, settings, side: str) -> list[float]:
    """Use the same ordered embedding client from async memory readers and writers."""
    vectors = await asyncio.to_thread(
        embed, settings.litellm_model, [text], timeout=60.0, input_type=settings.input_type(side)
    )
    return vectors[0]


async def complete(prompt: str, model: str, *, max_tokens: int, timeout: float) -> str:
    """Run a single deterministic prompt without blocking the caller's event loop."""
    return await asyncio.to_thread(
        chat, model, [{"role": "user", "content": prompt}],
        temperature=0.0, max_tokens=max_tokens, timeout=timeout,
    )


async def list_models() -> dict[str, Any]:
    """Return the existing proxy's key-visible /models JSON; no inference or writes.

    Inputs: existing LITELLM_BASE_URL and rotated key-file configuration. Output:
    actual OpenAI-compatible model listing, requesting optional metadata. Effects:
    one bounded HTTP GET. Pick for model discovery; callers allowlist public fields.
    No provider catalog, management credential or startup connection is involved.
    """
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as client:
            response = await client.get(
                f"{_base_url()}/models",
                headers=_headers(),
                params={"include_metadata": "true"},
            )
    except httpx.HTTPError as error:
        raise LLMError(f"LiteLLM /models request failed: {type(error).__name__}: {error}") from None
    if response.status_code != 200:
        raise LLMError(f"LiteLLM /models returned {response.status_code}: {response.text}")
    try:
        result = response.json()
    except ValueError:
        raise LLMError("LiteLLM /models returned a non-JSON body") from None
    if not isinstance(result, dict):
        raise LLMError("LiteLLM /models returned a non-object body")
    return result


async def stream_chat(model: str, messages: list[dict[str, Any]], **params: Any) -> AsyncIterator[dict[str, Any]]:
    """Stream OpenAI-compatible completion chunks from the configured LiteLLM proxy.

    Inputs: registered proxy alias, ordered messages and completion parameters.
    Output: JSON chunks, preserving tool call IDs/argument deltas. Effects: one
    async HTTP connection, closed on cancellation. Read rotated key files each call.
    Pick for streaming/tool-aware chat; ``chat`` remains the plain-text sibling.
    """
    try:
        timeout = httpx.Timeout(connect=15, read=180, write=30, pool=15)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST",
                f"{_base_url()}/chat/completions",
                headers=_headers(),
                json={"model": model, "messages": messages, **params, "stream": True},
            ) as response:
                if response.status_code != 200:
                    body = (await response.aread()).decode("utf-8", errors="replace")
                    raise LLMError(f"LiteLLM /chat/completions returned {response.status_code}: {body}")
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        return
                    if not payload:
                        continue
                    try:
                        chunk = json.loads(payload)
                    except ValueError:
                        raise LLMError("LiteLLM returned an invalid JSON streaming chunk") from None
                    if not isinstance(chunk, dict):
                        raise LLMError("LiteLLM returned a non-object streaming chunk")
                    if chunk.get("error"):
                        raise LLMError(f"LiteLLM streaming completion failed: {chunk['error']}")
                    yield chunk
                raise LLMError("LiteLLM closed the stream before its [DONE] marker; partial response retained")
    except httpx.HTTPError as error:
        raise LLMError(f"LiteLLM stream failed: {type(error).__name__}: {error}") from None
