"""Production HTTP host for the Platform API: a plain FastAPI process and platform-owned routers.

No authentication layer lives here: the private tailnet is the boundary. Startup builds no optional
dependency; every route reaches its store when it is called and reports its own failure. Durable
orchestration belongs to Temporal, MCP publication to ContextForge, model routing to the LiteLLM proxy.

Byline: Codex · GPT-5.6-Sol · 2026-08-29
Byline: Claude Code · Opus 5.5 · 2026-10-31 — bearer and Tailnet auth, startup recovery, R2 secret and native
evidence runtime removed; the app builds nothing at startup.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException


def _evidence_search_not_enabled() -> Any:
    """Answer an evidence search request with a clear 501 until a SurrealDB-backed search exists."""
    raise HTTPException(501, "evidence search is not enabled: the evidence phase has not started")


def create_app() -> FastAPI:
    """Build the production FastAPI app from platform-owned routers only."""

    app = FastAPI(title="Platform API")

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Return liveness only; it probes no dependency."""
        return {"status": "ok"}

    @app.post("/v1/evidence/search")
    @app.post("/v1/operator/evidence/search")
    async def evidence_search() -> Any:
        """Reject evidence search with 501; the evidence store is empty and search is not built."""
        return _evidence_search_not_enabled()

    from server.api.case_management_routes import register_case_management_routes
    from server.api.context_retrieval_routes import register_context_retrieval_routes
    from server.api.entity_routes import register_entity_routes
    from server.api.ingest_routes import register_ingest_routes
    from server.api.inspect_routes import register_inspect_routes
    from server.api.knowledge_reconcile_routes import register_knowledge_reconcile_routes
    from server.api.repair_routes import router as repair_router
    from server.api.run_routes import register_run_routes

    register_run_routes(app)
    register_inspect_routes(app)
    register_ingest_routes(app)
    register_entity_routes(app)
    register_case_management_routes(app)
    register_context_retrieval_routes(app)
    register_knowledge_reconcile_routes(app)
    app.include_router(repair_router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server.api.main:app", host="0.0.0.0", port=8000, reload=False)
