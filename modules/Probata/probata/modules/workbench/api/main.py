# Byline: Claude Code · Sonnet (agent) · 2026-07-23 (C4: knowledge router — Knowledge browser + Graphiti pane)
# Byline: Codex · GPT-5 · 2026-08-16 (neutral streaming chat; LiteLLM route 2026-10-31)
# Byline: Codex · GPT-5 · 2026-08-27 (durable run-event SSE proxy)
# Byline: Claude Code · Opus 5.5 · 2026-09-26 (repair workflow builder routes, /api/proffer/repair/*)
# Byline: Claude Code · Opus 5.5 · 2026-09-27 (DF-23 restored the byline above; DF-24 Graphiti removed, DD-06 docstring)
# Byline: Claude Code · Opus 5.5 · 2026-10-01 (case identity routes, /api/case-identity/*)
# Byline: Claude Code · Sonnet · 2026-10-02 (mobile Imported view routes, /api/imported/*)
# Byline: Claude Code · Sonnet 5.5 · 2026-10-02 (conversation actions: Extract and Send to Surreal)
# Byline: Codex · GPT-6 · 2026-10-11 (optional adaptive discovery routes)
# Byline: Claude Code · 2026-11-04 (assembly moved to app/assembly.py; the Platform API serves it)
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

from app.assembly import WorkbenchStaticFiles as _WorkbenchStaticFiles  # noqa: F401  (kept for tests)
from app.assembly import _allows_spa_fallback, _cached, register_workbench  # noqa: F401
from app.config import settings
from fastapi import FastAPI

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("workbench")

app = FastAPI(
    title="Probata Workbench API",
    description="""
Staging + promote surface over the existing platform ingestion API.

## Classification & Sentiment Analysis Test System

This API includes a comprehensive test system for running conversation chunks and AI chat chunks through classification and sentiment analysis via LLM.

### Features
- **One model route**: every model call goes through the LiteLLM proxy (`LITELLM_BASE_URL`)
- **Classification**: Categorize texts into custom categories with confidence scores
- **Sentiment Analysis**: Detect sentiment (positive/negative/neutral/mixed) with emotion breakdown
- **Comparison**: Run same texts across multiple providers simultaneously
- **Export**: JSON/CSV export of results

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
        {"name": "chat", "description": "Streaming chat through the LiteLLM proxy"},
        {"name": "metrics", "description": "API metrics"},
        {"name": "classification", "description": "Text classification (single/batch)"},
        {"name": "sentiment", "description": "Sentiment analysis (single/batch)"},
        {"name": "comparison", "description": "Multi-provider comparison and export"},
    ],
)

# One Probata backend (2026-11-04): the route list lives in app.assembly and the Platform API calls the
# same function. This standalone entry stays for local runs and the Workbench API test suite.
register_workbench(app)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=settings.app_port)
