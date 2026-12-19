"""ASGI entry for an operator-installed package. One catalog, one process."""

import os, sys, secrets, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parent / "lib"), str(ROOT)]
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import adapter
from registry import RELEASE
from geo import server
from starlette.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware
from mcp.server.transport_security import TransportSecuritySettings

settings = adapter.registry_config()
if not settings.gateway_key_file or not settings.allowed_hosts:
    raise RuntimeError("Configure private gateway and transport settings")
key = Path(settings.gateway_key_file).read_text().strip()
if len(key) < 32:
    raise RuntimeError("Missing private gateway binding")
CARD = {
    "name": "Geospatial Intelligence",
    "version": RELEASE,
    "description": "Historical observation quality, cartography and spatial data operations",
    "capabilities": {
        "tools": {},
        "resources": {},
        "extensions": {"io.modelcontextprotocol/skills": {}},
    },
}
app = server.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        allowed_hosts=settings.allowed_hosts,
        allowed_origins=settings.allowed_origins,
    ),
)


async def authenticate(request, call_next):
    if request.method == "GET" and request.url.path == "/mcp/server-card":
        return JSONResponse(CARD, media_type="application/mcp-server-card+json")
    if not secrets.compare_digest(
        request.headers.get("authorization", "").encode(), ("Bearer " + key).encode()
    ):
        return Response(status_code=401)
    # ContextForge 1.1.3 looks for the extension during the legacy handshake.
    # SDK 2 strips the extensions field on 2025 wires despite serving the methods.
    if request.method == "POST" and request.url.path == "/mcp":
        try:
            message = await request.json()
        except ValueError:
            return Response(status_code=400)
        if isinstance(message, dict) and message.get("method") == "initialize":
            response = await call_next(request)
            if (
                response.status_code == 200
                and "application/json" in response.headers.get("content-type", "")
            ):
                body = json.loads(
                    b"".join([part async for part in response.body_iterator])
                )
                if "result" in body:
                    caps = body["result"]["capabilities"]
                    caps.setdefault("extensions", {})[
                        "io.modelcontextprotocol/skills"
                    ] = {}
                headers = {
                    k: v
                    for k, v in response.headers.items()
                    if k.lower() != "content-length"
                }
                return JSONResponse(body, headers=headers)
            return response
    return await call_next(request)


app.add_middleware(BaseHTTPMiddleware, dispatch=authenticate)
