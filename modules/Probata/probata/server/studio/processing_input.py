"""Give existing processors exact read pins for current adopted Studio members."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, HTTPException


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

    async def require_home(self, package_id: str) -> dict:
        """Refuse (409) a package that is not in its home: processing starts only from the package's folder.

        Matt 2026-11-23 17:03 (``docs/OWNER-RULES.md``; the 2026-11-18 08:54 ruling restated): once he approves a
        package it is moved into ``<container home>/<package name>/``, and processing runs from there. This is a
        correctness check, not an approval gate: the same placement status the Workbench shows
        (``PlacementService.placement_status``: a file is placed only when its verified publication put it in its
        package folder). Output: that status when ``package_status`` is ``placed``. Raises 409 with ``This package has
        not been moved into its container yet`` and the state (``not_placed``, ``partial``, ``not_adopted``), 503
        when placement is not registered. Byline: Claude Code · Opus 5.5 · 2026-11-23.
        """
        service = getattr(self.studio.app.state, "placement_service", None)
        if service is None:
            raise HTTPException(503, "Container placement is unavailable, so the package's home cannot be checked")
        from propria_containerkit.membership import MembershipError

        try:
            status = await service.placement_status(package_id=package_id, limit=1)
        except MembershipError as exc:
            raise HTTPException(409, f"This package has not been moved into its container yet: {exc}") from None
        if isinstance(status, dict) and status.get("package_status") == "placed":
            return status
        state = status.get("package_status") if isinstance(status, dict) else None
        row = next((p for p in (status or {}).get("packages", []) if p.get("package_id") == package_id), {})
        home = ((status or {}).get("home") or {}).get("prefix") or "its container home"
        raise HTTPException(409, f"This package has not been moved into its container yet (placement state: "
                                 f"{state or 'unknown'}; {row.get('placed', 0)} of {row.get('files', 0)} files are "
                                 f"in its package folder under {home}). Processing starts only from the package's "
                                 f"home: approve adding it to the container, which moves it, then process it.")

    async def read(self, package_id: str) -> dict:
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
        await self.require_home(package_id)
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
        verified B2 read locators, sizes and versions. Effects: metadata reads
        only; never copies files, changes membership or starts processing.
        """
        return await reader.read(package_id)
