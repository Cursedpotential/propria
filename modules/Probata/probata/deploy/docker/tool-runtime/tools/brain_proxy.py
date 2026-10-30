"""Fixed-loopback streaming transport for the complete native Brain API.

Authentication and tenant selection belong to Brain. This transport preserves the
caller's credentials and never creates a privileged service identity.
"""
import os
import anyio
from urllib.parse import unquote

from fastapi import APIRouter, HTTPException, Request
from starlette.background import BackgroundTask
from starlette.responses import StreamingResponse

router = APIRouter()
MAX_BODY_BYTES = 1024 * 1024
HOP_HEADERS = {b"connection", b"keep-alive", b"proxy-authenticate", b"proxy-authorization",
               b"te", b"trailer", b"transfer-encoding", b"upgrade", b"host"}


def transport_headers(raw):
    excluded = set(HOP_HEADERS)
    for name, value in raw:
        if name.lower() == b"connection":
            excluded.update(part.strip().lower() for part in value.split(b","))
    return [(name, value) for name, value in raw if name.lower() not in excluded]


def client_factory():
    # Keep the parser import path independent of optional Brain dependencies.
    import httpx
    return httpx.AsyncClient(timeout=httpx.Timeout(connect=5, write=15, read=300, pool=5),
                             follow_redirects=False, trust_env=False)


async def proxy(request: Request, native_path: str):
    if os.environ.get("BRAIN_RUNTIME_ENABLED", "false").lower() != "true":
        raise HTTPException(503, "Brain runtime is disabled")
    decoded = native_path
    for _ in range(3):
        decoded = unquote(decoded)
    if "\\" in decoded or any(part in {".", ".."} for part in decoded.split("/")):
        raise HTTPException(400, "Invalid native Brain path")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(413, "Brain request body exceeds 1 MiB")
    try:
        client = client_factory()
    except ImportError as exc:
        raise HTTPException(503, "Brain proxy transport is unavailable") from exc
    upstream = None
    closed = False

    async def close():
        nonlocal closed
        if not closed:
            closed = True
            # Starlette cancels the response task on client disconnect.
            # Shield resource release so cancellation cannot strand sockets.
            with anyio.CancelScope(shield=True):
                try:
                    if upstream is not None:
                        await upstream.aclose()
                finally:
                    await client.aclose()

    try:
        import httpx
        url = httpx.URL("http://127.0.0.1:8091").copy_with(
            path=native_path, query=request.scope.get("query_string", b""))
        outgoing = client.build_request(request.method, url,
                                        headers=transport_headers(request.headers.raw), content=bytes(body))
        upstream = await client.send(outgoing, stream=True)
    except BaseException as exc:
        await close()
        if isinstance(exc, httpx.TimeoutException):
            raise HTTPException(504, "Brain upstream timed out") from exc
        if isinstance(exc, httpx.HTTPError):
            raise HTTPException(502, "Brain upstream transport failed") from exc
        raise

    async def chunks():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await close()

    response = StreamingResponse(chunks(), status_code=upstream.status_code,
                                 background=BackgroundTask(close))
    response.raw_headers = transport_headers(upstream.headers.raw)
    return response


@router.api_route("/brain/v1/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def rest(request: Request, path: str):
    return await proxy(request, "/v1/" + path)


@router.api_route("/brain/mcp", methods=["GET", "HEAD", "POST", "DELETE", "OPTIONS"])
@router.api_route("/brain/mcp/{path:path}", methods=["GET", "HEAD", "POST", "DELETE", "OPTIONS"])
async def mcp(request: Request, path: str = ""):
    return await proxy(request, "/mcp" + ("/" + path if path else ""))


@router.api_route("/brain/health", methods=["GET", "HEAD"])
@router.api_route("/brain/ready", methods=["GET", "HEAD"])
async def health(request: Request):
    return await proxy(request, "/" + request.url.path.rsplit("/", 1)[-1])
