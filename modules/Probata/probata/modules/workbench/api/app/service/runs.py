# Byline: Claude Code · Sonnet (agent) · 2026-07-22 (C3: parse_dryrun added)
# Byline: Codex · GPT-5 · 2026-08-13 (durable report proxy)
# Byline: Codex · GPT-5 · 2026-08-16 (neutral ingest submission)
# Byline: Codex · GPT-5 · 2026-08-18 (conversation source-boundary forwarding)
# Byline: Codex · GPT-5 · 2026-08-29 (runtime-read Platform API bearer file)
"""Read Platform run receipts and submit review and run-control actions."""

from __future__ import annotations

import json

import httpx

from app.config import settings
from app.repo.platform_api_auth import PlatformAPIAuthError, platform_api_bearer_headers

_HTTP_TIMEOUT_S = 120.0


class RunsError(Exception):
    """Raised when a run cannot be read or updated."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _extract_detail(response: httpx.Response) -> str:
    """Pull FastAPI's `{"detail": ...}` out of an error body, if present.

    The spine's own validation errors (`HTTPException(422, "unknown workflow
    ...")`, `HTTPException(404, f"run {run_id!r} not found")`) are exactly
    this shape — surfacing `detail` directly avoids double-JSON-wrapping the
    error when this module's own RunsError gets turned into another
    HTTPException by runtime/runs.py.
    """
    try:
        body = response.json()
    except ValueError:
        return response.text[:500]
    if isinstance(body, dict) and "detail" in body:
        detail = body["detail"]
        return detail if isinstance(detail, str) else json.dumps(detail)
    return response.text[:500]


async def _spine_request(method: str, path: str, **kwargs) -> httpx.Response:
    """One request against the spine, with uniform error handling.

    A connection failure or non-2xx status becomes a RunsError; the caller
    is spared from three different try/except shapes per call site.
    """
    url = f"{settings.platform_api_url}{path}"
    try:
        headers = {**kwargs.pop("headers", {}), **platform_api_bearer_headers()}
    except PlatformAPIAuthError as error:
        raise RunsError(str(error), 503) from None
    try:
        async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT_S) as client:
            response = await client.request(method, url, headers=headers, **kwargs)
    except httpx.HTTPError as e:
        raise RunsError(f"spine unreachable: {e}", 502) from e

    if response.status_code >= 400:
        raise RunsError(_extract_detail(response), response.status_code)
    return response


async def list_runs(status: str | None = None, limit: int | None = None) -> list[dict]:
    """GET /v1/runs passthrough."""
    params: dict[str, str | int] = {}
    if status:
        params["status"] = status
    if limit:
        params["limit"] = limit
    response = await _spine_request("GET", "/v1/runs", params=params)
    return response.json()


async def get_run(run_id: str) -> dict:
    """GET /v1/runs/{id} passthrough."""
    response = await _spine_request("GET", f"/v1/runs/{run_id}")
    return response.json()


async def get_run_report(run_id: str) -> dict:
    """GET the versioned, authoritative report projection for one run."""
    response = await _spine_request("GET", f"/v1/runs/{run_id}/report")
    return response.json()


async def create_review_action(run_id: str, payload: dict) -> dict:
    """Append an owner review decision to the run report."""
    response = await _spine_request("POST", f"/v1/runs/{run_id}/review-actions", json=payload)
    return response.json()


async def continue_run(run_id: str) -> dict:
    """POST /v1/runs/{id}/continue passthrough — releases a gated run.

    Returns {run_id, status}. Raises RunsError(409, ...) if the run wasn't
    paused (the spine's own detail, surfaced verbatim by _extract_detail).
    """
    response = await _spine_request("POST", f"/v1/runs/{run_id}/continue")
    return response.json()


async def abort_run(run_id: str) -> dict:
    """POST /v1/runs/{id}/abort passthrough — stops a running or gated run.

    Returns {run_id, status:'failed'}. Raises RunsError(409, ...) if the run
    is already terminal.
    """
    response = await _spine_request("POST", f"/v1/runs/{run_id}/abort")
    return response.json()
