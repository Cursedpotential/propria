"""Assemble the Workbench surface (routers, identity middleware, static web build) onto a FastAPI app.

One Probata backend (owner, 2026-10-31): the Probata Platform API (``server/api/main.py``) is the one
process behind the Workbench screen. It imports this package as a library and calls
:func:`register_workbench`; the standalone ``main.py`` calls the same function for local runs and tests,
so there is one list of Workbench routes, not two.

Byline: Claude Code · 2026-11-04 (moved out of main.py for the one-backend fold)
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Iterable
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, Response

from app.config import settings
from app.runtime import (
    analysis,
    analysis_timeline,
    atomic_tool_actions,
    case_identity,
    case_management,
    chat,
    classification,
    compare,
    context_packages,
    context_sources,
    conversation_actions,
    copilot,
    discovery,
    documents,
    entity_extraction,
    errors,
    files,
    health,
    imported,
    inspect,
    intake_discovery,
    knowledge,
    knowledge_review,
    metrics,
    proffer,
    proffer_batch,
    proffer_repair_plan,
    proffer_resources,
    repairs,
    review_overlays,
    run_events,
    runs,
    sentiment,
    source_inspection,
    service_port_registry,
    source_unit_marks,
    tools,
    upload,
)
from app.runtime.auth import authentication_middleware

logger = logging.getLogger("workbench")

# Order matters only for overlapping paths; it matches the pre-fold main.py exactly.
WORKBENCH_ROUTERS = (
    health.router,
    service_port_registry.router,
    analysis.router,
    analysis_timeline.router,
    context_sources.router,
    context_packages.router,
    intake_discovery.router,
    upload.router,
    proffer.router,
    proffer_batch.router,
    proffer_repair_plan.router,
    proffer_resources.router,
    entity_extraction.router,
    source_inspection.router,
    source_unit_marks.router,
    review_overlays.router,
    files.router,
    documents.router,
    runs.router,
    run_events.router,
    inspect.router,
    knowledge.router,
    knowledge_review.router,
    conversation_actions.router,
    atomic_tool_actions.router,
    imported.router,
    discovery.router,
    case_management.router,
    case_identity.router,
    chat.router,
    tools.router,
    repairs.router,
    copilot.router,
    metrics.router,
    classification.router,
    sentiment.router,
    compare.router,
)

_SPA_RESERVED_PREFIXES = frozenset({"api", "docs", "health", "openapi.json", "redoc", "v1"})


def _scoped_authentication(
    open_prefixes: tuple[str, ...],
    identity_required: Callable[[str, str], bool] | None = None,
) -> Callable[[Request, Callable[[Request], Awaitable[Response]]], Awaitable[Response]]:
    """Build the Workbench identity middleware, skipping paths another owner serves without it.

    Inputs: path prefixes that bypass Workbench identity (the Platform API's internal ``/v1/`` routes,
    which tailnet services call without an Authentik identity). Output: a ``BaseHTTPMiddleware``
    dispatch. Side effects: none beyond :func:`authentication_middleware`, which stores the principal
    and subject on ``request.state`` for every other path.
    """

    async def dispatch(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        """Pass an open-prefix request straight through; authenticate every other one."""
        path = request.url.path
        if open_prefixes and path.startswith(open_prefixes) and not (
            identity_required and identity_required(path, request.method)
        ):
            return await call_next(request)
        return await authentication_middleware(request, call_next)

    return dispatch


def _allows_spa_fallback(path: str) -> bool:
    """Return whether an unknown path may be a client-side Workbench route."""

    normalized = path.lstrip("/")
    first_segment = normalized.split("/", 1)[0]
    final_segment = normalized.rsplit("/", 1)[-1]
    return first_segment not in _SPA_RESERVED_PREFIXES and "." not in final_segment


class WorkbenchStaticFiles(StaticFiles):
    """Serve real assets normally and fall back to Vite's SPA entry document.

    API routers are mounted before this catch-all. Extensionless browser routes
    resolve to ``index.html`` so TanStack Router can restore deep links, while a
    missing asset-like path remains a real 404 instead of receiving HTML.
    """

    async def get_response(self, path: str, scope):  # type: ignore[override]
        """Answer one static request, falling back to ``index.html`` for client-side routes."""
        request_path = str(scope.get("path") or path)
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as error:
            if error.status_code == 404 and _allows_spa_fallback(request_path):
                return _cached(FileResponse(Path(self.directory) / "index.html"), request_path)  # type: ignore[arg-type]
            raise
        if response.status_code == 404 and _allows_spa_fallback(request_path):
            return _cached(FileResponse(Path(self.directory) / "index.html"), request_path)  # type: ignore[arg-type]
        return _cached(response, request_path)


def _cached(response, request_path: str):
    """Entry document always revalidates; content-hashed assets never change.

    Without this the browser cached index.html heuristically, and after every
    deploy it kept pointing at a deleted hashed bundle: a blank white page until
    a hard refresh (found live 2026-09-20, Claude Code · Fable 5.1).
    """
    if response.status_code == 200:
        hashed_asset = request_path.startswith("/assets/")
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed_asset else "no-cache"
    return response


def register_workbench(
    app: FastAPI,
    *,
    open_prefixes: Iterable[str] = (),
    identity_required: Callable[[str, str], bool] | None = None,
    mount_static: bool = True,
) -> FastAPI:
    """Add every Workbench API route, its identity middleware and the web build to *app*.

    Inputs: the FastAPI app to extend; ``open_prefixes``, path prefixes that skip Workbench identity
    (the host's own internal routes); ``identity_required``, a rule for paths under those prefixes that still need
    identity (the platform's decision routes, ``server.decider.needs_identity``); ``mount_static``, whether to mount the web build at ``/``.
    Output: the same app. Side effects: registers error handlers, timing and identity middleware, the
    Workbench routers (all under ``/api`` plus ``/health``), a startup warm-up for the Imported view, and
    the SPA catch-all, which is mounted last so it never shadows a route. Routes the host registered
    first win on identical paths (the Platform API keeps its own ``/health``). Call it after the host's
    own routes and once per app.
    """

    errors.install(app)
    app.add_middleware(BaseHTTPMiddleware, dispatch=metrics.timing_middleware)
    # Added after timing so identity is the outermost boundary around the API and the static frontend.
    app.add_middleware(BaseHTTPMiddleware, dispatch=_scoped_authentication(tuple(open_prefixes), identity_required))

    for router in WORKBENCH_ROUTERS:
        app.include_router(router)

    # Agent Chat belongs to this authenticated surface and uses the platform's
    # existing stores/proxy. Mount it before the static SPA, with no startup I/O.
    from server.api.agent_chat_routes import register_agent_chat

    register_agent_chat(app)

    @app.on_event("startup")
    async def _warm_imported_run_state() -> None:
        """Start the Imported view's slow run-state read before the first phone asks; never block boot."""
        from app.service import imported as imported_service

        try:
            imported_service.warm()
        except Exception:  # never block boot on a read that only decorates a status label
            logger.warning("Imported run-state warm-up did not start", exc_info=True)

    if mount_static:
        static_dir = Path(settings.static_dir)
        if static_dir.is_dir():
            app.mount("/", WorkbenchStaticFiles(directory=str(static_dir), html=True), name="static")
            logger.info("Serving static frontend from %s", static_dir)
        else:
            logger.info("STATIC_DIR %s not found; no frontend mounted", static_dir)
    return app
