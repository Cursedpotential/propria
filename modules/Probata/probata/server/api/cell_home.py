"""Give a Cell made before named home folders its named folder: ``POST /v1/cells/{cell_id}/home``.

Byline: Claude Code · Fable 5.2 · 2026-12-03 (Stele TASK-21). Matt, 2026-12-03 12:58 and 13:33: the ``sms`` Cell
still sat in ``vault/propria-containers/<ctr_id>/`` and had to be moved and its records patched by hand; "next dont
fuck up the copde".

A Cell created today gets ``<name>__<ctr_id first 12 chars>`` at creation (``naming.home_folder_name``) and it is
stored on its head. An older Cell has no stored folder and reads as ``<ctr_id>/``. This route names such a Cell's
home and moves it there with the pieces Container Studio already has, so every record is written by Studio:

1. the folder name is stored on the Cell head and noted in ``cs_audit`` (kind ``home_named``);
2. the Cell's Surreal bucket is pointed at the new folder;
3. every file under the old folder that is not a Package member and not Studio's own metadata (an export's
   ``attachments/``, a Package's ``.PACK`` index files) is moved with ``container_move.move_file``: server-side copy,
   size check, old name hidden;
4. Studio's placement plan for all the Cell's Packages is saved against the new home and its move workflow started
   (``PlacementService.plan`` / ``start``); that move copies each member, hides its old name and writes the
   publication, source-removal and relocation records;
5. ``.CELL`` is written at the new home (``home.write_home``) and the old metadata names are hidden.

Every step can be repeated: a file already at its destination at the same size is not copied again, the plan is
saved under one request key per Cell, and a stored folder name is kept. Nothing is renamed and no file is read.
"""
from __future__ import annotations

import asyncio
import json
import os

from fastapi import FastAPI, HTTPException, Request


def _name_home(ws, cell_id: str, folder: str, old_prefix: str, new_prefix: str, actor: str) -> None:
    """Store the folder name on the Cell head and note the change once. Effects: one head update, one audit row."""
    from propria_containerkit.workspace import digest_id, utcnow, writes

    @writes
    def store(workspace):
        workspace._query("UPDATE $rid SET payload.home_folder = $folder;",
                         {"rid": workspace._rid("cs_container", cell_id), "folder": folder})
        audit_id = digest_id("home-named", cell_id)
        if not workspace._read("cs_audit", audit_id):
            workspace._query("CREATE $rid CONTENT $doc;", {
                "rid": workspace._rid("cs_audit", audit_id),
                "doc": {"unit_id": audit_id, "kind": "home_named", "container_id": cell_id, "actor": actor,
                        "home_folder": folder, "from_prefix": old_prefix, "to_prefix": new_prefix,
                        "named_at": utcnow()}})

    store(ws)


async def _current(service, listed: list[dict]) -> dict[str, dict]:
    """The listed names that still have a current file, with its ``{version, size}``. A listing also returns names
    that are already hidden; those are left out. Effects: one B2 HEAD per name."""
    found = {}
    async with service.object_store() as store:
        for key in sorted({item["key"] for item in listed}):
            head = await store.head_optional(key)
            if head is not None:
                found[key] = head
    return found


async def _move_others(service, old_prefix: str, new_prefix: str, files: dict[str, dict], member_keys: set[str],
                       metadata: tuple[str, str]) -> list[dict]:
    """Move the old folder's files that Studio's Package move does not: not members, not ``.CELL`` or ``.propria``.

    Inputs: the placement service (its B2 client), both prefixes, the old folder's current files (``_current``), the
    keys of the Package members and the two metadata prefixes. Output: one ``{key, destination, size,
    destination_version}`` per moved file.
    """
    from casebible_index.investigation.container_move import move_file

    moved = []
    async with service.object_store() as store:
        for key, current in files.items():
            if key in member_keys or key.startswith(metadata):
                continue
            relative = key[len(old_prefix):]
            target = new_prefix + relative
            result = await move_file(store, {"path": relative, "key": key, "b2_version": current["version"],
                                             "size": current["size"], "destination": target})
            moved.append({"key": key, "destination": target, "size": current["size"],
                          "destination_version": result["destination_version"]})
    return moved


def register_cell_home(app: FastAPI) -> None:
    @app.post("/v1/cells/{cell_id}/home", status_code=202, tags=["cells"], operation_id="nameCellHome")
    async def name_cell_home(cell_id: str, request: Request):
        """Name a legacy Cell's home folder and move the Cell into it. Output: the folder, the files moved here and
        the placement operation that moves the Package members (poll it like an Apply)."""
        from casebible_index.investigation.container_move import MoveFailed
        from casebible_index.object_store import ObjectStoreError
        from propria_containerkit.home import write_home
        from propria_containerkit.locations import primary_storage_home_prefix
        from propria_containerkit.membership import MembershipError, MembershipStore
        from propria_containerkit.metadata_paths import CELL_METADATA, LEGACY_METADATA
        from propria_containerkit.naming import home_folder_name

        from server.api.cell_routes import _head, owner, workspace
        from server.studio.cell_bucket import CellBucket, CellBucketError
        from server.studio.home import B2HomeWriter
        from server.studio.placement import PlacementService

        actor = owner(request).subject
        ws = workspace(request)
        head = await asyncio.to_thread(_head, ws, cell_id)
        payload = head.get("payload") or {}
        try:
            folder = home_folder_name(cell_id, head["label"])
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        stored = payload.get("home_folder")
        if stored and stored != folder:
            raise HTTPException(409, f"The Cell already has the home folder {stored}")
        old_prefix, new_prefix = f"{primary_storage_home_prefix()}{cell_id}/", f"{primary_storage_home_prefix()}{folder}/"
        try:
            writer = B2HomeWriter()
            listed = await asyncio.to_thread(writer.list, writer.bucket, old_prefix)
        except (ObjectStoreError, ValueError) as exc:
            raise HTTPException(502, "The Cell's old folder could not be listed") from exc
        service = PlacementService(ws, dict(os.environ))
        metadata = (old_prefix + CELL_METADATA + "/", old_prefix + LEGACY_METADATA + "/")
        try:
            files = await _current(service, listed)
        except ObjectStoreError as exc:
            raise HTTPException(502, "The Cell's old folder could not be read") from exc
        if stored and not files:
            return {"cell_id": cell_id, "home_folder": folder, "state": "already_named", "moved_files": [],
                    "operation_id": None}

        header = await asyncio.to_thread(MembershipStore(ws)._revision, cell_id)
        package_ids = sorted(json.loads(header["packages_json"]))
        try:
            # The plan is saved first: it names its home from the folder given here, not from the Cell head, so a
            # refusal (a member that changed, a volume mismatch) leaves the Cell exactly as it was.
            plan = None
            if package_ids:
                plan = await service.plan(cell_id, {"request_key": "name-home:" + cell_id,
                                                    "membership_revision": header["revision"],
                                                    "container_directory": folder, "package_ids": package_ids}, actor)
            member_keys = {member["key"] for member in (plan or {}).get("members", [])}
            await asyncio.to_thread(_name_home, ws, cell_id, folder, old_prefix, new_prefix, actor)
            bucket = CellBucket(cell_id, new_prefix)
            await asyncio.to_thread(bucket.redefine)
            moved = await _move_others(service, old_prefix, new_prefix, files, member_keys, metadata)
            outcome = await asyncio.to_thread(write_home, ws, cell_id, bucket)
            if outcome["state"] != "written":
                raise HTTPException(502, outcome["error"])
            for key in files:  # the old folder's own metadata: rewritten at the new home just above
                if key.startswith(metadata):
                    await asyncio.to_thread(writer.delete, writer.bucket, key)
            if plan:
                await service.start(plan["plan_id"], plan["plan_digest"], actor)
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        except MoveFailed as exc:
            raise HTTPException(409, str(exc)) from exc
        except (CellBucketError, ObjectStoreError) as exc:
            raise HTTPException(502, str(exc)) from exc
        return {"cell_id": cell_id, "home_folder": folder, "state": "moving" if plan else "named",
                "moved_files": moved, "operation_id": plan["plan_id"] if plan else None}
