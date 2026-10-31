# Byline: Claude Code · Sonnet (agent) · 2026-07-23 (C4: knowledge router — Knowledge browser + Graphiti pane)
# Byline: Codex · GPT-5 · 2026-08-16 (neutral Portkey streaming chat)
# Byline: Codex · GPT-5 · 2026-08-27 (durable run-event SSE proxy)
# Byline: Claude Code · Opus 5.5 · 2026-09-26 (repair workflow builder routes, /api/proffer/repair/*)
# Byline: Claude Code · Opus 5.5 · 2026-09-27 (DF-23 restored the byline above; DF-24 Graphiti removed, DD-06 docstring)
# Byline: Claude Code · Opus 5.5 · 2026-10-01 (case identity routes, /api/case-identity/*)
# Byline: Claude Code · Sonnet · 2026-10-02 (mobile Imported view routes, /api/imported/*)
# Byline: Claude Code · Sonnet 5.5 · 2026-10-02 (conversation actions: Extract and Send to Surreal)
# Byline: Codex · GPT-6 · 2026-10-11 (optional adaptive discovery routes)
"""Probata Workbench API entrypoint — the backend of Sources and Review.

Sources (steps 1-4) browses the configured object stores, inspects and hashes
a file, and starts Proffer runs on the Go engine. Review (steps 5-6) reads a
run's preview, its receipts and the owner's overlays, and proxies the run
event stream. Knowledge search reads the Weaviate projection through the
Platform API. Graphiti is retired (D-070) and Milvus serves memsearch only;
the Workbench wires neither. It never chunks, embeds or writes a store itself.
"""

from __future__ import annotations

import logging
from pathlib import Path

from app.config import settings
from app.runtime import (
    analysis,
    atomic_tool_actions,
    case_identity,
    case_management,
    chat,
    classification,
    compare,
    conversation_actions,
    context_sources,
    copilot,
    documents,
    discovery,
    entity_extraction,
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
    promote,
    repairs,
    retrieval,
    review_overlays,
    run_events,
    runs,
    sentiment,
    source_inspection,
    source_unit_marks,
    tools,
    upload,
)
from app.runtime import context_packages
from app.runtime import context_reader, intake_containers, intake_packages, unit_catalog
from app.runtime.auth import authentication_middleware
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("workbench")

app = FastAPI(
    title="Probata Workbench API",
    description="""
Staging + promote surface over the existing platform ingestion API.

## Classification & Sentiment Analysis Test System

This API includes a comprehensive test system for running conversation chunks and AI chat chunks through classification and sentiment analysis via LLM.

### Features
- **Multi-provider support**: Ollama, NVIDIA NIM, Portkey, OpenRouter, Anthropic, OpenAI, Google, Groq
- **Classification**: Categorize texts into custom categories with confidence scores
- **Sentiment Analysis**: Detect sentiment (positive/negative/neutral/mixed) with emotion breakdown
- **Comparison**: Run same texts across multiple providers simultaneously
- **Export**: JSON/CSV export of results
- **Portkey Integration**: Unified gateway with tracing, fallbacks, cost tracking

### Authentication
Traefik + Authentik ingress only. Socket peer must be inside explicitly
configured trusted proxy CIDRs (fail-closed). Authentik identity headers
`X-authentik-uid` and `X-authentik-username` required on all protected routes.
Forwarded headers, passwords, HTTP Basic, cookies, and bearer tokens parsed by
Workbench are not accepted. Only `/health` is public.

### Documentation
- Swagger UI: `/docs`
- ReDoc: `/redoc`
- OpenAPI JSON: `/openapi.json`
    """,
    version="0.1.0",
    openapi_tags=[
        {"name": "health", "description": "Health checks"},
        {"name": "upload", "description": "File upload and staging"},
        {"name": "files", "description": "Staged file management"},
        {"name": "promote", "description": "Promote staged files to platform"},
        {"name": "documents", "description": "Document management"},
        {"name": "runs", "description": "Spine run management"},
        {"name": "inspect", "description": "Record inspection and flagging"},
        {"name": "knowledge", "description": "Knowledge search and browse"},
        {"name": "matters", "description": "Matter workspaces and draft evidence"},
        {"name": "tools", "description": "MCP tool proxy"},
        {"name": "repairs", "description": "Automated repair agents"},
        {"name": "copilot", "description": "Copilot chat interface"},
        {"name": "chat", "description": "Framework-neutral Portkey streaming chat"},
        {"name": "metrics", "description": "API metrics"},
        {"name": "classification", "description": "Text classification (single/batch)"},
        {"name": "sentiment", "description": "Sentiment analysis (single/batch)"},
        {"name": "comparison", "description": "Multi-provider comparison and export"},
    ],
)


async def development_write_guard(request: Request, call_next):
    """Deny Dev API mutations before any downstream engine or spine dispatch.

    Inputs: request mode query and HTTP method. Output: 409/422 or downstream response.
    Side effects: none on rejection. Use until a genuinely isolated Dev data
    workspace is implemented; this is not an authorization substitute.
    """
    if request.url.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        operating_mode = request.query_params.get("mode")
        if operating_mode is not None and operating_mode not in {"DEV", "LIVE", "TEST", "REAL"}:
            return JSONResponse({"detail": "Unknown operating mode"}, status_code=422)
        if operating_mode in {"DEV", "TEST"}:
            return JSONResponse(
                {"detail": "Development writes require an isolated data workspace; no canonical write was dispatched"},
                status_code=409,
            )
    return await call_next(request)

# Request timing + in-process metrics counters (app.runtime.metrics)
app.add_middleware(BaseHTTPMiddleware, dispatch=metrics.timing_middleware)
app.add_middleware(BaseHTTPMiddleware, dispatch=development_write_guard)
# Added after timing so authentication is the outermost boundary around API,
# documentation, and the static frontend alike.
app.add_middleware(BaseHTTPMiddleware, dispatch=authentication_middleware)

app.include_router(health.router)
app.include_router(analysis.router)
app.include_router(context_sources.router)
app.include_router(context_packages.router)
app.include_router(context_reader.router)
app.include_router(unit_catalog.router)
app.include_router(intake_containers.router)
app.include_router(intake_packages.router)
app.include_router(intake_discovery.router)
app.include_router(retrieval.router)
app.include_router(upload.router)
app.include_router(proffer.router)
app.include_router(proffer_batch.router)
app.include_router(proffer_repair_plan.router)
app.include_router(proffer_resources.router)
app.include_router(entity_extraction.router)  # /api/entities/*, /api/events/from-record (Claude Code · Opus 5.5 · 2026-09-25)
app.include_router(source_inspection.router)
app.include_router(source_unit_marks.router)
app.include_router(review_overlays.router)  # metadata screen + context review (Claude Code · Opus 5.5 · 2026-09-26)
app.include_router(files.router)
app.include_router(promote.router)
app.include_router(documents.router)
app.include_router(runs.router)
app.include_router(run_events.router)
app.include_router(inspect.router)
app.include_router(knowledge.router)
app.include_router(knowledge_review.router)  # read-only reconciliation inbox; decisions stay with canonical HITL
app.include_router(conversation_actions.router)  # /api/extractors, /api/imported/threads/{extract,send-to-surreal,.../extractions}, /api/imported/workflows/* (Claude Code · Sonnet 5.5 · 2026-10-02)
app.include_router(atomic_tool_actions.router)  # actor-bound source tool start/status through Proffer
app.include_router(imported.router)  # /api/imported/* — the mobile Imported view, read-only (Claude Code · Sonnet · 2026-10-02)
app.include_router(discovery.router)
app.include_router(case_management.router)
app.include_router(case_identity.router)  # /api/case-identity/* — the Case page over registry (Claude Code · Opus 5.5 · 2026-10-01)
app.include_router(chat.router)
app.include_router(tools.router)
app.include_router(repairs.router)
app.include_router(copilot.router)
app.include_router(metrics.router)
app.include_router(classification.router)
app.include_router(sentiment.router)
app.include_router(compare.router)

@app.on_event("startup")
async def _warm_imported_run_state() -> None:
    # The mobile Imported view's run-state read takes ~10 s; start it before the first phone asks.
    from app.service import imported as imported_service

    try:
        imported_service.warm()
    except Exception:  # never block boot on a read that only decorates a status label
        logger.warning("Imported run-state warm-up did not start", exc_info=True)


# Static frontend (built separately) mounted LAST so /api + /health always win.
_static_dir = Path(settings.static_dir)
_SPA_RESERVED_PREFIXES = frozenset({"api", "docs", "health", "openapi.json", "redoc"})


def _allows_spa_fallback(path: str) -> bool:
    """Return whether an unknown path may be a client-side Workbench route."""

    normalized = path.lstrip("/")
    first_segment = normalized.split("/", 1)[0]
    final_segment = normalized.rsplit("/", 1)[-1]
    return first_segment not in _SPA_RESERVED_PREFIXES and "." not in final_segment


class _WorkbenchStaticFiles(StaticFiles):
    """Serve real assets normally and fall back to Vite's SPA entry document.

    API routers are mounted before this catch-all. Extensionless browser routes
    resolve to ``index.html`` so TanStack Router can restore deep links, while a
    missing asset-like path remains a real 404 instead of receiving HTML.
    """

    async def get_response(self, path: str, scope):  # type: ignore[override]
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


if _static_dir.is_dir():
    app.mount("/", _WorkbenchStaticFiles(directory=str(_static_dir), html=True), name="static")
    logger.info("Serving static frontend from %s", _static_dir)
else:
    logger.info("STATIC_DIR %s not found — no frontend mounted", _static_dir)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=settings.app_port)
