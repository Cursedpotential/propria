import os
import unittest
from unittest.mock import patch

import httpx
from fastapi import FastAPI
import brain_proxy


class BytesStream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.closed = False
    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk
    async def aclose(self):
        self.closed = True


class BrainProxyTests(unittest.IsolatedAsyncioTestCase):
    async def call(self, handler, path, method="GET", **kwargs):
        app = FastAPI(); app.include_router(brain_proxy.router)
        stream_client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.dict(os.environ, {"BRAIN_RUNTIME_ENABLED": "true"}), patch.object(brain_proxy, "client_factory", return_value=stream_client):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://facade") as caller:
                response = await caller.request(method, path, **kwargs)
        self.assertTrue(stream_client.is_closed)
        return response

    async def test_auth_tenant_protocol_headers_status_and_body(self):
        def upstream(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:8091/mcp/real_tenant?x=1")
            self.assertEqual(request.headers["authorization"], "Bearer caller")
            self.assertEqual(request.headers["mcp-session-id"], "session")
            self.assertEqual(request.headers["mcp-protocol-version"], "2025-03-26")
            self.assertNotIn("x-remove", request.headers)
            return httpx.Response(403, headers=[("set-cookie","a=1"),("set-cookie","b=2")], stream=BytesStream([b"native denied"]))
        response = await self.call(upstream, "/brain/mcp/real_tenant?x=1", "POST", content=b"{}",
                                   headers={"Authorization":"Bearer caller", "Mcp-Session-Id":"session",
                                            "Mcp-Protocol-Version":"2025-03-26", "Connection":"x-remove", "X-Remove":"secret"})
        self.assertEqual(response.status_code,403)
        self.assertEqual(response.content,b"native denied")
        self.assertEqual(response.headers.get_list("set-cookie"),["a=1","b=2"])

    async def test_sse_stream_and_cleanup(self):
        stream=BytesStream([b"event: message\n",b"data: native\n\n"])
        response=await self.call(lambda _:httpx.Response(200,headers={"Content-Type":"text/event-stream"},stream=stream), "/brain/mcp")
        self.assertEqual(response.content,b"event: message\ndata: native\n\n")
        self.assertTrue(stream.closed)
        self.assertEqual(response.headers["content-type"],"text/event-stream")

    async def test_stream_error_closes_upstream_and_client(self):
        class BrokenStream(BytesStream):
            async def __aiter__(self):
                yield b"first"
                raise httpx.ReadError("stream interrupted")
        stream=BrokenStream([])
        app=FastAPI();app.include_router(brain_proxy.router)
        upstream=httpx.AsyncClient(transport=httpx.MockTransport(
            lambda _:httpx.Response(200,stream=stream)))
        with patch.dict(os.environ,{"BRAIN_RUNTIME_ENABLED":"true"}),patch.object(brain_proxy,"client_factory",return_value=upstream):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://facade") as caller:
                with self.assertRaises(httpx.ReadError):
                    await caller.get("/brain/mcp")
        self.assertTrue(stream.closed)
        self.assertTrue(upstream.is_closed)

    async def test_transport_failure_and_timeout(self):
        for error,status in [(httpx.ConnectError("down"),502),(httpx.ReadTimeout("slow"),504)]:
            def fail(_):raise error
            response=await self.call(fail,"/brain/v1/search")
            self.assertEqual(response.status_code,status)

    async def test_disabled_never_contacts_upstream(self):
        app=FastAPI();app.include_router(brain_proxy.router)
        with patch.dict(os.environ,{"BRAIN_RUNTIME_ENABLED":"false"}),patch.object(brain_proxy,"client_factory") as factory:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://facade") as caller:
                response=await caller.get("/brain/health")
            factory.assert_not_called()
        self.assertEqual(response.status_code,503)

    async def test_oversize_and_traversal_fail_before_upstream(self):
        app=FastAPI();app.include_router(brain_proxy.router)
        with patch.dict(os.environ,{"BRAIN_RUNTIME_ENABLED":"true"}),patch.object(brain_proxy,"client_factory") as factory:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://facade") as caller:
                response=await caller.post("/brain/v1/ingest",content=b"x"*(1024*1024+1))
                self.assertEqual(response.status_code,413)
                response=await caller.get("/brain/v1/%252e%252e/admin")
                self.assertEqual(response.status_code,400)
            factory.assert_not_called()

if __name__ == "__main__": unittest.main()
