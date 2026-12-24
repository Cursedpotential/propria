"""Production HTTP host for the Platform API: a plain FastAPI process and platform-owned routers.

The platform's own routes (/health, /v1/*) have no authentication layer: the private tailnet is the boundary.
The Workbench routes it also serves keep the Workbench identity middleware. Startup builds no optional
dependency; every route reaches its store when it is called and reports its own failure. Durable
orchestration belongs to Temporal, MCP publication to ContextForge, model routing to the LiteLLM proxy.

Byline: Codex · GPT-5.6-Sol · 2026-08-29
Byline: Claude Code · Opus 5.5 · 2026-10-31 — bearer and Tailnet auth, startup recovery, R2 secret and native
evidence runtime removed; the app builds nothing at startup.
Byline: Claude Code · 2026-11-04 — one Probata backend: the Workbench API routes and web build are served here.
Byline: Claude Code · Opus 5.5 · 2026-11-16 — review decision routes (server/review, E1 task S2) registered.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI

# The Workbench API package (top-level ``app``) lives in this repository and is imported as a library.
_WORKBENCH_API_DIR = Path(__file__).resolve().parents[2] / "modules" / "workbench" / "api"


def create_app() -> FastAPI:
    """Build the one Probata backend: platform routers, then the Workbench surface.

    Inputs: none (settings come from the environment when a route runs). Output: the FastAPI app.
    Side effects: puts ``modules/workbench/api`` on ``sys.path`` so its ``app`` package imports. Routes:
    ``/health`` and ``/v1/*`` are the platform's internal tailnet API with no identity check; every
    Workbench route (``/api/*``) and the web build at ``/`` sit behind the Workbench identity middleware
    (Authentik headers on the Traefik door, Tailscale identity on svc:workbench), as before the fold.
    """

    from server.api.knowledge_routes import evidence_search_not_enabled

    app = FastAPI(title="Probata Platform API")

    @app.get("/health")
    async def health() -> dict[str, str]:
        """Return liveness only; it probes no dependency."""
        return {"status": "ok"}

    @app.post("/v1/evidence/search")
    @app.post("/v1/operator/evidence/search")
    async def evidence_search() -> Any:
        """Reject evidence search with 501; the evidence store is empty and search is not built."""
        return evidence_search_not_enabled()

    from server.api.case_management_routes import register_case_management_routes
    from server.api.entity_routes import register_entity_routes
    from server.api.knowledge_routes import register_knowledge_routes
    from server.api.inspect_routes import (
        inspect_schemas,
        inspect_table,
        list_normalized_records,
        register_inspect_routes,
    )
    from server.api.knowledge_reconcile_routes import register_knowledge_reconcile_routes
    from server.api.repair_routes import router as repair_router
    from server.api.run_routes import register_run_routes

    register_run_routes(app)
    register_inspect_routes(app)
    register_knowledge_routes(app)
    register_entity_routes(app)
    from server.api.activity_routes import register_activity_routes
    from server.api.errors import register_error_shape
    from server.api.message_sentiment_routes import router as message_sentiment_router
    from server.api.message_semantic_routes import router as message_semantic_router
    from server.api.sms_routes import register_sms_routes
    from server.api.sms_export import register_sms_export_routes
    from server.api.vault_worker import register_vault_worker

    register_error_shape(app)
    register_activity_routes(app)
    register_sms_routes(app)
    register_sms_export_routes(app)
    app.include_router(message_sentiment_router)
    app.include_router(message_semantic_router)
    register_vault_worker(app)
    register_case_management_routes(app)
    register_knowledge_reconcile_routes(app)
    app.include_router(repair_router)

    # Studio registers the Workbench timeline reader during startup.
    workbench_dir = str(_WORKBENCH_API_DIR)
    if workbench_dir not in sys.path:
        sys.path.append(workbench_dir)

    # Container Studio mount (/api/studio) and its live-query channel register here, before the Workbench,
    # whose SPA catch-all must stay last.
    from server.studio import register_studio

    register_studio(app)

    from server.api.cell_apply import register_cell_apply
    from server.api.cell_home import register_cell_home
    from server.api.cell_routes import register_cell_routes

    register_cell_routes(app)
    register_cell_apply(app)
    register_cell_home(app)

    from server.api.intermediate_routes import register_intermediate_routes

    register_intermediate_routes(app)

    # Platform catalog commands the Platform API owns directly (plan D7): unit purge for live-test cleanup.
    from server.catalog import register_unit_purge

    register_unit_purge(app)

    # Matt's review decisions on a package run (E1 §2c, task S2; Claude Code · Opus 5.5 · 2026-11-16): /api/review/*
    # sits behind the Workbench identity middleware; /v1/reviews/decisions/{id} is the workflow's read-only lookup.
    from server.review import register_review_routes

    register_review_routes(app)

    from server.review.sbv_selection_routes import register_sbv_selection_routes

    register_sbv_selection_routes(app)

    # Matt's clear of a package run and the go-live clean slate (task runclear; Claude Code · Opus 5.5 · 2026-11-21).
    from server.review.clear_routes import register_clear_routes

    register_clear_routes(app)

    # Read side of P2 and applied decisions (task p2read; Claude Code · Opus 5.5 · 2026-11-16).
    from server.review.plan_routes import register_plan_routes

    register_plan_routes(app)

    # One contract (TASK-299 part C): the review operations are /v1/review/*; /api/review stays as a hidden alias for
    # the current web build until it moves.
    from server.api.fold import fold_routes

    fold_routes(app, "/api/review", "/v1/review")

    # Geo Data card reads (/api/geo): Vestigia's analysis/geo SurrealDB database, read-only (2026-11-10).
    from server.geo import register_geo

    register_geo(app)

    # Intake context, catalog and SurrealFS routes (CP step 3), at their native /context and /surrealfs-dav paths.
    # Tailnet-open like /v1: internal callers keep Intake's own header identity.
    from server.intake import INTAKE_OPEN_PREFIXES, register_intake

    intake_modules = register_intake(app)
    if intake_modules:
        from server.catalog.publication import register_publication_status

        register_publication_status(app)

    # The platform-wide search module (Matt 2026-11-16 "Everybody can call it"): /v1/search on the Workbench's one
    # search function, before the Workbench's SPA catch-all (Claude Code · Opus 5.5 · 2026-11-16).
    from server.api.search_routes import register_search_routes
    from server.evidence.run_ledger import get_run, list_runs
    from server.evidence.run_report import read_run_report
    from server.proffer.query import get_item, list_items

    register_search_routes(app)
    from app.assembly import WorkbenchStaticFiles, register_workbench

    from server.api.legal_records_routes import register_legal_records_routes
    from server.api.raw_preview_callbacks import router as raw_preview_callbacks

    register_legal_records_routes(app)
    app.include_router(raw_preview_callbacks)

    sbv_static = Path(__file__).resolve().parents[2] / "sbv-static"
    if sbv_static.is_dir():
        app.mount("/sbv", WorkbenchStaticFiles(directory=sbv_static, html=True), name="sbv")

    app.state.run_list_reader = list_runs
    app.state.run_detail_reader = get_run
    app.state.run_report_reader = read_run_report
    app.state.knowledge_catalog_reader = list_items
    app.state.knowledge_item_reader = get_item
    app.state.normalized_records_reader = list_normalized_records
    app.state.schema_inventory_reader = inspect_schemas
    app.state.schema_table_reader = inspect_table
    from server.decider import needs_identity

    register_workbench(
        app,
        open_prefixes=("/v1/", raw_preview_callbacks.prefix + "/", *INTAKE_OPEN_PREFIXES),
        identity_required=needs_identity,
    )
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server.api.main:app", host="0.0.0.0", port=8000, reload=False)
