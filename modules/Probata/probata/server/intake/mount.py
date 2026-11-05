"""Serve the Intake context, catalog and SurrealFS routes from the Platform API.

Byline: Claude Code · Opus 5.5 · 2026-11-04. Owner, 2026-10-31: the Platform API is the one backend; the Intake
(Superindex) routes fold into it. Plan D7 / phase CP step 3: the platform backend talks to SurrealDB intake/context
itself. The routers are imported whole from ``casebible_index`` (modules/Consignatio/Intake/backend, installed into
the image from the named build context "intake"); nothing is copied or rewritten here.

Mounted at their native paths, so internal callers (the Go Activities, OpenList, INITE Brain) only change the host:

- ``/context`` (context records, sources, imports, generations), ``/context/reader``, ``/context/unit-catalog``,
  ``/context/synapse``, ``/context/duckdb``, ``/context/packages`` (package processing), ``/context/sbv`` (the SBV
  streaming sink).
- ``/surrealfs-dav`` (the OpenList / Brain WebDAV view; it checks its own Basic credential).

Not mounted yet:

- ``/context/containers`` (container_api): stays on the Superindex until C8 retires the old marks.
- ``/workspaces/...`` (surrealfs_api): its path is the Workbench's own unit-workspace route, which still relays to
  the Superindex; it moves with the relay removal, when browser identity is mapped onto Intake's caller.

Identity: these paths are tailnet-open like ``/v1`` (owner, 2026-10-31: internal calls trust the private tailnet).
They keep Intake's own header identity (X-Propria-Subject / X-Propria-Matter-Id), exactly as on the Superindex port
today. The Workbench identity middleware does not run on them.

Startup: Intake's ``prepare_schemas`` (idempotent DDL) runs in the background after the app starts; a database
that is down is logged and retried by the next request, as on the Superindex.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from typing import Any

from fastapi import FastAPI

log = logging.getLogger(__name__)

INTAKE_OPEN_PREFIXES: tuple[str, ...] = ("/context/", "/surrealfs-dav")

ROUTER_MODULES: tuple[str, ...] = (
    "casebible_index.context.api",
    "casebible_index.investigation.context_reader",
    "casebible_index.investigation.unit_catalog",
    "casebible_index.investigation.synapse_api",
    "casebible_index.investigation.duckdb_api",
    "casebible_index.investigation.package_process",
    "casebible_index.investigation.sbv_context",
    "casebible_index.surrealfs_webdav",
)


def register_intake(app: FastAPI) -> list[str]:
    """Include the Intake routers in the Platform API and run their schema DDL in the background at startup.

    Inputs: the Platform API app. Output: the module names mounted (empty when casebible_index is not installed).
    Side effects: adds the routers, chains a lifespan step. Register it before the Workbench, whose SPA catch-all
    must stay last, and pass INTAKE_OPEN_PREFIXES to the Workbench as open prefixes.
    """
    import importlib

    try:
        modules = [importlib.import_module(name) for name in ROUTER_MODULES]
    except ModuleNotFoundError as exc:
        log.error("Intake routes are not mounted: %s (casebible_index is not installed in this image)", exc)
        return []
    for module in modules:
        app.include_router(module.router)
    _chain_schema_startup(app)
    return list(ROUTER_MODULES)


async def _prepare_schemas() -> None:
    """Run Intake's idempotent schema DDL once; log a failure instead of stopping the app."""
    try:
        from casebible_index.investigation.synapse_activity import (  # type: ignore[import-untyped]
            prepare_schemas,
        )

        await prepare_schemas()
        log.info("Intake schema DDL ran at startup")
    except Exception as exc:  # noqa: BLE001 - same contract as the Superindex: the next request retries
        log.error(
            "Intake schema DDL did not run at startup (%s: %s). Fix the PROPRIA_WORKSPACE_* settings or the "
            "database; the next request retries it.",
            type(exc).__name__,
            exc,
        )


def _chain_schema_startup(app: FastAPI) -> None:
    """Wrap the app's lifespan so the schema DDL starts in the background after the original lifespan."""
    original: Callable[[Any], AbstractAsyncContextManager[Any]] = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(target: Any) -> AsyncIterator[Any]:
        """Run the original lifespan, then start Intake's schema DDL without waiting for it."""
        async with original(target) as state:
            task = asyncio.create_task(_prepare_schemas(), name="intake-prepare-schemas")
            try:
                yield state
            finally:
                if not task.done():
                    task.cancel()
                    with suppress(asyncio.CancelledError, Exception):
                        await task

    app.router.lifespan_context = lifespan
