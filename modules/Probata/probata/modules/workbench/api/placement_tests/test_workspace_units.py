"""Verify the fresh catalog boundary using controlled transport responses.

Inputs: synthetic HTTP pages/errors, no corpus data. Outputs: isolation and failure
assertions. Effects: no database or network; engine integration is a separate check.
"""

import asyncio
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from app.runtime import workspace_units
from app.service.proffer_errors import ProfferError
from fastapi import FastAPI


def request(path):
    """Exercise the real mounted route with an in-process HTTP client."""
    async def run():
        application = FastAPI()
        application.include_router(workspace_units.router, prefix="/api/proffer")
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://fixture"
        ) as client:
            return await client.get(path)
    return asyncio.run(run())


def test_fixed_scope_and_encoded_filters(monkeypatch):
    """Caller-supplied legacy scope cannot replace the server-owned rebuild scope."""
    calls = []
    async def relay(method, path):
        calls.append((method, path))
        return {"rebuild_id": workspace_units.REBUILD_ID, "items": [], "next_cursor": None}
    monkeypatch.setattr(workspace_units, "placement_request", relay)
    result = request("/api/proffer/workspace/units?rebuild_id=legacy&semantic_domain=social%26personal&device_id=phone&limit=7")
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    method, path = calls[0]
    assert method == "GET"
    assert urlsplit(path).path == "/units"
    assert parse_qs(urlsplit(path).query) == {
        "rebuild_id": [workspace_units.REBUILD_ID],
        "semantic_domain": ["social&personal"], "device_id": ["phone"], "limit": ["7"],
    }


@pytest.mark.parametrize("status", [401, 409, 503])
def test_dependency_failure_is_not_empty_catalog(monkeypatch, status):
    """A failed read stays failed rather than showing a fabricated fresh slate."""
    async def relay(*args, **kwargs):
        raise ProfferError("Active catalog unavailable", status)
    monkeypatch.setattr(workspace_units, "placement_request", relay)
    result = request("/api/proffer/workspace/units")
    assert result.status_code == status
    assert "items" not in result.json()


@pytest.mark.parametrize("page", [
    {"rebuild_id": "legacy", "items": [], "next_cursor": None},
    {"rebuild_id": workspace_units.REBUILD_ID, "items": "old data", "next_cursor": None},
    {"rebuild_id": workspace_units.REBUILD_ID, "items": []},
    {"rebuild_id": workspace_units.REBUILD_ID, "items": [], "next_cursor": 12},
    {"rebuild_id": workspace_units.REBUILD_ID, "items": [{}, {}], "next_cursor": None},
])
def test_invalid_or_cross_scope_page_rejected(monkeypatch, page):
    """Reject legacy scope, malformed pages and pages larger than requested."""
    async def relay(*args, **kwargs):
        return page
    monkeypatch.setattr(workspace_units, "placement_request", relay)
    assert request("/api/proffer/workspace/units?limit=1").status_code == 502


@pytest.mark.parametrize("query", ["limit=0", "limit=201", "semantic_domain=", "after="])
def test_invalid_filters_never_read_backend(monkeypatch, query):
    """Invalid paging/filter values fail before contacting the canonical reader."""
    async def unexpected(*args, **kwargs):
        pytest.fail("invalid request reached backend")
    monkeypatch.setattr(workspace_units, "placement_request", unexpected)
    assert request(f"/api/proffer/workspace/units?{query}").status_code == 422
