"""Container Studio inside the Platform API: the kit mounted at /api/studio and the live channel at /api/live.

Plan: docs/planning/container-studio-20261104/PLAN.html, D9 (mount) and D10 (live queries). One call,
``register_studio(app)``, wires both into the Platform API. Nothing here blocks startup on SurrealDB: an
unreachable database or a missing kit becomes a clear error at /api/studio and on the live channel.
"""

from __future__ import annotations

from fastapi import FastAPI

from server.studio.live import LiveHub, register_live_routes
from server.studio.mount import StudioMount, chain_lifespan


def register_studio(app: FastAPI) -> None:
    """Mount Container Studio at /api/studio and add GET /api/live to the Platform API.

    Inputs: the Platform API app. Outputs: none. Side effects: mounts the kit's Unit API (its own /api/...
    paths under /api/studio), registers the SSE route /api/live, and chains a lifespan step that connects the
    kit's working database and starts the live-query hub in the background. Startup never waits on SurrealDB.
    Use this rather than mounting the kit by hand: Starlette does not run a mounted sub-app's lifespan.
    """
    studio = StudioMount.from_environment()
    hub = LiveHub.from_environment()
    app.mount("/api/studio", studio.app, name="container-studio")
    register_live_routes(app, hub)
    chain_lifespan(app, studio, hub)
    app.state.container_studio = studio
    app.state.live_hub = hub


__all__ = ["register_studio"]
