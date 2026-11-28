"""Give existing processors exact read pins for current adopted Studio members."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query

from .workspace_snapshot import read_workspace_catalog


class ProcessingInput:
    """Resolve current adopted membership through the existing filesystem overlay."""

    def __init__(self, studio: Any):
        self.studio = studio

    async def home_folder(self, container_id: str) -> str:
        """The container's STORED home folder (legacy ``<ctr_id>`` when none); a metadata read, never recomputed."""
        from propria_containerkit.listing import stored_home_folder

        studio = self.studio
        if studio.workspace is None or getattr(studio.app.state, "database_error", None):
            raise HTTPException(503, "Container Studio membership is not connected")
        row = await asyncio.to_thread(studio.workspace.get_created_container, container_id)
        if row is None:
            raise HTTPException(404, "Created container not found")
        return stored_home_folder(row, container_id)

    async def workspace_snapshot(self, package_id: str, revision: str, receipt_id: str) -> dict:
        """Read one complete finalized Studio placement for the current adopted package."""
        from casebible_index.object_store import ObjectStoreError
        from propria_containerkit.membership import MembershipError

        studio = self.studio
        placement = getattr(studio.app.state, "placement_service", None)
        if placement is None or studio.workspace is None or getattr(studio.app.state, "database_error", None):
            raise HTTPException(503, "Studio placement authority is unavailable")

        try:
            store = placement.store()
            selection = (studio.workspace, store, package_id, revision, receipt_id)
            snapshot = await asyncio.to_thread(read_workspace_catalog, *selection)
            async with placement.object_store() as objects:
                checked = set()
                for member in snapshot["members"]:
                    original = member["originals"][0]
                    if original["bucket"] != objects.bucket:
                        raise HTTPException(409, "Studio placement destination is outside the configured B2 bucket")
                    key, version = original["key"], original["provider_version_id"]
                    if (key, version) in checked:
                        continue
                    pin = await objects.head_optional(key, version)
                    if pin is None or pin["version"] != version or pin["size"] != member["byte_length"]:
                        raise HTTPException(409, "A Studio placement destination no longer verifies at its recorded version")
                    checked.add((key, version))
            # Placement HEADs may take time. Refuse a membership or relocation change during verification.
            current = await asyncio.to_thread(read_workspace_catalog, *selection)
            if snapshot != current:
                raise HTTPException(409, "Studio placement changed during workspace verification")
            return snapshot
        except MembershipError as exc:
            raise HTTPException(exc.status, str(exc)) from None
        except (ObjectStoreError, httpx.HTTPError):
            raise HTTPException(503, "Studio placement storage is unavailable") from None

    async def require_home(self, package_id: str, *, wait: bool = True) -> dict:
        """Make sure an adopted package is in its home, moving it there first when it is not.

        Matt 2026-11-23 17:03: approving a package IS the move, and processing runs from
        ``<container home>/<package name>/``. A package adopted before that code existed (or whose move never ran) is
        moved now, by the same plan-and-start his approval runs (``PlacementService.move_approved``), under his stored
        approval (``documents.APPROVER``: an adoption is only ever committed with it) and a key naming the package and
        the container's current revision, so every caller converges on one plan. With ``wait`` the call returns once
        that move has finished; without it, right after the move started (``moving: True``). Output: the placement
        status (``package_status`` ``placed``), or with ``moving`` the started plan. A move that fails answers 409 with
        the move's own error. A package nobody adopted answers 404: there is nothing approved to move.
        Byline: Claude Code · Opus 5.5 · 2026-11-24.
        """
        service = getattr(self.studio.app.state, "placement_service", None)
        if service is None:
            raise HTTPException(503, "Container placement is unavailable, so the package's home cannot be checked")
        from propria_containerkit.documents import APPROVER
        from propria_containerkit.membership import MembershipError
        from temporalio.client import WorkflowFailureError

        try:
            status = await service.placement_status(package_id=package_id, limit=1)
            if status.get("package_status") == "placed":
                return status
            if status.get("package_status") == "not_adopted":
                raise HTTPException(404, "This package was never added to a container, so there is nothing to move "
                                         "or process")
            cid, revision = status["container_id"], status["membership_revision"]
            move = await service.move_approved(cid, revision, [package_id], APPROVER,
                                               f"{package_id}:move:{cid}:revision:{revision}")
        except MembershipError as exc:
            raise HTTPException(exc.status, f"The package could not be moved into its container: {exc}") from None
        if not wait:
            return status | {"moving": True, "placement": move}
        try:
            await (await service.client()).get_workflow_handle(move["workflow_id"]).result()
        except WorkflowFailureError as exc:
            cause = getattr(exc, "cause", None) or exc
            raise HTTPException(409, f"Moving the package into its container failed: {getattr(cause, 'message', None) or cause}") from None
        return await service.placement_status(package_id=package_id, limit=1)

    async def read(self, package_id: str, *, wait: bool = True) -> dict:
        """Read and HEAD-verify exact current locations without rewriting saved source identity.

        Inputs: an existing adopted package ID. Output: the current committed
        membership revision and engine-shaped member pins. Effects: hosted
        metadata reads only. Pick before package processing or source registration;
        no legacy candidate rows, new adoption, byte copy, hashing or custody gate.
        Refuses (409) a package with any member that has no exact B2 version through
        its placement record or the Unity index, naming each member and its reason
        (``original_sources``; the reason adoption recorded when it could not pin it).
        Claude Code · Opus 5.5 · 2026-11-16 (task studio).
        """
        studio = self.studio
        if studio.workspace is None or getattr(studio.app.state, "database_error", None):
            raise HTTPException(503, "Container Studio membership is not connected")
        package = await asyncio.to_thread(studio.workspace.package_document, package_id, member_limit=5000)
        if not package or not package.get("adopted"):
            raise HTTPException(404, "Package is not adopted into a current working container")
        cid = package["owner_container_id"]
        filesystem = getattr(studio.app.state, "container_filesystem", None)
        if filesystem is None:
            raise HTTPException(503, "Container source-location resolver is unavailable")
        home = await self.require_home(package_id, wait=wait)
        if home.get("moving"):
            # Started, not finished: the run's resolve step reads this again with ``wait`` (Matt 2026-11-23 17:03).
            return {"contract": "container-studio.processing-input/v1", "container_id": cid, "package_id": package_id,
                    "moving": True, "placement": home["placement"], "members": []}
        # A member with no exact B2 version anywhere (placement record or Unity row) is refused by original_sources
        # with each member's reason, including the reason adoption recorded (``unpinned_reason``). A member adopted
        # before pinning existed but located through its placement record is processed (task studio, 2026-11-16).
        selected = await filesystem.original_sources(cid, package_id)
        members = []
        async with filesystem.placement.object_store() as objects:
            for original in selected["sources"]:
                association, location = original["association"], original["location"]
                pin = await objects.head_optional(location["key"], location["version"])
                if pin is None or pin["size"] != location["size"] or pin["version"] != location["version"]:
                    raise HTTPException(
                        409, "Recorded source location no longer matches its B2 version/size; refresh its location"
                    )
                source = association["source"]
                occurrence = await asyncio.to_thread(studio.workspace._read, "cs_occurrence", source["observation_id"])
                path = (occurrence or {}).get("path") or association.get("container_relative_path")
                if not path:
                    raise HTTPException(409, "Adopted member is missing its original path")
                members.append(
                    {
                        "path": path,
                        "member_id": source["observation_id"],
                        "occurrence_id": "",
                        "version_id": "",
                        "source_kind": package.get("kind")
                        if package.get("kind") in {"ai_conversation", "human_messaging", "document", "image", "geodata"}
                        else "",
                        "source_ref": "b2://" + location["bucket"] + "/" + location["key"],
                        "b2_version": location["version"],
                        "byte_length": location["size"],
                        "record_pointer": source.get("internal_locator"),
                        "role": "container_source",
                        "adopted_role": association.get("role"),
                        "membership_source": source,
                        "location_receipt": original.get("location_receipt"),
                        "membership_revision": selected["membership_revision"],
                        "consolidated": original["consolidated"],
                    }
                )
        if not members:
            raise HTTPException(409, "Adopted package has no included source associations")
        identity = package.get("identity") or {}
        return {
            "contract": "container-studio.processing-input/v1",
            "container_id": cid,
            # The container's stored home folder: workers write derived output under it (Matt 2026-11-23 08:36).
            "home_folder": await self.home_folder(cid),
            "package_id": package_id,
            "membership_revision": selected["membership_revision"],
            "thread_identity": {key: identity[key] for key in ("thread_path", "account_id") if identity.get(key)},
            "members": members,
        }


def register_processing_input(app: FastAPI, studio: Any) -> None:
    """Register private source-resolution reads and the in-process processing adapter.

    Inputs: the existing Platform app and Studio mount. Output: none. Effects:
    registration only; the existing private /v1 trust boundary remains in force.
    Workers use the route; the colocated start handler uses the same reader.
    """
    reader = ProcessingInput(studio)
    app.state.studio_processing_input = reader

    @app.get("/v1/studio/containers/{container_id}/home", tags=["container-listing"],
             operation_id="v1_studio_container_home")
    async def container_home(container_id: str) -> dict:
        """Return one created container's stored home folder: ``{container_id, home_folder}``. Metadata read only."""
        return {"container_id": container_id, "home_folder": await reader.home_folder(container_id)}

    @app.get(
        "/v1/studio/packages/{package_id}/processing-input",
        tags=["container-listing"],
        operation_id="v1_studio_package_processing_input",
    )
    async def processing_input(package_id: str) -> dict:
        """Resolve one adopted package to current exact source locations for the existing engine.

        Inputs: package ID. Output: saved membership/source identity plus exact
        B2 read locators, sizes and versions from the package's home. Effects:
        reads; an adopted package not yet in its home is moved there first and
        this answers once the move finished. Never changes membership or starts processing.
        """
        return await reader.read(package_id)

    @app.get(
        "/v1/studio/packages/{package_id}/workspace-snapshot",
        tags=["container-listing"],
        operation_id="v1_studio_package_workspace_snapshot",
    )
    async def workspace_snapshot(
        package_id: str,
        revision: str = Query(pattern=r"^[1-9][0-9]{0,18}$"),
        receipt_id: str = Query(pattern=r"^[A-Za-z0-9_.:-]{1,256}$"),
    ) -> dict:
        return await reader.workspace_snapshot(package_id, revision, receipt_id)
