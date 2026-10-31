"""Real HTTPX scope transport contracts; no live secrets, sockets or mutations.

Byline: Codex · GPT-6.1-Sol · 2026-10-06.
"""

import asyncio
import json
import time

import httpx
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.config import settings
from app.service import case_scope
from app.service.proffer_errors import ProfferError

MATTER = "11111111-1111-4111-8111-111111111111"
COURT = "22222222-2222-4222-8222-222222222222"
TOKEN = "synthetic-token-" + "x" * 32
CLIENT = httpx.AsyncClient


class Bytes(httpx.AsyncByteStream):
    """Yield controlled upstream chunks and record closure without socket I/O."""

    def __init__(self, chunks, delay=0):
        self.chunks, self.delay, self.reads, self.closed = chunks, delay, 0, False

    async def __aiter__(self):
        for chunk in self.chunks:
            if self.delay:
                await asyncio.sleep(self.delay)
            self.reads += 1
            yield chunk

    async def aclose(self):
        self.closed = True


def header(mode="LIVE"):
    return {"mode": mode, "matter": {"id": MATTER}, "court_case": {"id": COURT, "matter_id": MATTER}}


@pytest.fixture(autouse=True)
def configured(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "proffer_matter_id", MATTER)
    monkeypatch.setattr(settings, "proffer_court_case_id", COURT)
    monkeypatch.setattr(settings, "proffer_starter_url", "http://starter.private:8000")


def transport(monkeypatch, handler):
    calls = []

    def factory(**kwargs):
        calls.append(kwargs)
        return CLIENT(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(case_scope.httpx, "AsyncClient", factory)
    return calls


def test_private_scope_read_excludes_environment_proxies_and_is_fresh(monkeypatch):
    mode = "LIVE"
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.setenv(key, "http://untrusted-proxy.invalid:9999")
    monkeypatch.setenv("NO_PROXY", "")
    monkeypatch.setenv("SSL_CERT_FILE", "/nonexistent/untrusted-cert")
    monkeypatch.setattr(CLIENT, "_init_proxy_transport", lambda *_a, **_k: pytest.fail("no proxy may be initialized"))
    requests = []
    streams = []

    def upstream(request):
        requests.append(request)
        assert str(request.url) == f"http://starter.private:8000/case-identity/scope?mode={mode}"
        assert request.method == "GET"
        assert "authorization" not in request.headers  # no internal service token
        assert request.headers["accept-encoding"] == "identity"
        stream = Bytes([json.dumps(header(mode)).encode()])
        streams.append(stream)
        return httpx.Response(200, stream=stream)

    options = transport(monkeypatch, upstream)
    for _ in range(2):
        asyncio.run(case_scope.verify_case_scope())
    assert len(requests) == len(options) == 2
    assert all(option == {"timeout": 5.0, "trust_env": False, "follow_redirects": False} for option in options)
    assert all(stream.closed for stream in streams)


@pytest.mark.parametrize("headers", [{"content-encoding": "gzip"}])
def test_compression_is_rejected_before_reading_the_body(monkeypatch, headers):
    stream = Bytes([b"compressed body"])
    transport(monkeypatch, lambda _: httpx.Response(200, headers=headers, stream=stream))
    with pytest.raises(ProfferError) as denied:
        asyncio.run(case_scope.verify_case_scope())
    assert denied.value.status_code == 502
    assert stream.reads == 0 and stream.closed


@pytest.mark.parametrize("status", [201, 301, 302, 307, 308, 401, 500])
def test_non_200_is_denied_without_redirect_body_read_or_bearer_forwarding(monkeypatch, status):
    requests = []
    stream = Bytes([TOKEN.encode()])

    def upstream(request):
        requests.append(request)
        return httpx.Response(status, headers={"location": "http://untrusted-target.invalid"}, stream=stream)

    transport(monkeypatch, upstream)
    with pytest.raises(ProfferError) as denied:
        asyncio.run(case_scope.verify_case_scope())
    assert denied.value.status_code == 503
    assert str(status) in denied.value.detail
    assert len(requests) == 1 and requests[0].url.host == "starter.private"
    assert stream.reads == 0 and stream.closed


@pytest.mark.parametrize("raw", [b'{"mode":"DEV","mode":"LIVE"}',
                                 b'{"matter":{"id":"foreign","id":"approved"}}',
                                 b"not-json", b"[]", b"\xff", b"{" * 2000])
def test_ambiguous_or_invalid_json_fails_closed(monkeypatch, raw):
    stream = Bytes([raw])
    transport(monkeypatch, lambda _: httpx.Response(200, stream=stream))
    with pytest.raises(ProfferError) as denied:
        asyncio.run(case_scope.verify_case_scope())
    assert denied.value.status_code == 502
    assert stream.closed


@pytest.mark.parametrize("deadline", [0.08, 5.0])
def test_total_deadline_stops_dripping_response_and_closes_stream(monkeypatch, deadline):
    # Each chunk arrives inside the read-inactivity budget, but total duration exceeds it.
    monkeypatch.setattr(case_scope, "_TIMEOUT_SECONDS", deadline)
    stream = Bytes([b" "] * 100, delay=deadline / 4)
    transport(monkeypatch, lambda _: httpx.Response(200, stream=stream))
    started = time.monotonic()
    with pytest.raises(ProfferError) as denied:
        asyncio.run(case_scope.verify_case_scope())
    assert denied.value.status_code == 503
    assert deadline <= time.monotonic() - started < deadline + 0.5
    assert 0 < stream.reads < 100 and stream.closed


@pytest.mark.parametrize("url", ["", "ftp://starter", "http://user:password@starter", "http://starter?",
                                "http://starter#", "http://starter?q=1", "http://starter/#fragment",
                                "http://starter:99999", "http://starter:0", "http://starter\\evil", "http://%73tarter",
                                "http://starter\n", "http://starter/path with space"])
def test_invalid_url_is_denied_before_auth_or_network(monkeypatch, url):
    monkeypatch.setattr(settings, "proffer_starter_url", url)
    monkeypatch.setattr(case_scope.httpx, "AsyncClient", lambda **_: pytest.fail("must not open client"))
    with pytest.raises(ProfferError) as denied:
        asyncio.run(case_scope.verify_case_scope())
    assert denied.value.status_code == 503
    assert "password" not in str(denied.value)


@pytest.mark.parametrize("field,value", [("proffer_matter_id", ""),
                                         ("proffer_court_case_id", "cafebabe-cafe-babe-cafe-babecafebabe")])
def test_bad_case_config_precedes_network(monkeypatch, field, value):
    if field:
        monkeypatch.setattr(settings, field, value)
        monkeypatch.setattr(settings, "proffer_real_matter_id", "")
        monkeypatch.setattr(settings, "proffer_real_court_case_id", "")
    monkeypatch.setattr(case_scope.httpx, "AsyncClient", lambda **_: pytest.fail("must not open client"))
    with pytest.raises(ProfferError):
        asyncio.run(case_scope.verify_case_scope())


@pytest.mark.parametrize("failure", ["redirect", "duplicate", "timeout", "network", "foreign-parent"])
def test_failed_scope_transport_cannot_dispatch_downstream_mutation(monkeypatch, failure):
    monkeypatch.setattr(case_scope, "_TIMEOUT_SECONDS", 0.08)
    requests, mutations = [], []

    def upstream(request):
        requests.append(request)
        if failure == "network":
            raise httpx.ReadError("private URL " + TOKEN)
        payload = header()
        payload["court_case"]["matter_id"] = "foreign" if failure == "foreign-parent" else MATTER
        raw = b'{"mode":"DEV","mode":"LIVE"}' if failure == "duplicate" else json.dumps(payload).encode()
        stream = Bytes([raw], delay=0.2 if failure == "timeout" else 0)
        return httpx.Response(302 if failure == "redirect" else 200, stream=stream)

    transport(monkeypatch, upstream)
    app = FastAPI()

    @app.post("/mutate")
    async def mutation():
        try:
            await case_scope.verify_case_scope()
        except ProfferError as error:
            raise HTTPException(error.status_code, error.detail) from None
        mutations.append("ran")
        return {}

    response = TestClient(app).post("/mutate")
    assert response.status_code in {502, 503}
    assert len(requests) == 1 and mutations == []
    assert response.json()["detail"]  # the real reason reaches the caller
