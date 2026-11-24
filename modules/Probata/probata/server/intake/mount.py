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

The Workbench screen reaches the same handlers at its own paths (BROWSER_ALIASES: /api/unit-catalog,
/api/context-reader, /api/intake/packages), with the Workbench sign-in mapped onto Intake's caller. That replaced the
Workbench relays to the Superindex (CP step 3b).

Not mounted yet:

- ``/context/containers`` (container_api): stays on the Superindex until C8 retires the old marks.
- ``/workspaces/...`` (surrealfs_api): its path is the Workbench's own unit-workspace route, which still relays to
  the Superindex; it moves with the relay removal, when browser identity is mapped onto Intake's caller.

Identity: these paths are tailnet-open like ``/v1`` (owner, 2026-10-31: internal calls trust the private tailnet).
They keep Intake's own header identity (X-Propria-Subject / X-Propria-Matter-Id), exactly as on the Superindex port
today. The Workbench identity middleware does not run on them. Exceptions (task gates, Claude Code · Opus 5.5 ·
2026-11-16; owner 11:13 "Just container creation, package membership and final commit to stores stops at me"):
starting package processing and reading its progress take only a verified identity (``verified_caller``: an agent's
Keycloak token or Matt's session, on ``/api/intake/packages/...``), and unit registration and the native ChatGPT run
take only Matt's own session (``owner_caller``); header identity is refused on all four.

Startup: Intake's ``prepare_schemas`` (idempotent DDL) runs in the background after the app starts; a database
that is down is logged and retried by the next request, as on the Superindex.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from typing import Any

from fastapi import FastAPI, Request

log = logging.getLogger(__name__)

INTAKE_OPEN_PREFIXES: tuple[str, ...] = ("/context/", "/surrealfs-dav")

ROUTER_MODULES: tuple[str, ...] = (
    "casebible_index.context.api",
    "casebible_index.investigation.context_reader",
    "casebible_index.investigation.unit_catalog",
    "casebible_index.investigation.synapse_api",
    "casebible_index.investigation.duckdb_api",
    "casebible_index.investigation.package_process",
    "casebible_index.investigation.native_chatgpt_api",
    "casebible_index.investigation.sbv_context",
    # The SBV streaming Activity publishes attachments here (/context/attachments/begin, chunks, complete). The
    # Superindex never mounted this router, so those calls answered 404 there; plan CP lists attachments.py.
    "casebible_index.investigation.attachments",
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
    _add_browser_aliases(app, [module.router for module in modules])
    _map_workbench_identity(app)
    _chain_schema_startup(app)
    return list(ROUTER_MODULES)


# The Workbench screen's paths for the same Intake handlers. They replace the Workbench relays
# (runtime/unit_catalog.py, context_reader.py, intake_packages.py) that forwarded each call to the
# Superindex with the signed-in subject and the configured matter (plan CP: no relay layer).
BROWSER_ALIASES: tuple[tuple[str, str, str], ...] = (
    ("GET", "/context/unit-catalog", "/api/unit-catalog"),
    ("POST", "/context/unit-catalog/commands/register", "/api/unit-catalog/commands/register"),
    ("GET", "/context/unit-catalog/{unit_id}", "/api/unit-catalog/{unit_id}"),
    ("GET", "/context/reader/source", "/api/context-reader/source"),
    ("PATCH", "/context/reader/source/annotation", "/api/context-reader/source/annotation"),
    ("GET", "/context/reader/generation", "/api/context-reader/generation"),
    ("GET", "/context/reader/records", "/api/context-reader/records"),
    ("GET", "/context/reader/original", "/api/context-reader/original"),
    ("GET", "/context/reader/records/{ordinal}/original", "/api/context-reader/records/{ordinal}/original"),
    ("POST", "/context/native-chatgpt/{unit_id}/run", "/api/native-chatgpt/{unit_id}/run"),
    ("GET", "/context/native-chatgpt/{unit_id}/run", "/api/native-chatgpt/{unit_id}/run"),
    ("GET", "/context/native-chatgpt/{unit_id}/conversations", "/api/native-chatgpt/{unit_id}/conversations"),
    ("GET", "/context/native-chatgpt/{unit_id}/original", "/api/native-chatgpt/{unit_id}/original"),
    ("POST", "/context/packages/{package_id}/process", "/api/intake/packages/{package_id}/process"),
    ("GET", "/context/packages/{package_id}/process", "/api/intake/packages/{package_id}/process"),
    (
        "GET",
        "/context/packages/{package_id}/process/{workflow_id}",
        "/api/intake/packages/{package_id}/process/{workflow_id}",
    ),
)


def _add_browser_aliases(app: FastAPI, routers: list[Any]) -> None:
    """Register each Intake handler a second time under the Workbench path the screen calls.

    Inputs: the app and the Intake routers just included. Output: none. Side effects: adds one route per alias,
    with the same endpoint, status code, response class and model. The source routes are read from the Intake
    routers themselves: FastAPI 0.141 attaches an included router lazily, so app.router.routes does not list its
    paths. Raises when a source route is missing, so a renamed Intake route fails loudly instead of silently
    dropping a Workbench path.
    """
    from fastapi.routing import APIRoute

    routes = {(m, r.path): r for router in routers for r in router.routes if isinstance(r, APIRoute) for m in r.methods}
    for method, source, target in BROWSER_ALIASES:
        route = routes.get((method, source))
        if route is None:
            raise RuntimeError(f"Intake route {method} {source} is missing; cannot serve {target}")
        app.add_api_route(
            target,
            route.endpoint,
            methods=[method],
            status_code=route.status_code,
            response_model=route.response_model,
            response_class=route.response_class,
            tags=["intake-workbench"],
            include_in_schema=route.include_in_schema,
        )


def _map_workbench_identity(app: FastAPI) -> None:
    """Make Intake's caller dependency read the Workbench sign-in on Workbench paths.

    On ``/api/...`` the Workbench identity middleware has set ``request.state.subject_uid``; the caller is that
    subject and the server's configured matter, exactly what the removed relays sent as X-Propria-Subject and
    X-Propria-Matter-Id. On the tailnet-open ``/context`` paths the middleware does not run, the state is empty,
    and Intake's own header identity applies unchanged.
    """
    from casebible_index import identity as intake_identity  # type: ignore[import-untyped]

    def workbench_identity(request: Request) -> Any:
        subject = str(getattr(request.state, "subject_uid", "") or "").strip()
        if not subject:
            return None
        from app.service.matter_mode import configured_matter_id  # type: ignore[import-not-found]

        return intake_identity.Identity(subject, str(configured_matter_id()))

    def caller(request: Request) -> Any:
        """Workbench sign-in on Workbench paths, else Intake's header identity."""
        return workbench_identity(request) or intake_identity.caller(request)

    def caller_with_matter(request: Request) -> Any:
        """Workbench sign-in on Workbench paths, else Intake's header identity with a required matter."""
        return workbench_identity(request) or intake_identity.caller_with_matter(request)

    def verified_caller(request: Request) -> Any:
        """Only the Workbench middleware's verified identity, with the approved matter; never identity headers.

        Task gates (owner 2026-11-16 11:13: agents start flows): an agent's verified Keycloak service-account token
        (principal ``keycloak-sa:<client>``, client on KEYCLOAK_JWT_ALLOWED_CLIENTS) or Matt's session. On the
        tailnet-open ``/context`` paths no middleware ran, so this answers 401 naming the ``/api`` path.
        """
        return workbench_identity(request) or intake_identity.verified_caller(request)

    def owner_caller(request: Request) -> Any:
        """Only Matt's own verified session (Container Studio's ``is_owner``); agents, devices and headers get 401/403.

        Task gates: for the older routes that create unit membership or commit output without a review pause.
        """
        verified = workbench_identity(request)
        if verified is None:
            return intake_identity.owner_caller(request)
        from fastapi import HTTPException

        try:
            from propria_containerkit.membership_api import is_owner  # type: ignore[import-not-found]
        except ImportError as exc:
            raise HTTPException(503, f"the owner check (propria_containerkit) is not installed: {exc}") from None
        if not is_owner(verified.subject, str(getattr(request.state, "principal", "") or "")):
            raise HTTPException(
                403,
                "Only Matt may do this; agents propose through Container Studio or start "
                "package processing, whose output waits for his commit",
            )
        return verified

    app.dependency_overrides[intake_identity.caller] = caller
    app.dependency_overrides[intake_identity.caller_with_matter] = caller_with_matter
    app.dependency_overrides[intake_identity.verified_caller] = verified_caller
    app.dependency_overrides[intake_identity.owner_caller] = owner_caller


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
