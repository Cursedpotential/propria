"""Contract and streaming tests for the neutral LiteLLM chat route.

Byline: Codex · GPT-5 · 2026-08-16
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, MockTransport, Request, Response
import pytest

from app.runtime import chat
from app.service import chat_gateway, litellm_client
from app.types.chat import ChatRequest


def _request() -> ChatRequest:
    return ChatRequest.model_validate(
        {
            "messages": [
                {"id": "u1", "role": "user", "parts": [{"type": "text", "text": "Hello"}]},
                {"id": "a1", "role": "assistant", "parts": [{"type": "text", "text": "Hi"}]},
                {"id": "u2", "role": "user", "parts": [{"type": "text", "text": "Continue"}]},
            ],
            "context": {"page": "runs"},
        }
    )


@pytest.mark.asyncio
async def test_litellm_stream_sends_openai_messages_and_yields_text_deltas(monkeypatch, tmp_path) -> None:
    key_file = tmp_path / "key"
    key_file.write_text("sk-test\n")
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "https://gateway.test/v1")
    monkeypatch.setattr(litellm_client.settings, "litellm_api_key_file", str(key_file))

    def handler(request: Request) -> Response:
        assert request.url == "https://gateway.test/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer sk-test"
        payload = json.loads(request.content)
        assert payload["stream"] is True
        assert "model" not in payload
        assert payload["messages"][0]["role"] == "system"
        assert "runs" in payload["messages"][0]["content"]
        assert [message["content"] for message in payload["messages"][1:]] == ["Hello", "Hi", "Continue"]
        return Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=(
                b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n'
                b'data: {"choices":[{"delta":{"content":"world"}}]}\n\n'
                b"data: [DONE]\n\n"
            ),
        )

    async with AsyncClient(transport=MockTransport(handler)) as client:
        chunks, request_id = await chat_gateway.open_chat_stream(_request(), principal="owner", client=client)
        text = "".join([chunk async for chunk in chunks])

    assert text == "Hello world"
    assert request_id


@pytest.mark.asyncio
async def test_chat_names_the_missing_setting_with_a_503(monkeypatch) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "")

    with pytest.raises(chat_gateway.ChatGatewayError) as caught:
        await chat_gateway.open_chat_stream(_request(), principal="owner")

    assert caught.value.status_code == 503
    assert "LITELLM_BASE_URL" in caught.value.detail


@pytest.mark.asyncio
async def test_chat_keeps_the_proxy_rejection_text(monkeypatch) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "https://gateway.test/v1")
    monkeypatch.setattr(litellm_client.settings, "litellm_api_key_file", "")

    async with AsyncClient(transport=MockTransport(lambda r: Response(400, text="model not found"))) as client:
        with pytest.raises(chat_gateway.ChatGatewayError) as caught:
            await chat_gateway.open_chat_stream(_request(), principal="owner", client=client)

    assert "(400)" in caught.value.detail and "model not found" in caught.value.detail


@pytest.mark.asyncio
async def test_v1_route_returns_ai_sdk_plain_text_stream(monkeypatch) -> None:
    async def fake_stream(body: ChatRequest, *, principal: str):
        assert body.messages[-1].text_content() == "Continue"
        assert principal == "owner"

        async def chunks():
            yield "streamed "
            yield "reply"

        return chunks(), "trace-123"

    monkeypatch.setattr(chat, "open_chat_stream", fake_stream)
    app = FastAPI()
    app.include_router(chat.router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/v1/chat", json=_request().model_dump(mode="json"))

    assert response.status_code == 200
    assert response.text == "streamed reply"
    assert response.headers["x-horizon-model-route"] == "litellm"
    assert response.headers["x-request-id"] == "trace-123"


def test_public_chat_contract_has_no_framework_or_legacy_copilot_imports() -> None:
    root = Path(__file__).resolve().parents[1] / "app"
    sources = "\n".join(
        (root / relative).read_text(encoding="utf-8").lower()
        for relative in ("types/chat.py", "service/chat_gateway.py", "runtime/chat.py")
    )
    for forbidden in ("import agno", "import opencode", "import graphiti", "import surreal", "agentos"):
        assert forbidden not in sources
