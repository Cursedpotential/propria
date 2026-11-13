"""Expose hosted SurrealFS files to the owner's existing OpenList storage browser.

Inputs: authenticated WebDAV reads. Outputs: folder properties and original stored
payloads. Effects: owner-directed file operations. Use this administrative view for
OpenList; case-scoped workspace APIs remain the interface for case applications.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from email.utils import format_datetime
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree as ET

from fastapi import APIRouter, HTTPException, Request, Response

PREFIX = "/surrealfs-dav"
DAV = "{DAV:}"
router = APIRouter(include_in_schema=False)


def openlist_password() -> str:
    """Derive an OpenList connector credential from the workspace database password secret.

    Inputs: PROPRIA_WORKSPACE_PASSWORD_FILE. Output: domain-separated token (not the password).
    Effects: bounded secret-file read; never returns the database password.
    """
    from .surrealfs_api import workspace_secret

    secret = workspace_secret("PROPRIA_WORKSPACE_PASSWORD_FILE")
    return hmac.new(secret.encode(), b"propria-surrealfs-openlist-read-v1", hashlib.sha256).hexdigest()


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
    """Open the existing hosted database for the credential-protected owner view.

    Inputs: server configuration only. Output: installed SurrealFs instance.
    Effects: connection/authentication without DDL. ROOT is the library's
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


def properties(entry, *, href: str, byte_length: int) -> ET.Element:
    """Render one DAV property response from stored metadata without reading content."""
    response = ET.Element(DAV + "response")
    ET.SubElement(response, DAV + "href").text = href
    propstat = ET.SubElement(response, DAV + "propstat")
    prop = ET.SubElement(propstat, DAV + "prop")
    ET.SubElement(prop, DAV + "displayname").text = entry.filename
    resource = ET.SubElement(prop, DAV + "resourcetype")
    if entry.is_folder:
        ET.SubElement(resource, DAV + "collection")
    ET.SubElement(prop, DAV + "getcontentlength").text = str(byte_length)
    ET.SubElement(prop, DAV + "getcontenttype").text = entry.content_type
    modified = entry.updated_at or entry.created_at or datetime(1970, 1, 1, tzinfo=UTC)
    ET.SubElement(prop, DAV + "getlastmodified").text = format_datetime(modified.astimezone(UTC), usegmt=True)
    ET.SubElement(propstat, DAV + "status").text = "HTTP/1.1 200 OK"
    return response


def destination_path(request: Request) -> str:
    """Resolve one WebDAV destination within this connection, rejecting foreign hosts."""
    target = urlsplit(request.headers.get("destination", ""))
    if target.netloc and target.netloc != request.url.netloc:
        raise HTTPException(400, "Destination must use this filesystem connection")
    decoded = unquote(target.path, errors="strict")
    if not decoded.startswith(PREFIX + "/") or target.query or target.fragment:
        raise HTTPException(400, "Invalid destination")
    return file_path(decoded[len(PREFIX) + 1:])


async def change_file(request: Request, fs, path: str) -> Response:
    """Perform an owner-directed file operation (SurrealFS rejects a conflicting write itself).

    Inputs: authenticated DAV request and resolved path. Output: DAV operation status.
    Effects: stored file/folder writes and permanent owner-requested deletion.
    Use for normal OpenList and Filestash file operations; agent quarantine rules
    govern agent actions, not this owner-facing filesystem capability.
    """
    if path == "/home":
        raise HTTPException(409, "Select a file or folder inside the filesystem")
    body = b""
    if request.method == "PUT":
        async for chunk in request.stream():
            body += chunk
    exists = await fs.exists(path)
    if request.method == "MKCOL":
        if exists:
            return Response(status_code=405)
        await fs.mkdir(path, parents=True)
    elif request.method == "PUT":
        content_type = request.headers.get("content-type", "application/octet-stream").split(";", 1)[0]
        text_type = content_type.startswith("text/") or content_type in {"application/json", "application/xml", "application/yaml"}
        if text_type:
            try:
                text = body.decode("utf-8")
            except UnicodeDecodeError:
                raise HTTPException(415, "Text content must use UTF-8") from None
            await fs.write_text(path, text, content_type=content_type)
        else:
            await fs.write_bytes(path, body, content_type=content_type)
    elif request.method in {"MOVE", "COPY"}:
        if not exists:
            raise HTTPException(404, "Source not found")
        destination = destination_path(request)
        if destination == path or destination.startswith(path + "/"):
            raise HTTPException(409, "Destination must be outside the source")
        if await fs.exists(destination):
            raise HTTPException(412, "Destination already exists")
        if request.method == "MOVE":
            await fs.mv(path, destination)
        else:
            await fs.cp(path, destination, recursive=True)
    elif request.method == "DELETE":
        if not exists:
            raise HTTPException(404, "File not found")
        await fs.rm(path, recursive=True)
    else:
        return Response(status_code=405)
    return Response(status_code=204 if request.method in {"DELETE", "MOVE"} or exists else 201)


@router.api_route(PREFIX, methods=["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "COPY", "MKCOL", "PROPPATCH", "LOCK", "UNLOCK"])
@router.api_route(PREFIX + "/{relative:path}", methods=["OPTIONS", "PROPFIND", "GET", "HEAD", "PUT", "DELETE", "MOVE", "COPY", "MKCOL", "PROPPATCH", "LOCK", "UNLOCK"])
async def browse_files(request: Request, relative: str = "") -> Response:
    """Serve authenticated WebDAV file management through the existing OpenList.

    Inputs: path, Depth 0/1 and optional single byte range. Outputs: DAV XML or
    stored payload. Effects: reads, writes, and permanent owner-requested deletion.
    Pick this for the owner browser, never as an ingestion or evidence endpoint.
    """
    authenticate(request)
    allowed = {"Allow": "OPTIONS, PROPFIND, GET, HEAD, PUT, MKCOL, MOVE, COPY, DELETE", "DAV": "1", "Cache-Control": "no-store"}
    if request.method == "OPTIONS":
        return Response(status_code=200, headers=allowed)
    if relative.strip("/") == "containers" or relative.strip("/").startswith("containers/"):
        from server.studio.filesystem import container_dav

        return await container_dav(request, relative)
    path = file_path(relative)
    try:
        async with open_filesystem() as fs:
            if request.method not in {"PROPFIND", "GET", "HEAD"}:
                return await change_file(request, fs, path)
            entry = await fs.stat(path)
            if request.method == "PROPFIND":
                depth = request.headers.get("depth", "1")
                if depth not in {"0", "1"}:
                    raise HTTPException(403, "Use Depth 0 or 1")
                entries = [entry]
                if depth == "1" and entry.is_folder:
                    entries.extend(await fs.ls(path))
                # Donor FileEntry.size counts Unicode characters for text. DAV
                # clients require octets, including on PROPFIND before a GET.
                from surrealfs.fs import raise_for_status

                results = raise_for_status(await fs.db.query_raw(
                    "SELECT id, IF content IS NOT NONE THEN bytes::len(<bytes>content) "
                    "ELSE IF file IS NOT NONE THEN bytes::len(file) ELSE 0 END AS octets FROM $ids;",
                    {"ids": [item.id for item in entries]},
                ))
                lengths = {str(row["id"]): int(row["octets"]) for row in results[-1]}
                root = ET.Element(DAV + "multistatus")
                for child in entries:
                    suffix = child.path.removeprefix("/home")
                    href = PREFIX + quote(suffix, safe="/") + ("/" if child.is_folder else "")
                    root.append(properties(child, href=href, byte_length=lengths[str(child.id)]))
                # OpenList's WebDAV client treats the first response as the
                # requested directory. Keep it first; virtual children follow
                # it just like stored children, or the root appears as a bogus
                # "surrealfs-dav" child and "containers" disappears.
                if path == "/home" and depth == "1" and hasattr(request.app.state, "container_studio"):
                    from types import SimpleNamespace

                    virtual = SimpleNamespace(filename="containers", is_folder=True, content_type="",
                                              updated_at=None, created_at=None)
                    root.append(properties(virtual, href=PREFIX + "/containers/", byte_length=0))
                return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True), status_code=207,
                                media_type="application/xml", headers=allowed)
            if entry.is_folder:
                raise HTTPException(405, "Use PROPFIND to list folders")
            data = await fs.read_bytes(path)
            headers = {**allowed, "Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff",
                       "Content-Security-Policy": "sandbox", "Content-Length": str(len(data))}
            if entry.updated_at:
                headers["Last-Modified"] = format_datetime(entry.updated_at.astimezone(UTC), usegmt=True)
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
