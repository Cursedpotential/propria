"""Container Studio inside the Platform API: the kit mounted at /api/studio and the live channel at /api/live.

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 (documents and /v1/studio/openapi.json registration; legacy Accept and
> /v1/units/import removed, owner approved retiring it)_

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

    Inputs: the Platform API app. Outputs: none. Side effects: mounts the kit's API (its own /api/... paths under
    /api/studio), registers the SSE route /api/live, and chains a lifespan step that connects the kit's working
    database and starts the live-query hub in the background. Startup never waits on SurrealDB, and connecting
    detects nothing (owner, 2026-11-11 22:59). The legacy Accept (the kit's /api/platform/* routes and the desktop
    build's /v1/units/import, which started ContainerAcceptWorkflowV2) is removed. Use this rather than mounting the
    kit by hand: Starlette does not run a mounted sub-app's lifespan.
    """
    studio = StudioMount.from_environment()
    hub = LiveHub.from_environment()
    # Registered before the mount: /v1/studio/... is the engine's tailnet-open read of the same listing.
    from server.studio.listing import register_listing

    register_listing(app, studio)
    from server.studio.processing_input import register_processing_input

    register_processing_input(app, studio)
    # /v1/studio/documents/... (container and package documents, package turns) and /v1/studio/openapi.json.
    from server.studio.documents import register_documents

    register_documents(app, studio)
    from server.studio.chat_reads import chat_router

    app.include_router(chat_router(studio))
    from server.studio.chat_passage_routes import passage_router

    app.include_router(passage_router(studio))
    from server.api.chat_claim_review import chat_claim_router

    app.include_router(chat_claim_router(studio))
    from server.api.account_comparison import account_comparison_router

    app.include_router(account_comparison_router(studio))
    from server.api.behavior_review import behavior_review_router

    app.include_router(behavior_review_router())
    from app.runtime.analysis_timeline import read_timeline

    app.add_api_route("/v1/analysis/timeline", read_timeline, methods=["GET"], operation_id="readAnalysisTimeline")
    # Worker callbacks use the established private /v1 surface, not the
    # browser-authenticated mount. Only an already reserved plan can execute.
    from server.studio.placement import register_internal_placement

    register_internal_placement(app, studio)
    app.mount("/api/studio", studio.app, name="container-studio")
    register_live_routes(app, hub)
    chain_lifespan(app, studio, hub)
    app.state.container_studio = studio
    app.state.live_hub = hub


__all__ = ["register_studio"]
