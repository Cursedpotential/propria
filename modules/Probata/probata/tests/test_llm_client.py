"""server/core/llm.py against a real local OpenAI-compatible HTTP server (no mocks)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from server.core import llm


class _Proxy(BaseHTTPRequestHandler):
    seen: list[dict] = []

    def do_POST(self) -> None:  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Proxy.seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if body["model"] == "boom":
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"upstream exploded")
            return
        if self.path.endswith("/embeddings"):
            payload = {"data": [{"index": i, "embedding": [float(i)]} for i in reversed(range(len(body["input"])))]}
        else:
            payload = {"choices": [{"message": {"content": "hello"}}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    def log_message(self, *_args) -> None:
        return


@pytest.fixture
def proxy(monkeypatch, tmp_path):
    server = HTTPServer(("127.0.0.1", 0), _Proxy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    key = tmp_path / "key"
    key.write_text("secret-key\n")
    monkeypatch.setenv("LITELLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1/")
    monkeypatch.setenv("LITELLM_API_KEY_FILE", str(key))
    _Proxy.seen.clear()
    yield
    server.shutdown()


def test_chat_sends_bearer_and_returns_text(proxy):
    assert llm.chat("m", [{"role": "user", "content": "hi"}], temperature=0) == "hello"
    call = _Proxy.seen[-1]
    assert call["path"] == "/v1/chat/completions"
    assert call["auth"] == "Bearer secret-key"
    assert call["body"]["temperature"] == 0


def test_embed_returns_vectors_in_input_order(proxy):
    assert llm.embed("e", ["a", "b", "c"]) == [[0.0], [1.0], [2.0]]


def test_proxy_error_is_raised_with_status_and_body(proxy):
    with pytest.raises(llm.LLMError, match="500.*upstream exploded"):
        llm.chat("boom", [])


def test_missing_base_url_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    with pytest.raises(llm.LLMError, match="LITELLM_BASE_URL is not set"):
        llm.chat("m", [])
