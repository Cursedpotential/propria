"""Authenticated metadata boundary between file workers and Studio's move journal."""

import hmac
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool


def require_worker(request: Request) -> None:
    try:
        key = Path(os.environ["PROPRIA_VAULT_WORKER_TOKEN_FILE"]).read_bytes().strip()
    except (OSError, KeyError) as exc:
        raise HTTPException(503, "Vault worker credentials unavailable") from exc
    supplied = request.headers.get("authorization", "").encode("utf-8")
    if not key or not hmac.compare_digest(supplied, b"Bearer " + key):
        raise HTTPException(401, "Vault worker authentication required")


def completed_move(workspace, cell_id: str, package_id: str) -> dict:
    from propria_containerkit.preview import PinnedPreviewUnavailable
    from server.studio.cell_vault import CellVault

    if not workspace.get_created_container(cell_id):
        raise HTTPException(404, "Unknown Cell")
    try:
        return CellVault(workspace, cell_id).require_completed(package_id)
    except PinnedPreviewUnavailable as exc:
        raise HTTPException(exc.status, str(exc)) from exc


def register_vault_worker(app: FastAPI) -> None:
    @app.get("/v1/studio/cells/{cell_id}/packages/{package_id}/completed-move",
             tags=["studio"], summary="Current verified Package move for a file worker")
    async def current_move(cell_id: str, package_id: str, request: Request, response: Response) -> dict:
        from server.api.cell_routes import workspace

        require_worker(request)
        response.headers["Cache-Control"] = "private, no-store"
        return await run_in_threadpool(completed_move, workspace(request), cell_id, package_id)
