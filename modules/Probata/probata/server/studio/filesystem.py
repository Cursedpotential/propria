"""Expose the selected Cell's completed Seafile moves to Studio and WebDAV."""

from __future__ import annotations

import asyncio
from typing import Literal
from urllib.parse import quote

import httpx
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from .package_delivery import preview_fields
from .placement import _completed_packages, vault_location


class ContainerFilesystem:
    """Serve virtual paths from the verified move ledger."""

    def __init__(self, placement):
        self.placement = placement
        self.ws = placement.workspace

    async def original_sources(self, cid: str, package_id: str | None = None):
        from propria_containerkit.membership import MembershipStore

        doc = await asyncio.to_thread(self.ws.container_document, cid)
        if doc is None:
            raise HTTPException(404, "Created container not found")
        membership = MembershipStore(self.ws)
        revision = doc["container"]["membership_revision"]
        bundle = await asyncio.to_thread(membership.bundle, cid, revision)
        moves, _ = await asyncio.to_thread(_completed_packages, self.ws, cid, revision, package_id)
        if package_id and package_id not in moves:
            raise HTTPException(409, "Cell move incomplete")
        members = {(pid, aid): item for pid, move in moves.items()
                   for item in move["members"] for aid in item["association_ids"]}
        sources = []
        for association in bundle["included_associations"]:
            pid = association.get("package_id")
            if pid not in moves:
                continue
            move = moves[pid]
            item = members[pid, association["association_id"]]
            sources.append({"association": association, "location": vault_location(move, item),
                            "consolidated": True, "location_receipt": item})
        return {"container_id": cid, "membership_revision": revision, "membership": bundle,
                "sources": sources, "moves": moves}

    async def tree(self, cid: str):
        from propria_containerkit.preview import kind_of
        from propria_containerkit.listing import home_for
        from propria_containerkit.membership import relative_path

        selection = await self.original_sources(cid)
        revision = selection["membership_revision"]
        entries, seen = [], set()
        for original in selection["sources"]:
            association, location = original["association"], original["location"]
            if location is None:
                continue
            key, version, size = location["key"], location["version"], location["size"]
            pid = association.get("package_id") or "unpackaged"
            relative = relative_path(association.get("container_relative_path") or key.rsplit("/", 1)[-1])
            path = f"/containers/{cid}/{pid}/originals/{relative}"
            if path in seen:
                previous = next(e for e in entries if e["path"] == path)
                if (previous["key"], previous["version"]) != (key, version):
                    raise HTTPException(409, "Distinct originals need distinct container paths")
                continue
            seen.add(path)
            entries.append(
                {
                    "path": path,
                    "kind": "original",
                    "operation": location["operation"],
                    "key": key,
                    "version": version,
                    "size": size,
                    "storage_scheme": location.get("storage_scheme"),
                    "bucket": location["bucket"],
                    "package_id": pid,
                    "consolidated": original["consolidated"],
                }
            )
        home = await asyncio.to_thread(home_for, self.ws, cid)
        for pid, move in selection["moves"].items():
            for item in [*move["members"], move["manifest"]]:
                relative = item["path"].removeprefix("/" + home["folder"] + "/")
                entries.append(dict(vault_location(move, item), path=f"/containers/{cid}/vault/{relative}",
                                    kind="vault_file", package_id=pid, preview_kind=kind_of(relative),
                                    **preview_fields(move, item, item.get("role", "metadata"))))
        return {"container_id": cid, "membership_revision": revision, "home": home["prefix"],
                "files": sorted(entries, key=lambda e: e["path"]), "source_retained": False}

    async def content(self, cid: str, path: str, operation: str | None = None):
        from .vault_delivery import member_redirect, vault_file_redirect

        tree = await self.tree(cid)
        entry = next((e for e in tree["files"] if e["path"] == path), None)
        if entry is None:
            raise HTTPException(404, "File is not part of this container view")
        if operation is not None and entry["operation"] != operation:
            raise HTTPException(409, "The selected vault file has changed. Refresh the file list.")
        moves, _ = await asyncio.to_thread(
            _completed_packages, self.ws, cid, tree["membership_revision"], entry["package_id"])
        move = moves.get(entry["package_id"])
        if not move:
            raise HTTPException(409, "Cell move incomplete")
        redirect = member_redirect if entry["kind"] == "original" else vault_file_redirect
        return await redirect(move, entry["operation"])


def register_filesystem(app, placement):
    """Attach authenticated Studio reads for the unified container filesystem."""
    filesystem = ContainerFilesystem(placement)
    router = APIRouter(prefix="/api/containers", tags=["container-filesystem"])

    @router.get("/{container_id}/filesystem")
    async def tree(container_id: str):
        """List verified originals and derived files in the selected container."""
        return await filesystem.tree(container_id)

    @router.get("/{container_id}/filesystem/content")
    async def content(container_id: str, path: str, operation: str | None = None):
        """Read one exact file from the selected container's unified filesystem."""
        return await filesystem.content(container_id, path, operation)

    @router.get("/{container_id}/placement-status")
    async def container_placement_status(container_id: str, verify: Literal["none", "head"] = "none",
                                         after: str = "", limit: int = Query(200, ge=1, le=500)):
        """Has each file of this container been placed in its home? Per package: placed, not_placed or partial.

        Only completed vault moves count. With verify=head, check the current Seafile files.
        """
        return await _status(placement.placement_status(container_id=container_id, verify=verify,
                                                        after=after, limit=limit, vault_only=True))

    packages = APIRouter(prefix="/api/packages", tags=["container-filesystem"])

    @packages.get("/{package_id}/placement-status")
    async def package_placement_status(package_id: str, verify: Literal["none", "head"] = "none",
                                       after: str = "", limit: int = Query(200, ge=1, le=500)):
        """Same answer for one package (``not_adopted`` when no container adopted it). Read-only."""
        return await _status(placement.placement_status(package_id=package_id, verify=verify,
                                                        after=after, limit=limit, vault_only=True))

    async def _status(operation):
        """Map a membership error to its own status; provider failures stay 503, never 409."""
        from fastapi.responses import JSONResponse
        from propria_containerkit.membership import MembershipError

        try:
            return await operation
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)
        except httpx.HTTPError:
            raise HTTPException(503, "Storage request failed; check the configured storage connection") from None

    app.include_router(router)
    app.include_router(packages)
    app.state.container_filesystem = filesystem


async def container_dav(request, relative: str):
    """Serve the container overlay in the existing authenticated SurrealFS WebDAV connection.

    Caller verifies the existing DAV credential. Reads only; membership and
    consolidation actions remain in Studio, not anonymous filesystem mutations.
    """
    from types import SimpleNamespace
    from xml.etree import ElementTree as ET

    from casebible_index.surrealfs_webdav import DAV, PREFIX, properties

    parts = relative.strip("/").split("/")
    if any(p in ("", ".", "..") or "\\" in p or any(ord(c) < 32 for c in p) for p in parts):
        raise HTTPException(400, "Invalid container path")
    studio = request.app.state.container_studio
    fs = studio.app.state.container_filesystem
    path = "/" + "/".join(parts)
    if len(parts) == 1:
        page = await asyncio.to_thread(studio.workspace.container_summaries, limit=1000)
        if page.get("next_cursor"):
            raise HTTPException(413, "Container root exceeds listing limit")
        entries = [{"path": "/containers/" + c["container_id"], "folder": True} for c in page["containers"]]
    else:
        entries = (await fs.tree(parts[1]))["files"]
    exact = next((e for e in entries if e["path"] == path and not e.get("folder")), None)
    children = [e for e in entries if e["path"].startswith(path + "/")]
    if request.method in ("GET", "HEAD"):
        if not exact or len(parts) < 3:
            raise HTTPException(405, "Use PROPFIND to list a container folder")
        response = await fs.content(parts[1], path)
        if request.method == "HEAD" and response.status_code != 307:
            return Response(headers=dict(response.headers), media_type=response.media_type)
        return response
    if request.method != "PROPFIND":
        raise HTTPException(405, "Use Studio to change container membership or consolidate files")
    if request.headers.get("depth", "1") not in ("0", "1"):
        raise HTTPException(403, "Use Depth 0 or 1")
    if not exact and not children and len(parts) > 2:
        raise HTTPException(404, "Container path not found")
    shown = {path: exact or {"path": path, "folder": True}}
    if not exact and request.headers.get("depth", "1") == "1":
        for entry in children:
            tail = entry["path"][len(path) + 1 :]
            immediate = path + "/" + tail.split("/", 1)[0]
            shown[immediate] = entry if "/" not in tail else {"path": immediate, "folder": True}
    root = ET.Element(DAV + "multistatus")
    for item in shown.values():
        node = SimpleNamespace(
            filename=item["path"].rsplit("/", 1)[-1],
            is_folder=item.get("folder", False),
            content_type=item.get("content_type") or "application/octet-stream",
            updated_at=None,
            created_at=None,
        )
        root.append(
            properties(
                node,
                href=PREFIX + quote(item["path"], safe="/") + ("/" if node.is_folder else ""),
                byte_length=item.get("size", 0),
            )
        )
    return Response(
        ET.tostring(root, encoding="utf-8", xml_declaration=True),
        status_code=207,
        media_type="application/xml",
        headers={"DAV": "1", "Cache-Control": "no-store"},
    )
