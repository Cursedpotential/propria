"""Container listing for internal callers (the Go engine) on the Platform API's open /v1 prefix.

> _Byline: Claude Code · Opus 5.5 · 2026-11-09; operation IDs and tags 2026-11-11_

The same read as the kit's ``/api/studio/api/listing/...`` routes, which sit behind the Workbench sign-in.
Internal services trust the private tailnet (owner, 2026-10-31), so these routes add no token. Contract:
``container-studio.listing/v1`` (``propria_containerkit.listing``).
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse


def register_listing(app: FastAPI, studio: Any) -> None:
    """Add GET /v1/studio/containers and GET /v1/studio/containers/{id} reading Container Studio's workspace.

    Inputs: the Platform API app and the StudioMount. Output: none. Side effects: two read-only routes.
    A 503 names the reason when the kit is missing or its working database is not connected.
    """

    def listing():
        """The kit's ContainerListing on the connected workspace, or a 503 naming why it is unavailable."""
        if studio.workspace is None:
            raise HTTPException(503, studio.error or "Container Studio is not mounted")
        error = getattr(studio.app.state, "database_error", None)
        if error:
            raise HTTPException(503, error)
        from propria_containerkit.listing import ContainerListing

        return ContainerListing(studio.workspace)

    async def run(operation, *args):
        """Run a sync kit read in a worker thread and map its typed errors to HTTP."""
        from propria_containerkit.membership import MembershipError

        try:
            return await asyncio.to_thread(operation, *args)
        except MembershipError as exc:
            return JSONResponse({"error": exc.error}, status_code=exc.status)

    @app.get("/v1/studio/containers", tags=["container-listing"], operation_id="v1_studio_list_containers",
             summary="List working containers with a committed membership revision")
    async def v1_studio_containers(after: str = "", limit: int = Query(100, ge=1, le=500)) -> Any:
        """List working containers with a committed membership revision (head revision, counts, B2 home).

        Inputs: ``after`` (previous ``next_cursor``), ``limit`` 1-500. Output: ``{contract, containers,
        next_cursor}``. Read-only. Use ``/v1/studio/containers/{id}`` for packages and files.
        """
        return await run(listing().containers, after, limit)

    @app.get("/v1/studio/containers/{container_id}", tags=["container-listing"],
             operation_id="v1_studio_get_container_listing",
             summary="One working container's packages and a page of its files with B2 locators")
    async def v1_studio_container(container_id: str, revision: int | None = Query(None, ge=1), after: str = "",
                                  limit: int = Query(500, ge=1, le=2000)) -> Any:
        """One container's packages and a page of its included files with B2 locators and hashes.

        Inputs: container ID, ``revision`` (default head), ``after`` cursor (bound to the revision), ``limit``
        1-2000. Output: the container head, ``packages``, ``files``, ``next_cursor``. Read-only.
        """
        return await run(listing().container, container_id, revision, after, limit)
