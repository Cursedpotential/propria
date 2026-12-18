"""Platform Cell management on the mounted Container Studio workspace."""

from __future__ import annotations

import asyncio
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from server.decider import Decider, authorize, owner_check
from server.studio.cell_bucket import CellBucket, CellBucketError


class CreateCell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    description: str | None = None
    request_key: str = Field(min_length=1)


class DescriptionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str | None


def owner(request: Request) -> Decider:
    check = owner_check()
    decider = authorize(request, owner_factory=lambda: check)
    if not check(decider.subject, decider.principal):
        raise HTTPException(403, "Only the signed-in owner can change a Cell or Package")
    return decider


def workspace(request: Request):
    studio = request.app.state.container_studio
    error = studio.error or getattr(studio.app.state, "database_error", None)
    if studio.workspace is None or error:
        raise HTTPException(503, error or "Container Studio is not connected")
    return studio.workspace


def _head(ws, cell_id: str) -> dict:
    head = ws.get_created_container(cell_id)
    if not head:
        raise HTTPException(404, "Cell not found")
    return head


def _location(head: dict) -> tuple[str, dict]:
    from propria_containerkit.documents import where_it_is

    payload = head.get("payload") or {}
    folder = payload.get("home_folder")
    if not folder:
        raise HTTPException(409, "The Cell has no stored home folder")
    return folder, where_it_is(head["unit_id"], payload)


def _created(ws, head: dict) -> dict:
    from propria_containerkit.documents import APPROVER
    from propria_containerkit.membership import MembershipStore

    cell_id = head["unit_id"]
    payload = head.get("payload") or {}
    folder, location = _location(head) if payload.get("home_folder") else (None, {})
    initial = MembershipStore(ws)._revision(cell_id, 1)
    return {"cell_id": cell_id, "name": head["label"], "description": head.get("description"),
            "home_folder": folder, "b2_prefix": location["prefix"].rstrip("/") if folder else None,
            "bucket": cell_id if folder else None, "approved_by": APPROVER, "created_at": initial["committed_at"]}


def _package_views(ws, head: dict) -> tuple[dict, dict]:
    from propria_containerkit.membership import MembershipStore

    cell_id = head["unit_id"]
    revision = head["membership_revision"]
    _, entries, packages = MembershipStore(ws).snapshot(cell_id, revision)
    members: dict[str, list[dict]] = {pid: [] for pid in packages}
    for entry in entries:
        pid = entry["package_id"]
        if pid in members and entry["decision"] == "include":
            src = entry["source"]
            members[pid].append({"occurrence_id": src["source_occurrence_id"],
                                 "version_id": src["source_version_id"],
                                 "source_id": src.get("source_id"), "relative_path": entry.get("container_relative_path")})
    return packages, members


def _read_cell(ws, head: dict) -> dict:
    from propria_containerkit.locations import primary_storage_bucket

    packages, members = _package_views(ws, head)
    descriptions = {}
    if packages:
        rows = ws._query("SELECT unit_id, description FROM cs_package WHERE unit_id IN $ids;",
                         {"ids": list(packages)})
        descriptions = {row["unit_id"]: row.get("description") for row in rows}
    items = []
    for pid, package in packages.items():
        items.append({"package_id": pid, "name": package["definition"]["group_key"],
                      "description": descriptions.get(pid), "members": [m["occurrence_id"] for m in members[pid]]})
    return _created(ws, head) | {"vault": primary_storage_bucket(), "index_revision": str(head["membership_revision"]), "packages": items}


def _patch_description(ws, kind: str, row: dict, description: str | None, actor: str) -> None:
    from propria_containerkit.workspace import utcnow, writes

    @writes
    def update(store):
        value = "$description" if description is not None else "NONE"
        target = row["unit_id"]
        audit_id = uuid4().hex
        store._query(f"BEGIN TRANSACTION; UPDATE $head SET description = {value}; "
                     f"UPDATE $document SET description = {value}; CREATE $receipt CONTENT $audit; COMMIT TRANSACTION;",
                     {"head": store._rid(f"cs_{kind}", target), "document": store._doc_rid(kind, target),
                      "description": description, "receipt": store._rid("cs_audit", audit_id),
                      "audit": {"kind": "description_change", "unit_id": audit_id, "target": target,
                                "container_id": row.get("owner_container_id") or target, "actor": actor, "at": utcnow()}})
        if not store._read("cs_audit", audit_id):
            raise HTTPException(502, "Description update could not be confirmed")

    update(ws)


def _adopted_package(ws, package_id: str) -> dict:
    package = ws.get_package(package_id)
    if not package or not package.get("owner_container_id"):
        raise HTTPException(404, "Package not found")
    return package


def _read_package(ws, row: dict) -> dict:
    from server.api.cell_apply import package_apply_status, package_receipt

    package_id = row["unit_id"]
    cell_id = row["owner_container_id"]
    head = _head(ws, cell_id)
    packages, by_package = _package_views(ws, head)
    members = by_package.get(package_id, [])
    receipt = None
    if package_id in packages and (head.get("payload") or {}).get("home_folder"):
        _, location = _location(head)
        receipt = package_receipt(ws, cell_id, location["prefix"], package_id,
                                  packages[package_id]["definition"], members)
    return {"package_id": package_id, "cell_id": cell_id, "name": row.get("group_key") or row["payload"]["group_key"],
            "description": row.get("description"), "members": members, "receipt": receipt,
            "metadata_paths": [receipt["pack_path"] + name for name in ("package.yaml", "manifest.json")] if receipt else [],
            "placement_status": "placed" if receipt else package_apply_status(ws, package_id),
            "metadata_status": "written" if receipt else "pending"}


def register_cell_routes(app: FastAPI) -> None:
    @app.get("/v1/me", tags=["identity"], operation_id="getMe")
    def get_me(request: Request):
        subject = str(getattr(request.state, "subject_uid", "") or "")
        principal = str(getattr(request.state, "principal", "") or "")
        is_owner = bool(subject and owner_check()(subject, principal))
        return {"principal": principal, "is_owner": is_owner, "may_decide": is_owner}

    @app.get("/v1/cells", tags=["cells"], operation_id="listCells")
    async def list_cells(request: Request, cursor: str = "", limit: int = Query(100, ge=1, le=500)):
        ws = workspace(request)
        native = getattr(app.state, "list_committed_containers", None)
        if native is None:
            from propria_containerkit.listing import ContainerListing

            page = await run_in_threadpool(ContainerListing(ws).containers, cursor, limit)
        else:
            page = await native(cursor, limit)
        if isinstance(page, JSONResponse):
            return page

        def project(row):
            return _read_cell(ws, _head(ws, row["container_id"]))

        items = []
        rows = page["containers"]
        for start in range(0, len(rows), 4):
            items.extend(await asyncio.gather(*(run_in_threadpool(project, row) for row in rows[start:start + 4])))
        return {"items": items, "next_cursor": page["next_cursor"]}

    @app.get("/v1/cells/{cell_id}", tags=["cells"], operation_id="getCell")
    def get_cell(cell_id: str, request: Request):
        ws = workspace(request)
        return _read_cell(ws, _head(ws, cell_id))

    @app.get("/v1/cells/{cell_id}/index", tags=["cells"], operation_id="getCellIndex")
    def get_index(cell_id: str, request: Request):
        ws = workspace(request)
        head = _head(ws, cell_id)
        _, members = _package_views(ws, head)
        return {"cell_id": cell_id, "index_revision": str(head["membership_revision"]),
                "packages": [{"package_id": pid, "members": pins} for pid, pins in members.items()]}

    @app.post("/v1/cells", tags=["cells"], operation_id="createCell", status_code=201)
    def create_cell(body: CreateCell, request: Request):
        from propria_containerkit.documents import APPROVER
        from propria_containerkit.home import write_home
        from propria_containerkit.locations import primary_storage_scheme
        from server.studio.cell_bucket import DriveHomeWriter
        from propria_containerkit.membership import MembershipError, MembershipStore

        actor = owner(request)
        ws = workspace(request)
        store = MembershipStore(ws)
        command = {"label": body.name, "request_key": body.request_key, "description": body.description}
        try:
            created = store.create(command, actor=actor.subject, approved_by=APPROVER)
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        head = _head(ws, created["container_id"])
        _, location = _location(head)
        try:
            if primary_storage_scheme() == "gdrive":
                writer = DriveHomeWriter()
            else:
                writer = CellBucket(head["unit_id"], location["prefix"])
                writer.define()
        except CellBucketError as exc:
            if not created["idempotent"]:
                store.discard_new(created)
            raise HTTPException(502, str(exc)) from exc
        outcome = write_home(ws, head["unit_id"], writer)
        if outcome["state"] != "written":
            raise HTTPException(502, outcome["error"])
        return _created(ws, head)

    @app.patch("/v1/cells/{cell_id}", tags=["cells"], operation_id="setCellDescription")
    def patch_cell(cell_id: str, body: DescriptionPatch, request: Request):
        actor = owner(request)
        ws = workspace(request)
        _patch_description(ws, "container", _head(ws, cell_id), body.description, actor.subject)
        return _read_cell(ws, _head(ws, cell_id))

    @app.get("/v1/packages/{package_id}", tags=["cells"], operation_id="getPackage")
    def get_package(package_id: str, request: Request):
        ws = workspace(request)
        return _read_package(ws, _adopted_package(ws, package_id))

    @app.patch("/v1/packages/{package_id}", tags=["cells"], operation_id="setPackageDescription")
    def patch_package(package_id: str, body: DescriptionPatch, request: Request):
        actor = owner(request)
        ws = workspace(request)
        _patch_description(ws, "package", _adopted_package(ws, package_id), body.description, actor.subject)
        return _read_package(ws, _adopted_package(ws, package_id))

    @app.delete("/v1/cells/{cell_id}", tags=["cells"], operation_id="removeCell")
    def remove_cell(cell_id: str, request: Request):
        from casebible_index.object_store import ObjectStoreError
        from propria_containerkit.locations import accepted_storage_schemes
        from server.studio.home import B2HomeWriter

        owner(request)
        ws = workspace(request)
        _, location = _location(_head(ws, cell_id))
        try:
            writer = B2HomeWriter()
            keys = {item["key"] for item in writer.list(location["bucket"], location["prefix"])}
        except (ObjectStoreError, ValueError) as exc:
            raise HTTPException(502, "The Cell's B2 files could not be listed") from exc
        removed = ws.remove_cell(cell_id)
        bucket = location["bucket"]
        schemes = accepted_storage_schemes()
        kept = set(removed["kept_files"])
        hidden = []
        try:
            for key in sorted(keys):
                if key in kept or any(f"{s}://{bucket}/{key}" in kept or f"{s}:{bucket}/{key}" in kept for s in schemes):
                    continue
                writer.delete(bucket, key)
                hidden.append(key)
        except ObjectStoreError as exc:
            raise HTTPException(502, f"Cell removed, but {key} could not be hidden in B2") from exc
        return removed | {"cell_id": cell_id, "hidden_files": hidden}
