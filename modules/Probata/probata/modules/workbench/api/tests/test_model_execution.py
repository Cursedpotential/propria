"""Contract tests for Workbench model execution through the LiteLLM proxy.

Byline: Codex · GPT-5 · 2026-08-16
Byline: Claude Code · Opus 5.5 · 2026-09-25 (empty/junk/invalid-JSON reply retry, 502/429 mapping, kimi-k3 mode by prompt size)
Byline: Claude Code · Opus 5.5 · 2026-10-31 (Agno retired: the proxy is an httpx transport the tests script)
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.runtime import auth
from app.service import classification as classification_module
from app.service import litellm_client, model_providers
from app.service.litellm_client import LlmError
from app.service.model_providers import require_model, run_classification, run_sentiment
from app.service.model_replies import ModelReplyError
from app.service.nim_kimi import KIMI_K3_MODEL_ID, SHORT_PROMPT_CHARS
from app.service import nim_kimi
from app.types.classification import ProviderName
from main import app

VALID = '{"category":"legal","confidence":0.8,"reasoning":"filing"}'


def _completion(content: str | None) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": content}}]})


class Proxy:
    """A scripted LiteLLM proxy: one reply per call, every request body recorded."""

    def __init__(self, contents: list[str | None]) -> None:
        self._contents = list(contents)
        self.bodies: list[dict[str, Any]] = []
        self.headers: list[httpx.Headers] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.bodies.append(json.loads(request.content))
        self.headers.append(request.headers)
        return _completion(self._contents.pop(0))


@pytest.fixture
def proxy(monkeypatch: pytest.MonkeyPatch):
    """Point the client at a scripted proxy; returns a function that installs the reply script."""
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "http://litellm.test/v1")
    monkeypatch.setattr(litellm_client.settings, "litellm_api_key_file", "")
    monkeypatch.setattr(litellm_client, "RETRY_DELAYS", (0.0, 0.0, 0.0))
    real_client = httpx.AsyncClient

    def install(contents: list[str | None]) -> Proxy:
        script = Proxy(contents)
        monkeypatch.setattr(
            litellm_client.httpx,
            "AsyncClient",
            lambda *args, **kwargs: real_client(transport=httpx.MockTransport(script), **{k: v for k, v in kwargs.items() if k != "transport"}),
        )
        return script

    return install


def test_classification_posts_openai_chat_completions_to_the_proxy(proxy) -> None:
    script = proxy([VALID])

    result = asyncio.run(
        run_classification("m1", "Motion for parenting time", ["legal", "other"], temperature=0.2, max_tokens=321)
    )

    assert result[:3] == ("legal", 0.8, "filing")
    body = script.bodies[0]
    assert (body["model"], body["temperature"], body["max_tokens"]) == ("m1", 0.2, 321)
    assert [message["role"] for message in body["messages"]] == ["system", "user"]
    assert "response_format" not in body


def test_sentiment_reads_the_structured_reply(proxy) -> None:
    script = proxy(['{"sentiment":"mixed","score":0.1,"emotions":{"trust":0.4},"reasoning":"conflicted"}'])

    result = asyncio.run(run_sentiment("m1", "I want to trust this but remain worried.", temperature=0.1, max_tokens=222))

    assert result[:4] == ("mixed", 0.1, {"trust": 0.4}, "conflicted")
    assert (script.bodies[0]["temperature"], script.bodies[0]["max_tokens"]) == (0.1, 222)


def test_api_key_file_becomes_a_bearer_header_and_is_read_per_call(proxy, tmp_path, monkeypatch) -> None:
    script = proxy([VALID, VALID])
    key_file = tmp_path / "key"
    monkeypatch.setattr(litellm_client.settings, "litellm_api_key_file", str(key_file))
    key_file.write_text("sk-one\n")
    asyncio.run(run_classification("m1", "Motion", ["legal"]))
    key_file.write_text("sk-two\n")
    asyncio.run(run_classification("m1", "Motion", ["legal"]))
    assert [h["authorization"] for h in script.headers] == ["Bearer sk-one", "Bearer sk-two"]


def test_unreadable_key_file_and_missing_base_url_say_what_to_set(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "")
    with pytest.raises(LlmError) as missing:
        asyncio.run(run_classification("m1", "Motion", ["legal"]))
    assert missing.value.status_code == 503 and "LITELLM_BASE_URL" in missing.value.detail

    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "http://litellm.test/v1")
    monkeypatch.setattr(litellm_client.settings, "litellm_api_key_file", str(tmp_path / "absent"))
    with pytest.raises(LlmError) as unreadable:
        asyncio.run(run_classification("m1", "Motion", ["legal"]))
    assert "LITELLM_API_KEY_FILE" in unreadable.value.detail and "absent" in unreadable.value.detail


def test_empty_reply_is_retried_once(proxy) -> None:
    script = proxy(["", VALID])
    result = asyncio.run(run_classification("m1", "Motion", ["legal", "other"]))
    assert result[:3] == ("legal", 0.8, "filing")
    assert len(script.bodies) == 2


def test_two_empty_replies_raise_an_error_naming_the_model(proxy) -> None:
    proxy([None, "  "])
    with pytest.raises(ModelReplyError) as caught:
        asyncio.run(run_classification(KIMI_K3_MODEL_ID, "Motion", ["legal", "other"]))
    assert KIMI_K3_MODEL_ID in str(caught.value)
    assert "empty reply" in str(caught.value)


def test_invalid_json_never_falls_back_to_the_first_category(proxy) -> None:
    script = proxy(["It is probably legal.", '{"confidence": 0.9}'])
    with pytest.raises(ModelReplyError) as caught:
        asyncio.run(run_classification("m1", "Motion", ["legal", "other"]))
    assert "invalid JSON reply" in str(caught.value)
    assert len(script.bodies) == 2


def test_junk_reply_is_retried_and_named_when_it_repeats(proxy) -> None:
    junk = "!" * 32  # the kimi-k3-on-NIM signature measured 2026-09-25
    proxy([junk, VALID])
    assert asyncio.run(run_classification("m1", "Motion", ["legal", "other"]))[0] == "legal"
    proxy([junk, junk])
    with pytest.raises(ModelReplyError) as caught:
        asyncio.run(run_classification("m1", "Motion", ["legal", "other"]))
    assert "junk reply (32 x '!')" in str(caught.value)


def test_sentiment_label_outside_the_set_is_an_error_not_neutral(proxy) -> None:
    bad = '{"sentiment":"ecstatic","score":0.9,"emotions":{},"reasoning":"x"}'
    proxy([bad, bad])
    with pytest.raises(ModelReplyError):
        asyncio.run(run_sentiment("m1", "Great news"))


def test_each_attempt_logs_one_line_without_prompt_text(proxy, caplog: pytest.LogCaptureFixture) -> None:
    private = "PRIVATE-CASE-TEXT-7731"
    caplog.set_level(logging.INFO, logger="app.service.model_replies")
    proxy(["!" * 32, VALID])
    asyncio.run(run_classification("m1", private, ["legal", "other"]))
    lines = [r.getMessage() for r in caplog.records if r.name == "app.service.model_replies"]
    assert len(lines) == 2
    assert lines[0].startswith("model attempt model=m1 mode=first try prompt_chars=")
    assert "outcome=junk latency_ms=" in lines[0]
    assert "mode=retry" in lines[1] and "outcome=ok" in lines[1]
    assert all(private not in line and "legal" not in line for line in lines)


def test_a_proxy_error_is_logged_then_raised_with_its_own_text(monkeypatch, caplog: pytest.LogCaptureFixture) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "http://litellm.test/v1")
    monkeypatch.setattr(litellm_client, "RETRY_DELAYS", (0.0, 0.0, 0.0))
    seen = []
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(429, text="Rate limit reached for kimi")

    monkeypatch.setattr(litellm_client.httpx, "AsyncClient", lambda *a, **k: real_client(transport=httpx.MockTransport(handler)))
    caplog.set_level(logging.INFO, logger="app.service.model_replies")
    with pytest.raises(LlmError) as caught:
        asyncio.run(run_classification(KIMI_K3_MODEL_ID, "Motion", ["legal", "other"]))
    assert caught.value.status_code == 429
    assert KIMI_K3_MODEL_ID in caught.value.detail and "Rate limit reached for kimi" in caught.value.detail
    assert len(seen) == 4  # first call plus three backed-off retries
    lines = [r.getMessage() for r in caplog.records if r.name == "app.service.model_replies"]
    assert len(lines) == 1 and "outcome=error (LlmError)" in lines[0]


def test_a_rejected_request_keeps_the_proxy_status_text(monkeypatch) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "http://litellm.test/v1")
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        litellm_client.httpx,
        "AsyncClient",
        lambda *a, **k: real_client(transport=httpx.MockTransport(lambda r: httpx.Response(401, text="invalid api key"))),
    )
    with pytest.raises(LlmError) as caught:
        asyncio.run(run_classification("m1", "Motion", ["legal"]))
    assert caught.value.status_code == 502
    assert "(401)" in caught.value.detail and "invalid api key" in caught.value.detail


def test_kimi_k3_picks_the_thinking_mode_by_prompt_size(proxy) -> None:
    assert nim_kimi.json_mode(KIMI_K3_MODEL_ID) == {"type": "json_object"}
    assert nim_kimi.json_mode("other-model") is None

    def plan(chars: int) -> list[tuple[str, Any]]:
        return nim_kimi.attempts(KIMI_K3_MODEL_ID, [{"role": "user", "content": "x" * chars}])

    short, long = plan(1_000), plan(SHORT_PROMPT_CHARS + 1)
    assert [label for label, _ in short] == ["thinking off", "thinking on"]
    assert [label for label, _ in long] == ["thinking on", "thinking on again"]  # owner 2026-09-26 option B
    assert [extra["chat_template_kwargs"]["thinking"] for _, extra in short] == [False, True]

    script = proxy(["!" * 32, VALID])
    asyncio.run(run_classification(f"nvidia_nim/{KIMI_K3_MODEL_ID}", "Motion", ["legal", "other"]))
    assert [body["chat_template_kwargs"] for body in script.bodies] == [{"thinking": False}, {"thinking": True}]
    assert all(body["response_format"] == {"type": "json_object"} for body in script.bodies)


def test_other_models_retry_as_themselves_without_json_mode() -> None:
    assert nim_kimi.attempts("other-model", []) == [("first try", None), ("retry", None)]


def test_provider_picks_a_default_model_and_an_explicit_model_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DEFAULT_MODEL_ID", "NVIDIA_MODEL_ID", "OLLAMA_MODEL_ID"):
        monkeypatch.delenv(name, raising=False)
    assert require_model(ProviderName.NVIDIA) == model_providers.LITELLM_DEFAULT_ROUTE == "default"
    assert require_model(ProviderName.NVIDIA, "custom") == "custom"
    with pytest.raises(ValueError, match="OLLAMA_MODEL_ID"):
        require_model(ProviderName.OLLAMA)
    assert set(model_providers.list_available_providers().values()) <= {True, False}


def _client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(auth.settings, "trusted_auth_proxy_cidrs", "10.0.0.0/8")
    monkeypatch.setattr(auth.settings, "tailnet_auth_bypass_enabled", False)
    return TestClient(app, client=("10.1.2.3", 50000))


_AUTH = {"X-authentik-uid": "user-123", "X-authentik-username": "owner@example.test"}


def test_model_reply_error_is_a_502_naming_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_classify(_request: Any) -> Any:
        raise ModelReplyError(
            f"Model '{KIMI_K3_MODEL_ID}' gave no usable reply in 2 attempts "
            "(thinking off: junk reply (32 x '!'); thinking on: empty reply)."
        )

    monkeypatch.setattr(classification_module.classification_service, "classify", failing_classify)
    response = _client(monkeypatch).post(
        "/api/classification/classify", json={"text": "Motion", "categories": ["legal", "other"]}, headers=_AUTH
    )
    assert response.status_code == 502
    assert KIMI_K3_MODEL_ID in response.json()["detail"]
    assert "empty reply" in response.json()["detail"]


def test_proxy_rate_limit_is_a_429_naming_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    async def rate_limited(_request: Any) -> Any:
        raise LlmError(f"LiteLLM rate-limited the request for model '{KIMI_K3_MODEL_ID}' after retries with backoff", 429)

    monkeypatch.setattr(classification_module.classification_service, "classify", rate_limited)
    response = _client(monkeypatch).post(
        "/api/classification/classify", json={"text": "Motion", "categories": ["legal", "other"]}, headers=_AUTH
    )
    assert response.status_code == 429
    assert KIMI_K3_MODEL_ID in response.json()["detail"]


def test_a_missing_proxy_is_a_503_that_names_the_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(litellm_client.settings, "litellm_base_url", "")
    monkeypatch.setenv("DEFAULT_MODEL_ID", "m1")
    response = _client(monkeypatch).post(
        "/api/classification/classify", json={"text": "Motion", "categories": ["legal", "other"]}, headers=_AUTH
    )
    assert response.status_code == 503
    assert "LITELLM_BASE_URL" in response.json()["detail"]
