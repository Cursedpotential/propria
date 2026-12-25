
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


def _validate_linked_source(name: str, linked, env) -> str:
    """Validate the native profile binding, not the browser's human-readable label."""
    from propria_containerkit.locations import primary_storage_bucket, primary_storage_scheme
    from propria_containerkit.storage_config import configured_source_roots, drive_source_roots

    root_id = linked.get("root_id") if isinstance(linked, dict) else linked
    profile = linked.get("profile") if isinstance(linked, dict) else None
    if not isinstance(root_id, str) or not root_id:
        raise HTTPException(409, "Browser profile has no registered source root")
    source_root = configured_source_roots(env).get(root_id)
    if source_root is None:
        raise HTTPException(409, "Browser profile has no registered source root")
    if source_root.scheme == "gdrive":
        primary = (primary_storage_scheme(env), primary_storage_bucket(env))
        # Existing primary links are trusted admin-configured labels; a secondary display label
        # must explicitly identify the exact native profile (or already be that profile alias).
        legacy_primary = isinstance(linked, str) and primary == (source_root.scheme, source_root.bucket)
        expected = name if isinstance(linked, str) else profile
        if root_id not in drive_source_roots(env) or (not legacy_primary and expected != source_root.bucket):
            raise HTTPException(409, "Drive browser profile does not match its registered source account")
    return root_id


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

    async def selection(request, items, *, apply=False):
        """Preview remote picks. Only explicitly linked native roots may supply move pins."""
        if not any(i["root_id"].startswith(PREFIX) for i in items):
            return None
        owner(request)
        root = items[0]["root_id"]
        if any(i["root_id"] != root for i in items):
            raise HTTPException(422, "Choose one storage location per Package.")
        settings = config()
        name = await root_path(settings, root)
        paths = sorted({"/".join(_segments(i["path"])) for i in items})
        if not paths or not paths[0]:
            raise HTTPException(422, "Select a file or folder inside the location.")
        linked = settings.get("selection_roots", {}).get(name)
        if apply and not linked:
            raise HTTPException(409, f"{name} is available for selection. Connect its versioned source before moving this Package.")
        if apply and linked != "seafile":
            linked = _validate_linked_source(name, linked, env)

        from propria_containerkit.selection import LIST_LIMIT, _common_folder

        chosen = [p for p in paths if not any(p.startswith(q + "/") for q in paths)]
        folder = _common_folder(chosen)
        files, listings = {}, {}
        pending = list(reversed(chosen))
        while pending:
            path = pending.pop()
            parent, _, leaf = path.rpartition("/")
            if parent not in listings:
                entries = await list_folder(settings, name, *_segments(parent))
                listings[parent] = {e["name"]: e for e in entries}
                if len(entries) != len(listings[parent]):
                    raise HTTPException(409, "Multiple entries share the same name. Select by native identity.")
            entry = listings[parent].get(leaf)
            if not entry:
                raise HTTPException(409, "The selection changed. Refresh the folder and select again.")
            if entry["kind"] == "dir":
                children = await list_folder(settings, name, *_segments(path))
                listings[path] = {e["name"]: e for e in children}
                if len(listings[path]) != len(children):
                    raise HTTPException(409, "Multiple entries share the same name. Select by native identity.")
                pending.extend(path + "/" + e["name"] for e in reversed(children))
            elif entry["size"] is None:
                raise HTTPException(409, "The storage provider did not supply a file size.")
            else:
                files[path] = entry["size"]
        if not files:
            raise HTTPException(422, "The selection contains no files.")
        if apply:
            if linked == "seafile":
                from server.studio.revision_reader import RevisionReader

                libraries = {path.split("/", 1)[0] for path in files}
                if len(libraries) != 1 or any("/" not in path for path in files):
                    raise HTTPException(422, "Select files from one Cell library")
                library_name = next(iter(libraries))
                native_paths = {"/" + path.split("/", 1)[1]: size for path, size in files.items()}
                pins = await RevisionReader().native_selection(library_name, native_paths)
                return items, files, pins
            return ([dict(item, root_id=linked) for item in items], files)
        shown = [{"path": path.removeprefix(folder + "/"), "size": size, "dependent": False}
                 for path, size in list(files.items())[:LIST_LIMIT]]
        return {"root_id": root, "folder": folder, "items": items, "files": shown,
                "include": [path.removeprefix(folder + "/") for path in chosen],
                "file_count": len(files), "bytes": sum(files.values()), "truncated": len(files) > LIST_LIMIT}

    app.state.browser_selection = selection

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
