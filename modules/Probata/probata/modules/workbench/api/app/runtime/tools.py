# Byline: Claude Code · Sonnet (agent) · 2026-07-20
"""GET /api/tools and POST /api/tools/call — proxy to configured MCP servers.

Backs the C1 console's Tool Explorer page. The server list itself is
config-driven (settings.mcp_servers_parsed / MCP_SERVERS env) — this router
has no server names baked in.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request

from app.service.connected_search import search_connected, search_sources
from app.service.tools import ToolsError, call_tool, list_tools
from app.types.connected_search import SearchInput, SearchPage, SearchSource
from app.types.tools import ToolCallRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["tools"])


def _require_search_owner(request: Request) -> None:
    from propria_containerkit.membership_api import is_owner

    if not is_owner(
        getattr(request.state, "subject_uid", ""),
        getattr(request.state, "principal", ""),
    ):
        raise HTTPException(403, "Connected search is available to the Propria owner")


@router.get("/tools/search")
def list_connected_search_sources(request: Request) -> list[SearchSource]:
    _require_search_owner(request)
    return search_sources()


@router.post("/tools/search")
def run_connected_search(request: Request, body: SearchInput) -> SearchPage:
    _require_search_owner(request)
    try:
        return search_connected(body)
    except ToolsError as error:
        raise HTTPException(error.status_code, error.detail) from None


@router.get("/tools")
async def list_tools_endpoint():
    return list_tools()


@router.post("/tools/call")
async def call_tool_endpoint(body: ToolCallRequest):
    try:
        return call_tool(body.server, body.name, body.arguments)
    except ToolsError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from None
