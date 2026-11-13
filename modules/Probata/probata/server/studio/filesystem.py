"""Container filesystem overlay: SurrealFS records and exact B2 payloads in one view.

Reads are scoped to adopted membership and the container's own vault prefix.
No disk staging, source mutation, credential URLs or arbitrary object reads.
Codex · GPT-6 · 2026-11-13.
"""
from __future__ import annotations

import asyncio
import json
import mimetypes
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse


class ContainerFilesystem:
    """Merge the native SurrealFS tree with original and derived B2 file payloads."""

    def __init__(self, placement):
        self.placement = placement
        self.ws = placement.workspace

    async def tree(self, cid: str) -> dict:
        """Read current membership, verified placement overlays and this container's B2 objects.

        The index resolves original source locations; publication receipts resolve
        verified copies. Native SurrealFS entries remain visible alongside them.
        """
        from propria_containerkit.membership import MembershipStore, fingerprint, relative_path
        from propria_containerkit.listing import home_of

        doc = await asyncio.to_thread(self.ws.container_document, cid)
        if doc is None:
            raise HTTPException(404, "Created container not found")
        membership = MembershipStore(self.ws)
        revision = doc["container"]["membership_revision"]
        bundle = await asyncio.to_thread(membership.bundle, cid, revision)
        publications = await asyncio.to_thread(membership._rows, "cs_audit",
            "kind = 'placement_publication' AND container_id = $cid", {"cid": cid})
        placed = {}
        for row in sorted(publications, key=lambda r: r["published_at"]):
            receipt = json.loads(row["receipt_json"])
            for member in receipt["members"]:
                for source in member["source_refs"]:
                    placed[fingerprint(source)] = member
        pending = [a for a in bundle["included_associations"] if fingerprint(a["source"]) not in placed]
        indexed = await self.placement.resolve_sources(bundle | {"included_associations": pending}) if pending else {}
        entries, seen = [], set()
        for association in bundle["included_associations"]:
            oid = association["source"]["observation_id"]
            p = placed.get(fingerprint(association["source"]))
            source = indexed.get(oid)
            key = p["destination"] if p else source["key"]
            version = p["destination_version"] if p else source["object_version_id"]
            size = p["size"] if p else source["size"]
            pid = association.get("package_id") or "unpackaged"
            relative = relative_path(association.get("container_relative_path") or key.rsplit("/", 1)[-1])
            path = f"/containers/{cid}/{pid}/originals/{relative}"
            if path in seen:
                previous = next(e for e in entries if e["path"] == path)
                if (previous["key"], previous["version"]) != (key, version):
                    raise HTTPException(409, "Distinct originals need distinct container paths")
                continue
            seen.add(path)
            entries.append({"path": path, "kind": "original", "key": key, "version": version,
                            "size": size, "package_id": pid, "consolidated": bool(p)})
        prefix = home_of(cid)["prefix"]
        async with self.placement.object_store() as objects:
            marker = version_marker = None
            while True:
                page = await objects.list_versions(prefix, delimiter=None, key_marker=marker,
                                                   version_id_marker=version_marker, max_keys=1000)
                for obj in page.versions:
                    if obj.is_latest:
                        entries.append({"path": f"/containers/{cid}/vault/" + obj.key[len(prefix):],
                                        "kind": "vault_file", "key": obj.key, "version": obj.version_id,
                                        "size": obj.size})
                if not page.next_key_marker:
                    break
                marker, version_marker = page.next_key_marker, page.next_version_marker
                if len(entries) > 20000:
                    raise HTTPException(413, "Container view exceeds 20,000 entries; paginate before browsing")
        base = f"/containers/{cid}/"
        native = await asyncio.to_thread(self.ws._query,
            "SELECT path, is_folder, content_type, IF content IS NOT NONE THEN bytes::len(<bytes>content) "
            "ELSE IF file IS NOT NONE THEN bytes::len(file) ELSE 0 END AS size "
            "FROM file WHERE string::starts_with(path, $base) LIMIT 20001;",
            {"base": base})
        if len(native) > 20000:
            raise HTTPException(413, "Native container tree exceeds listing limit")
        for row in native:
            if row.get("is_folder") or row["path"] in seen:
                continue
            entries.append({"path": row["path"], "kind": "surrealfs", "content_type": row.get("content_type"),
                            "size": row.get("size", 0)})
        return {"container_id": cid, "membership_revision": revision, "home": prefix,
                "files": sorted(entries, key=lambda e: e["path"]), "source_retained": True}

    async def content(self, cid: str, path: str):
        """Open only a listed file; stream B2 bytes from its exact version without disk staging."""
        tree = await self.tree(cid)
        entry = next((e for e in tree["files"] if e["path"] == path), None)
        if entry is None:
            raise HTTPException(404, "File is not part of this container view")
        if entry["kind"] == "surrealfs":
            async def read(db):
                from surrealfs import ROOT, SurrealFs
                fs = SurrealFs(db, user=ROOT)
                return await fs.read_bytes(path)
            data = await asyncio.to_thread(self.ws._client.run, read)
            return Response(data, media_type=entry.get("content_type") or "application/octet-stream",
                            headers={"Content-Security-Policy": "sandbox", "X-Content-Type-Options": "nosniff"})
        async with self.placement.object_store() as objects:
            head = await objects.head_optional(entry["key"], entry["version"])
            if not head or head["size"] != entry["size"]:
                raise HTTPException(409, "Listed file version is unavailable or changed")
        async def stream():
            async with self.placement.object_store() as objects:
                async for chunk in objects.stream(entry["key"], version_id=entry["version"]):
                    yield chunk
        media = mimetypes.guess_type(entry["key"])[0] or "application/octet-stream"
        return StreamingResponse(stream(), media_type=media, headers={
            "Content-Length": str(entry["size"]), "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(entry["key"].rsplit("/", 1)[-1]),
        })


def register_filesystem(app, placement):
    """Attach authenticated Studio reads for the unified container filesystem."""
    filesystem = ContainerFilesystem(placement)
    router = APIRouter(prefix="/api/containers", tags=["container-filesystem"])

    @router.get("/{container_id}/filesystem")
    async def tree(container_id: str):
        """List original, derived B2 and native SurrealFS files in the selected container."""
        return await filesystem.tree(container_id)

    @router.get("/{container_id}/filesystem/content")
    async def content(container_id: str, path: str):
        """Read one exact file from the selected container's unified filesystem."""
        return await filesystem.content(container_id, path)

    app.include_router(router)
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
        entries = [{"path": "/containers/" + c["container_id"], "folder": True}
                   for c in page["containers"]]
    else:
        entries = (await fs.tree(parts[1]))["files"]
    exact = next((e for e in entries if e["path"] == path and not e.get("folder")), None)
    children = [e for e in entries if e["path"].startswith(path + "/")]
    if request.method in ("GET", "HEAD"):
        if not exact or len(parts) < 3:
            raise HTTPException(405, "Use PROPFIND to list a container folder")
        response = await fs.content(parts[1], path)
        if request.method == "HEAD":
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
            tail = entry["path"][len(path) + 1:]
            immediate = path + "/" + tail.split("/", 1)[0]
            shown[immediate] = entry if "/" not in tail else {"path": immediate, "folder": True}
    root = ET.Element(DAV + "multistatus")
    for item in shown.values():
        node = SimpleNamespace(filename=item["path"].rsplit("/", 1)[-1], is_folder=item.get("folder", False),
                               content_type=item.get("content_type") or "application/octet-stream",
                               updated_at=None, created_at=None)
        root.append(properties(node, href=PREFIX + quote(item["path"], safe="/") + ("/" if node.is_folder else ""),
                               byte_length=item.get("size", 0)))
    return Response(ET.tostring(root, encoding="utf-8", xml_declaration=True), status_code=207,
                    media_type="application/xml", headers={"DAV": "1", "Cache-Control": "no-store"})
