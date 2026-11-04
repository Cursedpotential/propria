"""The one model client: OpenAI-compatible calls to the LiteLLM proxy.

Every Workbench model feature (classification, sentiment, comparison, the model catalog and the
streaming chat) goes through this module and nothing else. LiteLLM owns provider routing,
credentials, fallbacks and audit; the Workbench only names a model.

Settings: ``LITELLM_BASE_URL`` (for example ``http://litellm:4000/v1``) and the optional
``LITELLM_API_KEY_FILE`` (a mounted file, re-read on every call so rotation needs no restart).
Every failure carries the real status and text so the screen can show what to fix.

Byline: Claude Code · Opus 5.5 · 2026-10-31 (Agno retired; replaces the Agno model adapters)
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# A rate-limited or briefly unavailable upstream is retried with 2 s / 4 s / 8 s backoff before giving up.
RETRY_DELAYS = (2.0, 4.0, 8.0)
_RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
_TIMEOUT = httpx.Timeout(180.0, connect=15.0)


class LlmError(Exception):
    """A model call failed; ``detail`` names what happened and what to fix, ``status_code`` is the HTTP answer."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def base_url() -> str:
    """Return the LiteLLM proxy base URL, or raise an LlmError that says which setting is missing."""
    url = settings.litellm_base_url.strip().rstrip("/")
    if not url:
        raise LlmError("LITELLM_BASE_URL is not set; set it to the LiteLLM proxy URL, for example http://litellm:4000/v1", 503)
    return url


def configured() -> bool:
    """Whether a LiteLLM proxy URL is configured; no network call."""
    return bool(settings.litellm_base_url.strip())


def headers(*, stream: bool = False) -> dict[str, str]:
    """Build request headers; the API key file, when set, is read now and a read failure names the file."""
    result = {"Content-Type": "application/json", "Accept": "text/event-stream" if stream else "application/json"}
    key_file = settings.litellm_api_key_file.strip()
    if key_file:
        try:
            key = Path(key_file).read_text(encoding="utf-8").strip()
        except OSError as error:
            raise LlmError(f"LITELLM_API_KEY_FILE {key_file!r} cannot be read: {error}", 503) from None
        if key:
            result["Authorization"] = f"Bearer {key}"
    return result


def _upstream_error(response: httpx.Response, model: str | None) -> LlmError:
    """Turn a non-2xx proxy answer into an LlmError that keeps the proxy's own message."""
    text = response.text[:500].strip()
    label = f" for model '{model}'" if model else ""
    if response.status_code == 429:
        return LlmError(
            f"LiteLLM rate-limited the request{label} after retries with backoff; try again shortly. {text}".strip(),
            429,
        )
    return LlmError(f"LiteLLM rejected the request{label} ({response.status_code}): {text}", 502)


async def _post(client: httpx.AsyncClient, payload: dict[str, Any]) -> httpx.Response:
    """POST one chat completion, retrying rate limits and 5xx with backoff; raise LlmError on the final failure."""
    url = f"{base_url()}/chat/completions"
    request_headers = headers()
    model = payload.get("model")
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            response = await client.post(url, headers=request_headers, json=payload)
        except httpx.HTTPError as error:
            raise LlmError(f"LiteLLM proxy is unreachable at {url}: {error or type(error).__name__}", 502) from error
        if response.status_code not in _RETRY_STATUS or attempt == len(RETRY_DELAYS):
            break
        logger.info("LiteLLM answered %s for %s; retry %d", response.status_code, model, attempt + 1)
        await asyncio.sleep(RETRY_DELAYS[attempt])
    if response.status_code >= 400:
        raise _upstream_error(response, model)
    return response


async def complete(
    model: str,
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
    extra_body: dict[str, Any] | None = None,
    client: httpx.AsyncClient | None = None,
) -> str:
    """Ask *model* once and return the reply text (empty string when the model sent no text).

    Inputs: LiteLLM model name, chat messages, optional sampling and ``response_format``/``extra_body``
    passthrough. Output: the first choice's message content. Side effects: one HTTPS call (retried on 429/5xx).
    Raises LlmError for configuration, transport and upstream failures. Pick over ``open_stream`` when the whole
    reply is parsed, not shown as it arrives.
    """
    payload: dict[str, Any] = {"model": model, "messages": messages}
    if temperature is not None:
        payload["temperature"] = temperature
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if response_format:
        payload["response_format"] = response_format
    if extra_body:
        payload.update(extra_body)
    if client is not None:
        response = await _post(client, payload)
    else:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as owned:
            response = await _post(owned, payload)
    try:
        choices = response.json().get("choices") or []
        content = (choices[0].get("message") or {}).get("content") if choices else None
    except (ValueError, AttributeError, IndexError, TypeError):
        raise LlmError(f"LiteLLM answered {model!r} with a body that is not an OpenAI chat completion: {response.text[:200]}", 502) from None
    return content if isinstance(content, str) else ""


async def list_models(client: httpx.AsyncClient | None = None) -> list[str]:
    """Return the sorted model names the LiteLLM proxy serves (GET /models); raises LlmError on any failure."""
    url = f"{base_url()}/models"
    request_headers = headers()
    try:
        if client is not None:
            response = await client.get(url, headers=request_headers)
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(15.0)) as owned:
                response = await owned.get(url, headers=request_headers)
    except httpx.HTTPError as error:
        raise LlmError(f"LiteLLM proxy is unreachable at {url}: {error or type(error).__name__}", 502) from error
    if response.status_code >= 400:
        raise _upstream_error(response, None)
    try:
        data = response.json().get("data")
    except (ValueError, AttributeError):
        raise LlmError(f"LiteLLM /models answered with a body that is not a model list: {response.text[:200]}", 502) from None
    if not isinstance(data, list):
        return []
    return sorted({item["id"] for item in data if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"].strip()})


async def open_stream(
    messages: list[dict[str, str]],
    *,
    model: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> tuple[httpx.Response, httpx.AsyncClient | None]:
    """Open a streaming chat completion and return ``(response, owned_client)``; the caller closes both.

    Inputs: chat messages and an optional LiteLLM model name (the proxy's default route when absent).
    Output: the open SSE response (already checked for a 2xx status) and the client this call created, or None
    when the caller supplied one. Raises LlmError before any body is sent when the proxy is missing, unreachable
    or rejects the request, so the route can answer with a real status.
    """
    payload: dict[str, Any] = {"messages": messages, "stream": True}
    if model:
        payload["model"] = model
    url = f"{base_url()}/chat/completions"
    request_headers = headers(stream=True)
    owned = client is None
    active = client or httpx.AsyncClient(timeout=_TIMEOUT)
    try:
        response = await active.send(active.build_request("POST", url, headers=request_headers, json=payload), stream=True)
    except httpx.HTTPError as error:
        if owned:
            await active.aclose()
        raise LlmError(f"LiteLLM proxy is unreachable at {url}: {error or type(error).__name__}", 502) from error
    if response.status_code >= 400:
        await response.aread()
        error = _upstream_error(response, model)
        await response.aclose()
        if owned:
            await active.aclose()
        raise error
    return response, (active if owned else None)
