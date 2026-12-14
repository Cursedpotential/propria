# Byline: Claude Code · Sonnet (agent) · 2026-07-21 (C2.6: GET /api/health/deps added)
# Byline: Codex · GPT-5 · 2026-08-29 (runtime-read Platform API bearer file)
"""GET /health — cheap connectivity checks only, no heavy calls.

GET /api/health/deps (C2.6 requirement 4) — the console header's dependency
health strip. Merges THIS app's own lancedb/object_store checks (same
functions /health above already uses) with the spine's
GET /v1/health/deps handler, called in process (pg + Milvus, each with a 3s timeout server-side)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter

from app.repo import check_connectivity, check_lancedb_connectivity
from app.repo.platform_ops import acall

router = APIRouter()
logger = logging.getLogger("workbench")


async def _local_dependencies() -> tuple[bool, bool]:
    """Both endpoints use the same synchronous clients off the event loop."""
    return await asyncio.to_thread(check_lancedb_connectivity), await asyncio.to_thread(check_connectivity)


@router.get("/health")
async def health():
    lancedb_ok, object_store_ok = await _local_dependencies()
    return {
        "status": "ok" if (lancedb_ok and object_store_ok) else "degraded",
        "lancedb": lancedb_ok,
        "object_store": object_store_ok,
    }


async def _spine_deps() -> dict[str, Any]:
    """Call the spine's own /v1/health/deps handler (pg + milvus) in process. A failure
    here reports BOTH as 'error' with the same message — the
    workbench can't tell which spine-side dep is actually down if the
    handler itself fails."""
    try:
        from server.api.run_routes import health_deps as platform_health_deps

        body = await acall(platform_health_deps)
        return {
            "pg": body.get("pg") or {"status": "error", "error": "missing 'pg' key in spine response"},
            "milvus": body.get("milvus") or {"status": "error", "error": "missing 'milvus' key in spine response"},
        }
    except Exception as exc:
        logger.warning("spine /v1/health/deps failed", exc_info=True)
        err = {"status": "error", "error": str(exc)[:300]}
        return {"pg": err, "milvus": err}


@router.get("/api/health/deps")
async def health_deps() -> dict[str, Any]:
    """Console header's dependency chip strip (C2.6 requirement 4):
    ``{lancedb, object_store, pg, milvus}`` (each ``{"status": "ok"|"error",
    "error"?: str}``) + ``checked_at``."""
    lancedb_ok, object_store_ok = await _local_dependencies()
    spine = await _spine_deps()
    return {
        "lancedb": {"status": "ok" if lancedb_ok else "error"},
        "object_store": {"status": "ok" if object_store_ok else "error"},
        **spine,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
