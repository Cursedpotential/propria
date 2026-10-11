"""Synthetic contracts for retained-upload metadata and bounded streaming."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from app.service import upload_inspection as inspection
from app.service.proffer_errors import ProfferError


SHA256 = "a" * 64


class TrackingStream(httpx.AsyncByteStream):
    """Yield supplied chunks and record whether transport cleanup closed the body."""

    def __init__(self, chunks: list[bytes]):
        self.chunks = chunks
        self.closed = False
        self.iterated = False

    async def __aiter__(self):
        self.iterated = True
        for chunk in self.chunks:
            yield chunk

    async def aclose(self):
        self.closed = True


def _run(coro):
    return asyncio.run(coro)


def _configure(monkeypatch, handler):
    monkeypatch.setattr(inspection.settings, "proffer_starter_url", "https://starter.invalid")
    monkeypatch.setattr(inspection, "_service_authorization_headers", lambda: {"Authorization": "Bearer synthetic"})
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: _ORIGINAL_ASYNC_CLIENT(transport=httpx.MockTransport(handler), **kwargs))


_ORIGINAL_ASYNC_CLIENT = httpx.AsyncClient


def test_metadata_uses_head_and_reads_no_body(monkeypatch):
    stream = TrackingStream([b"must not be read"])

    def respond(request):
        assert request.method == "HEAD"
        assert request.headers["if-match"] == f'"{SHA256}"'
        assert request.headers["authorization"] == "Bearer synthetic"
        return httpx.Response(200, headers={"ETag": f'"{SHA256}"', "Content-Length": "5"}, stream=stream)

    _configure(monkeypatch, respond)
    descriptor = _run(inspection.inspect_retained_upload(SHA256, 5, "scan.pdf", mode="DEV"))
    assert descriptor == {
        "sha256": SHA256,
        "byte_length": 5,
        "name": "scan.pdf",
        "content_type": "application/pdf",
        "preview_kind": "pdf",
        "preview_url": f"/api/proffer/upload-content?sha256={SHA256}&expected_byte_length=5&name=scan.pdf",
        "etag": f'"{SHA256}"',
    }
    assert not stream.iterated
    assert stream.closed


@pytest.mark.parametrize(
    "headers,length,message",
    [
        ({"ETag": f'"{SHA256}"', "Content-Length": "4"}, 5, "length"),
        ({"ETag": '"' + "b" * 64 + '"', "Content-Length": "5"}, 5, "digest"),
        ({"ETag": f'"{SHA256}"'}, 5, "metadata"),
    ],
)
def test_metadata_mismatches_fail_closed(monkeypatch, headers, length, message):
    _configure(monkeypatch, lambda request: httpx.Response(200, headers=headers))
    with pytest.raises(ProfferError, match=message):
        _run(inspection.inspect_retained_upload(SHA256, length, "file.txt", mode="LIVE"))


@pytest.mark.parametrize("value", ["bytes=0-1,4-5", "bytes=-0", "bytes=", "items=1-2", "bytes=4-3"])
def test_range_rejects_malformed_multiple_and_invalid(value):
    with pytest.raises(ProfferError):
        inspection._requested_range(value, 10)


@pytest.mark.parametrize(
    "header,forwarded,length,content_range",
    [
        ("bytes=0-", "bytes=0-9", 10, "bytes 0-9/10"),
        ("bytes=-4", "bytes=6-9", 4, "bytes 6-9/10"),
        ("bytes=4-99", "bytes=4-9", 6, "bytes 4-9/10"),
    ],
)
def test_range_normalizes_open_suffix_and_clamped_forms(header, forwarded, length, content_range):
    assert inspection._requested_range(header, 10) == (forwarded, length, content_range)


def test_range_stream_checks_exact_206_and_closes(monkeypatch):
    stream = TrackingStream([b"ab", b"cd"])

    def respond(request):
        assert request.method == "GET"
        assert request.headers["range"] == "bytes=2-5"
        assert request.headers["if-match"] == f'"{SHA256}"'
        return httpx.Response(
            206,
            headers={"ETag": f'"{SHA256}"', "Content-Length": "4", "Content-Range": "bytes 2-5/10"},
            stream=stream,
        )

    _configure(monkeypatch, respond)

    async def exercise():
        client, response, metadata = await inspection.open_retained_upload_content(SHA256, 10, "clip.mp4", "bytes=2-5")
        assert metadata["status_code"] == 206
        assert metadata["content_type"] == "video/mp4"
        captured = [chunk async for chunk in inspection.stream_retained_upload_content(response, 4)]
        await client.aclose()
        assert stream.closed
        assert b"".join(captured) == b"abcd"

    _run(exercise())


def test_redirect_is_rejected_and_response_stream_closed(monkeypatch):
    stream = TrackingStream([])
    _configure(monkeypatch, lambda request: httpx.Response(307, headers={"Location": "https://elsewhere.invalid"}, stream=stream))

    with pytest.raises(ProfferError):
        _run(inspection.open_retained_upload_content(SHA256, 0, "file.bin", None))
    assert stream.closed


def test_unconfigured_and_unreachable_services_fail_without_redirecting(monkeypatch):
    monkeypatch.setattr(inspection.settings, "proffer_starter_url", "")
    with pytest.raises(ProfferError, match="not configured"):
        _run(inspection.inspect_retained_upload(SHA256, 0, "file.txt", mode="LIVE"))

    def unreachable(request):
        raise httpx.ConnectError("synthetic failure", request=request)

    _configure(monkeypatch, unreachable)
    with pytest.raises(ProfferError, match="unreachable"):
        _run(inspection.open_retained_upload_content(SHA256, 0, "file.txt", None))


def test_textual_html_is_served_as_inert_plain_text():
    assert inspection._MIME_BY_EXTENSION[".html"] == ("text", "text/plain; charset=utf-8")
    assert ".svg" not in inspection._MIME_BY_EXTENSION


def test_truncated_stream_fails_and_closes():
    stream = TrackingStream([b"short"])
    response = httpx.Response(200, stream=stream)

    async def exercise():
        with pytest.raises(RuntimeError, match="before its declared length"):
            async for _ in inspection.stream_retained_upload_content(response, 10):
                pass
        assert stream.closed

    _run(exercise())


def test_stream_overrun_and_consumer_cancellation_both_close():
    overrun_stream = TrackingStream([b"more than declared"])
    overrun_response = httpx.Response(200, stream=overrun_stream)
    cancelled_stream = TrackingStream([b"one", b"two"])
    cancelled_response = httpx.Response(200, stream=cancelled_stream)

    async def exercise():
        with pytest.raises(RuntimeError, match="exceeded its declared length"):
            async for _ in inspection.stream_retained_upload_content(overrun_response, 3):
                pass
        iterator = inspection.stream_retained_upload_content(cancelled_response, 20)
        assert await anext(iterator) == b"onetwo"
        await iterator.aclose()
        assert overrun_stream.closed and cancelled_stream.closed

    _run(exercise())


@pytest.mark.parametrize(
    "headers",
    [
        {"ETag": f'"{SHA256}"', "Content-Length": "3", "Content-Range": "bytes 0-2/3"},
        {"ETag": f'"{SHA256}"', "Content-Length": "3", "Content-Encoding": "gzip"},
    ],
)
def test_full_response_rejects_partial_or_encoded_content(monkeypatch, headers):
    stream = TrackingStream([])
    _configure(monkeypatch, lambda request: httpx.Response(200, headers=headers, stream=stream))
    with pytest.raises(ProfferError):
        _run(inspection.open_retained_upload_content(SHA256, 3, "file.bin", None))
    assert stream.closed
