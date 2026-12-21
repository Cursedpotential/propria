
"""Browse the configured Filestash filesystem without syncing or indexing its files."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from server.api.cell_routes import owner

PREFIX = "filestash:"
DAV = "{DAV:}"
MAX_LISTING_BYTES = 16 * 1024 * 1024


def _segments(path: str) -> list[str]:
    parts = path.split("/") if path else []
    if any(part in ("", ".", "..") or "\\" in part or any(ord(c) < 32 for c in part) for part in parts):
        raise HTTPException(400, "Invalid storage path")
    return parts


def _url(base: str, *parts: str) -> str:
    return base.rstrip("/") + "/" + "/".join(quote(part, safe="") for part in parts)


def _origin(value: str) -> str:
    parsed = urlsplit(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or parsed.query or parsed.fragment):
        raise ValueError("Invalid Filestash endpoint")
    return value.rstrip("/")


def _items(raw: bytes, requested_url: str) -> list[dict]:
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("Invalid WebDAV listing")
    requested_path = unquote(urlsplit(requested_url).path).rstrip("/") + "/"
    document = ElementTree.fromstring(raw)
    if document.tag != DAV + "multistatus":
        raise ValueError("Invalid WebDAV listing")
    items = []
    for response in document.findall(DAV + "response"):
        href = response.findtext(DAV + "href")
        path = unquote(urlsplit(href or "").path)
        if not path.startswith(requested_path):
            continue
        name = path.removeprefix(requested_path).rstrip("/")
        if not name or "/" in name:
            continue
        _segments(name)
        prop = next((entry.find(DAV + "prop") for entry in response.findall(DAV + "propstat")
                     if (entry.findtext(DAV + "status") or "").split()[1:2] == ["200"]), None)
        if prop is None:
            continue
        folder = prop.find(f"{DAV}resourcetype/{DAV}collection") is not None
        size = prop.findtext(DAV + "getcontentlength")
        items.append({"name": name, "kind": "dir" if folder else "file",
                      "size": int(size) if not folder and size and size.isdecimal() else None})
    return sorted(items, key=lambda entry: (entry["kind"] != "dir", entry["name"].casefold()))


def register_file_browser(app: FastAPI, env) -> None:
    config_file = env.get("STUDIO_FILESTASH_CONNECTION_FILE")
    if not config_file:
        return

    def config() -> dict:
        try:
            settings = json.loads(Path(config_file).read_text(encoding="utf-8"))
            _origin(settings["dav_url"])
            _origin(settings["browser_url"])
            if not settings["username"] or not settings["password"]:
                raise ValueError("No WebDAV login")
            return settings
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise HTTPException(503, "Filestash connection is unavailable") from exc

    async def list_folder(settings, *parts):
        address = _url(settings["dav_url"], *parts).rstrip("/") + "/"
        try:
            auth = httpx.BasicAuth(settings["username"], settings["password"])
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
                async with client.stream("PROPFIND", address, headers={"Depth": "1"}, auth=auth) as result:
                    if result.status_code == 404:
                        raise HTTPException(404, "Folder not found")
                    if result.status_code != 207:
                        raise ValueError("WebDAV listing was unavailable")
                    data = bytearray()
                    async for chunk in result.aiter_bytes():
                        data.extend(chunk)
                        if len(data) > MAX_LISTING_BYTES:
                            raise ValueError("WebDAV listing exceeded the folder read limit")
            return _items(bytes(data), address)
        except (httpx.HTTPError, ValueError, ElementTree.ParseError) as exc:
            raise HTTPException(503, "This storage location is unavailable") from exc

    async def root_path(settings, root: str) -> str:
        name = root.removeprefix(PREFIX)
        if not root.startswith(PREFIX) or _segments(name) != [name]:
            raise HTTPException(404, "Unknown storage location")
        if not any(item["kind"] == "dir" and item["name"] == name for item in await list_folder(settings)):
            raise HTTPException(404, "Unknown storage location")
        return name

    @app.get("/api/file-browser/roots")
    async def roots(request: Request):
        owner(request)
        settings = config()
        return [{"id": PREFIX + item["name"], "name": item["name"], "exists": True, "can_adopt": False,
                 "start_here": item["name"] == settings.get("initial_location")}
                for item in await list_folder(settings) if item["kind"] == "dir"]

    @app.get("/api/file-browser/tree")
    async def tree(request: Request, root: str, path: str = "", limit: int = Query(5000, ge=1, le=20000)):
        owner(request)
        parts = _segments(path)
        settings = config()
        name = await root_path(settings, root)
        entries = await list_folder(settings, name, *parts)
        for entry in entries:
            entry["path"] = "/".join([*parts, entry["name"]])
        return {"root": root, "path": path, "entries": entries[:limit], "count": len(entries),
                "truncated": len(entries) > limit, "excluded_bad_copies": 0}

    @app.get("/api/file-browser/open")
    async def open_file(request: Request, root: str, path: str):
        owner(request)
        parts = _segments(path)
        if not parts:
            raise HTTPException(400, "Choose a file")
        settings = config()
        name = await root_path(settings, root)
        return RedirectResponse(_url(settings["browser_url"], "view", name, *parts), status_code=302)
