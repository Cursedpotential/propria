"""Expose hosted SurrealFS files to the owner's existing OpenList storage browser.

Inputs: authenticated WebDAV reads. Outputs: folder properties and original stored
payloads. Effects: database reads only. Use this owner-wide administrative view for
OpenList; case-scoped workspace APIs remain the interface for case applications.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from email.utils import format_datetime
from urllib.parse import quote
from xml.etree import ElementTree as ET

from fastapi import APIRouter, HTTPException, Request, Response

PREFIX = "/surrealfs-dav"
MAX_BYTES = 32 * 1024 * 1024
DAV = "{DAV:}"
router = APIRouter(include_in_schema=False)


def openlist_password() -> str:
    """Derive a read-only connector credential from the existing mounted secret.

    Inputs: existing server-held workspace secret. Output: domain-separated token.
    Effects: bounded secret-file read; never returns the workspace service token.
    """
    from .surrealfs_api import workspace_secret

    token = workspace_secret("PROPRIA_WORKSPACE_SERVICE_TOKEN_FILE")
    return hmac.new(token.encode(), b"propria-surrealfs-openlist-read-v1", hashlib.sha256).hexdigest()


def authenticate(request: Request) -> None:
    """Verify the dedicated OpenList Basic credential before any database access."""
    try:
        scheme, encoded = request.headers.get("authorization", "").split(" ", 1)
        user, password = base64.b64decode(encoded, validate=True).decode().split(":", 1)
        valid = scheme.lower() == "basic" and user == "openlist"
        valid = hmac.compare_digest(password, openlist_password()) and valid
    except (ValueError, UnicodeError, binascii.Error):
        valid = False
    if not valid:
        raise HTTPException(401, "OpenList connector authentication required", headers={"WWW-Authenticate": 'Basic realm="SurrealFS"'})


@asynccontextmanager
async def open_filesystem():
    """Open the existing hosted database for a credential-protected owner-wide read.

    Inputs: server configuration only. Output: installed SurrealFs instance.
    Effects: connection/authentication, no DDL or publication. ROOT is the library's
    administrative view, not a database root login or caller-selectable identity.
    """
    from surrealdb import AsyncSurreal
    from surrealfs import ROOT, SurrealFs

    from .surrealfs_api import subject_binding

    binding = subject_binding("openlist-owner-browser")
    async with AsyncSurreal(binding.endpoint) as db:
        await db.signin({"namespace": binding.namespace, "database": binding.database,
                         "username": binding.username, "password": binding.password})
        await db.use(binding.namespace, binding.database)
        yield SurrealFs(db, user=ROOT)


def file_path(relative: str) -> str:
    """Confine the owner view to /home without accepting traversal or control bytes."""
    if "\\" in relative or any(ord(c) < 32 for c in relative):
        raise HTTPException(400, "Invalid file path")
    parts = relative.strip("/").split("/") if relative.strip("/") else []
    if any(p in {".", "..", ""} for p in parts):
        raise HTTPException(400, "Invalid file path")
    return "/home" + ("/" + "/".join(parts) if parts else "")


def properties(entry, *, href: str) -> ET.Element:
    """Render one DAV property response from stored metadata without reading content."""
    response = ET.Element(DAV + "response")
    ET.SubElement(response, DAV + "href").text = href
    propstat = ET.SubElement(response, DAV + "propstat")
    prop = ET.SubElement(propstat, DAV + "prop")
    ET.SubElement(prop, DAV + "displayname").text = entry.filename
    resource = ET.SubElement(prop, DAV + "resourcetype")
    if entry.is_folder:
        ET.SubElement(resource, DAV + "collection")
    ET.SubElement(prop, DAV + "getcontentlength").text = str(entry.size)
    ET.SubElement(prop, DAV + "getcontenttype").text = entry.content_type
    modified = entry.updated_at or entry.created_at or datetime(1970, 1, 1, tzinfo=UTC)
    ET.SubElement(prop, DAV + "getlastmodified").text = format_datetime(modified.astimezone(UTC), usegmt=True)
    ET.SubElement(propstat, DAV + "status").text = "HTTP/1.1 200 OK"
    return response


@router.api_route(PREFIX, methods=["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "COPY", "MKCOL", "PROPPATCH", "LOCK", "UNLOCK"])
@router.api_route(PREFIX + "/{relative:path}", methods=["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "COPY", "MKCOL", "PROPPATCH", "LOCK", "UNLOCK"])
async def browse_files(request: Request, relative: str = "") -> Response:
    """Serve authenticated, bounded WebDAV listing and payload reads for OpenList.

    Inputs: path, Depth 0/1 and optional single byte range. Outputs: DAV XML or
    stored payload. Effects: reads only; all mutation methods fail before DB access.
    Pick this for the owner browser, never as an ingestion or evidence endpoint.
    """
    authenticate(request)
    allowed = {"Allow": "OPTIONS, PROPFIND, GET, HEAD", "DAV": "1", "Cache-Control": "no-store"}
    if request.method == "OPTIONS":
        return Response(status_code=200, headers=allowed)
    if request.method not in {"PROPFIND", "GET", "HEAD"}:
        return Response("SurrealFS browser is read-only", status_code=405, headers=allowed)
    path = file_path(relative)
    try:
        async with asyncio.timeout(30), open_filesystem() as fs:
            entry = await fs.stat(path)
            if request.method == "PROPFIND":
                depth = request.headers.get("depth", "1")
                if depth not in {"0", "1"}:
                    raise HTTPException(403, "Use Depth 0 or 1")
                entries = [entry]
                if depth == "1" and entry.is_folder:
                    entries.extend(await fs.ls(path))
                if len(entries) > 2001:
                    raise HTTPException(413, "Folder exceeds browser listing limit")
                root = ET.Element(DAV + "multistatus")
                for child in entries:
                    suffix = child.path.removeprefix("/home")
                    href = PREFIX + quote(suffix, safe="/") + ("/" if child.is_folder else "")
                    root.append(properties(child, href=href))
                return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True), status_code=207,
                                media_type="application/xml", headers=allowed)
            if entry.is_folder:
                raise HTTPException(405, "Use PROPFIND to list folders")
            if entry.size > MAX_BYTES:
                raise HTTPException(413, "File exceeds browser read limit")
            data = await fs.read_bytes(path)
            if len(data) > MAX_BYTES:
                raise HTTPException(413, "File exceeds browser read limit")
            headers = {**allowed, "Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff",
                       "Content-Security-Policy": "sandbox", "Content-Length": str(len(data))}
            status = 200
            value = request.headers.get("range")
            if value:
                try:
                    unit, span = value.split("=", 1)
                    start, end = span.split("-", 1)
                    if unit != "bytes" or "," in span or not data:
                        raise ValueError
                    first = int(start) if start else max(0, len(data) - int(end))
                    last = min(int(end), len(data) - 1) if end and start else len(data) - 1
                    if first < 0 or first > last or first >= len(data):
                        raise ValueError
                except ValueError:
                    return Response(status_code=416, headers={**allowed, "Content-Range": f"bytes */{len(data)}"})
                headers["Content-Range"] = f"bytes {first}-{last}/{len(data)}"
                data = data[first:last + 1]
                headers["Content-Length"] = str(len(data))
                status = 206
            return Response(b"" if request.method == "HEAD" else data, status_code=status,
                            media_type=entry.content_type, headers=headers)
    except HTTPException:
        raise
    except Exception as error:
        from surrealfs import NotFound, PermissionDenied

        if isinstance(error, NotFound):
            raise HTTPException(404, "File not found") from None
        if isinstance(error, PermissionDenied):
            raise HTTPException(403, "File access denied") from None
        raise HTTPException(503, "Hosted filesystem unavailable") from None
