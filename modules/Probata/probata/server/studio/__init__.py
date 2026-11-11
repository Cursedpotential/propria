"""Container Studio inside the Platform API: the kit mounted at /api/studio and the live channel at /api/live.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (documents and /v1/studio/openapi.json registration)_

Plan: docs/planning/container-studio-20261104/PLAN.html, D9 (mount) and D10 (live queries). One call,
``register_studio(app)``, wires both into the Platform API. Nothing here blocks startup on SurrealDB: an
unreachable database or a missing kit becomes a clear error at /api/studio and on the live channel.
"""

from __future__ import annotations

from fastapi import FastAPI

from server.studio.accept import AcceptService, register_accept
from server.studio.live import LiveHub, register_live_routes
from server.studio.mount import StudioMount, chain_lifespan


def register_studio(app: FastAPI) -> None:
    """Mount Container Studio at /api/studio, add GET /api/live and POST /v1/units/import to the Platform API.

    Inputs: the Platform API app. Outputs: none. Side effects: mounts the kit's Unit API (its own /api/...
    paths under /api/studio, with its Accept route wired to AcceptService in-process), registers the SSE route
    /api/live and the desktop build's Accept door /v1/units/import (plan C4), and chains a lifespan step that connects the
    kit's working database and starts the live-query hub in the background. Startup never waits on SurrealDB.
    Use this rather than mounting the kit by hand: Starlette does not run a mounted sub-app's lifespan.
    """
    accept = AcceptService()
    studio = StudioMount.from_environment(accept=accept.import_bundle, accept_status=accept.status)
    accept.workspace = studio.workspace
    hub = LiveHub.from_environment()
    # Registered before the mount: /v1/studio/... is the engine's tailnet-open read of the same listing.
    from server.studio.listing import register_listing

    register_listing(app, studio)
    # /v1/studio/documents/... (container and package documents, package turns) and /v1/studio/openapi.json.
    from server.studio.documents import register_documents

    register_documents(app, studio)
    app.mount("/api/studio", studio.app, name="container-studio")
    register_live_routes(app, hub)
    register_accept(app, accept)
    chain_lifespan(app, studio, hub, stop_accept=accept.stop)
    app.state.container_studio = studio
    app.state.live_hub = hub
    app.state.container_accept = accept


__all__ = ["register_studio"]
