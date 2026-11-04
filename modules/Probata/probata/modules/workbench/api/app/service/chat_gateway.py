"""LiteLLM-routed streaming adapter for the neutral Workbench chat contract.

The browser's Vercel AI SDK posts to /v1/chat; this adapter forwards the conversation to the LiteLLM proxy
(the one model route, see app.service.litellm_client) and exposes the text deltas. No framework model
object crosses this boundary.

Byline: Codex · GPT-5 · 2026-08-16
Byline: Claude Code · Opus 5.5 · 2026-10-31 (Portkey replaced by the LiteLLM proxy)
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import httpx

from app.service import litellm_client
from app.service.chat_context import build_preamble
from app.types.chat import ChatRequest


class ChatGatewayError(Exception):
    """A configuration or upstream gateway error; ``detail`` names what to fix."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _gateway_messages(body: ChatRequest) -> list[dict[str, str]]:
    """Build the OpenAI chat messages: the console-context preamble first, then the non-empty turns."""
    messages: list[dict[str, str]] = []
    context = body.context.model_dump(exclude_none=True) if body.context else None
    preamble = build_preamble(context)
    if preamble:
        messages.append({"role": "system", "content": preamble})
    for message in body.messages:
        content = message.text_content()
        if content:
            messages.append({"role": message.role, "content": content})
    if not any(message["role"] == "user" for message in messages):
        raise ChatGatewayError("at least one non-empty user message is required", 422)
    return messages


def _delta_from_sse(line: str) -> str:
    """Return the text delta in one SSE line, or an empty string for keep-alives and [DONE]."""
    if not line.startswith("data:"):
        return ""
    payload = line.removeprefix("data:").strip()
    if not payload or payload == "[DONE]":
        return ""
    try:
        event: dict[str, Any] = json.loads(payload)
    except json.JSONDecodeError as error:
        raise ChatGatewayError(f"LiteLLM returned an invalid streaming event: {payload[:200]}") from error
    choices = event.get("choices") or []
    if not choices:
        return ""
    content = (choices[0].get("delta") or {}).get("content")
    return content if isinstance(content, str) else ""


async def open_chat_stream(
    body: ChatRequest,
    *,
    principal: str,
    client: httpx.AsyncClient | None = None,
) -> tuple[AsyncIterator[str], str]:
    """Open the LiteLLM stream before returning HTTP headers, then expose text deltas.

    Inputs: the chat request and the signed-in principal (kept for the caller's logs). Output: the delta iterator and
    a request id. Raises ChatGatewayError with the real status and message when the proxy is unset, unreachable or
    rejects the request, so the route answers with that status instead of a bare 500.
    """
    request_id = str(uuid4())
    messages = _gateway_messages(body)
    try:
        response, owned_client = await litellm_client.open_stream(messages, model=body.model, client=client)
    except litellm_client.LlmError as error:
        raise ChatGatewayError(error.detail, error.status_code) from None

    async def deltas() -> AsyncIterator[str]:
        try:
            async for line in response.aiter_lines():
                delta = _delta_from_sse(line)
                if delta:
                    yield delta
        finally:
            await response.aclose()
            if owned_client is not None:
                await owned_client.aclose()

    return deltas(), request_id
