"""Private Tauri stdio transport for the SAME FastAPI Unit API.

No TCP listener, no database credentials in JavaScript, no arbitrary shell or
filesystem RPC. One owner serves one request at a time. Original source files
remain read-only. EOF/shutdown closes the application-scoped database connection.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import contextlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import urlsplit

PROTOCOL = "container-studio.desktop/v1"
MAX_REQUEST_BYTES = 1024 * 1024
MAX_RESPONSE_BYTES = 24 * 1024 * 1024
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
# Explicit endpoint allowlist; never forward /docs, file paths or arbitrary URLs.
GET_PATHS = re.compile(
    r"/api/(?:health|settings|scan-roots|containers|packages|roster|findings|"
    r"platform/outbox|containers/[A-Za-z0-9_-]{1,128}(?:/manifest|/sidecars\.zip)?|"
    r"packages/[A-Za-z0-9_-]{1,128}(?:/manifest(?:\.yaml)?)?|"
    r"units/[A-Za-z0-9_-]{1,128}/bundle)\Z"
)
POST_PATHS = re.compile(r"/api/(?:scans|triage|platform/stage/[A-Za-z0-9_-]{1,128})\Z")


class ProtocolError(ValueError):
    pass


def validate_request(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) - {"id", "method", "path", "body"}:
        raise ProtocolError("Expected id, method, path and optional JSON body")
    rid = value.get("id")
    if not isinstance(rid, str) or not ID_PATTERN.fullmatch(rid):
        raise ProtocolError("Invalid request ID")
    method, path = value.get("method", "GET"), value.get("path")
    if method not in ("GET", "POST") or not isinstance(path, str) or len(path) > 8192:
        raise ProtocolError("Unsupported method or path")
    parts = urlsplit(path)
    if parts.scheme or parts.netloc or parts.fragment or "\\" in path:
        raise ProtocolError("Only relative Unit API paths are allowed")
    allowed = GET_PATHS if method == "GET" else POST_PATHS
    if not allowed.fullmatch(parts.path):
        raise ProtocolError("Endpoint not allowed through desktop transport")
    body = value.get("body")
    if body is not None and (method != "POST" or not isinstance(body, dict)):
        raise ProtocolError("Body must be an object on a POST request")
    return {"id": rid, "method": method, "path": path, "body": body}


def response_frame(rid: str | None, status: int, data: bytes, content_type: str) -> dict:
    if len(data) > MAX_RESPONSE_BYTES:
        status, data, content_type = 413, b'{"detail":"Desktop response too large; use CLI export"}', "application/json"
    return {"kind": "response", "id": rid, "status": status, "content_type": content_type,
            "body_b64": base64.b64encode(data).decode("ascii")}


def error_frame(rid: str | None, status: int, message: str) -> dict:
    return response_frame(rid, status, json.dumps({"detail": message}).encode("utf-8"), "application/json")


def emit(writer: BinaryIO, value: dict) -> None:
    writer.write(json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("utf-8") + b"\n")
    writer.flush()


async def serve_stdio(app: Any, reader: BinaryIO, writer: BinaryIO) -> None:
    """Inject streams/app for tests. HTTPX dispatches ASGI in-process, not TCP."""
    import httpx
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://unit-api.internal",
                                    follow_redirects=False) as client:
            emit(writer, {"kind": "ready", "protocol": PROTOCOL,
                          "database_ready": getattr(app.state, "database_error", None) is None,
                          "max_request_bytes": MAX_REQUEST_BYTES,
                          "protected_paths": getattr(app.state, "protected_paths", [])})
            while True:
                raw = await asyncio.to_thread(reader.readline, MAX_REQUEST_BYTES + 1)
                if not raw:
                    break
                if len(raw) > MAX_REQUEST_BYTES:
                    emit(writer, error_frame(None, 413, "Desktop request exceeds size limit; connection closed"))
                    break  # Do not treat the tail of an oversized frame as a new command.
                try:
                    request = json.loads(raw)
                except (ValueError, UnicodeDecodeError):
                    emit(writer, error_frame(None, 400, "Invalid JSON frame"))
                    continue
                if request == {"kind": "shutdown"}:
                    break
                rid = request.get("id") if isinstance(request, dict) else None
                rid = rid if isinstance(rid, str) and ID_PATTERN.fullmatch(rid) else None
                try:
                    request = validate_request(request)
                    response = await client.request(request["method"], request["path"],
                                                    json=request["body"] if request["method"] == "POST" else None)
                    emit(writer, response_frame(request["id"], response.status_code, response.content,
                                                response.headers.get("content-type", "application/octet-stream")))
                except ProtocolError as exc:
                    emit(writer, error_frame(rid, 400, str(exc)))
                except Exception:
                    # Do not leak credentials, source records or exception text.
                    # No automatic replay: a write might already have committed.
                    emit(writer, error_frame(rid, 500, "Backend request failed; outcome may be unknown. Inspect before retrying."))
    emit(writer, {"kind": "stopped", "protocol": PROTOCOL})


def main() -> int:
    parser = argparse.ArgumentParser(description="Container Studio private desktop sidecar")
    parser.add_argument("--stdio", action="store_true", help="Serve the private desktop protocol")
    parser.add_argument("--state-dir", type=Path, help="Tauri application data directory, not an export directory")
    args = parser.parse_args()
    if not args.stdio:
        parser.error("--stdio is required; this program does not start a network server")
    if args.state_dir:
        if not args.state_dir.is_absolute():
            parser.error("--state-dir must be an absolute directory")
        # Explicit operator configuration wins over Tauri's default location.
        os.environ.setdefault("CS_DATA_DIR", str(args.state_dir.resolve()))
    if sys.stdin is None or sys.stdout is None:
        raise SystemExit("The sidecar must be built with console/stdio support")
    reader, writer = sys.stdin.buffer, sys.stdout.buffer
    try:
        # Stdout is protocol-only, including while importing libraries.
        with contextlib.redirect_stdout(sys.stderr):
            from .api import create_app
            asyncio.run(serve_stdio(create_app(), reader, writer))
    except KeyboardInterrupt:
        return 130
    except Exception:
        emit(writer, {"kind": "fatal", "message": "Desktop backend failed to initialize or close. Run the diagnostic CLI."})
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
