"""Install Skills over MCP in ContextForge 1.1.2's SDK v2 dispatcher."""
from pathlib import Path

transport = Path("/app/mcpgateway/transports/streamablehttp_transport.py")
source = transport.read_text()
anchor = 'mcp_app.middleware.append(_legacy_initialize_instructions)'
known = '_MCP_KNOWN_REQUEST_METHODS = frozenset(\n    {'
if source.count(anchor) != 1 or source.count(known) != 1 or '"skills/list"' in source:
    raise RuntimeError("Reconcile Skills support with this ContextForge version")

handlers = '''
from mcp.shared.exceptions import MCPError as _SkillsError
from mcp_types import Request as _SkillRequest, Result as _SkillResult

_SKILLS = "io.modelcontextprotocol/skills"


class _GetSkill(types.RequestParams):
    uri: str


class _SkillReply(_SkillResult, extra="allow"):
    """Keep the upstream manifest, cursor and integrity fields intact."""


async def _skill_proxy(ctx, params=None):
    """Use the resource catalog's access checks and the selected server's own upstream."""
    token = _v2_request_ctx.set(ctx)
    try:
        from mcpgateway.auth_context import get_scoped_visibility_from_user_context

        server, headers, user = await _resolve_catalog_scope()
        gateway_id = extract_gateway_id_from_headers(headers)
        if (not server or not gateway_id or not settings.mcpgateway_direct_proxy_enabled
                or not _token_allows_catalog_read(user, "resources.read")):
            return None
        email, teams = get_scoped_visibility_from_user_context(user)
        member = select(DbTool.gateway_id).join(
            server_tool_association, server_tool_association.c.tool_id == DbTool.id
        ).where(server_tool_association.c.server_id == server, DbTool.enabled.is_(True))
        async with get_db() as db:
            gateway = db.execute(select(DbGateway).where(
                DbGateway.id == gateway_id, DbGateway.id.in_(member),
                DbGateway.enabled.is_(True), DbGateway.gateway_mode == "direct_proxy"
            )).scalar_one_or_none()
            if not gateway or not await check_gateway_access(db, gateway, email, teams):
                return None
            url = gateway.url
            upstream_headers = _build_proxy_list_headers(gateway, headers)
            factory = _gateway_sigv4_factory(gateway)
        async with mcp_proxy_client(url=url, headers=upstream_headers,
                timeout=settings.mcpgateway_direct_proxy_timeout, httpx_client_factory=factory) as client:
            extensions = client.server_capabilities.extensions or {}
            if _SKILLS not in extensions:
                return None
            if params is None:
                return extensions[_SKILLS]
            request = _SkillRequest[type(params), str](method=ctx.method, params=params)
            return await client.session.send_request(request, _SkillReply)
    finally:
        _v2_request_ctx.reset(token)


async def _skill_capabilities(ctx, call_next):
    result = await call_next(ctx)
    if ctx.method in ("initialize", "server/discover") and isinstance(result, dict):
        try:
            # A slow upstream should not prevent the normal gateway handshake.
            extension = await asyncio.wait_for(_skill_proxy(ctx), timeout=3)
            if extension is not None:
                caps = dict(result.get("capabilities") or {})
                caps["extensions"] = {**(caps.get("extensions") or {}), _SKILLS: extension}
                result = {**result, "capabilities": caps}
        except Exception as exc:
            logger.warning("Skills capability unavailable (%s)", type(exc).__name__)
    return result


async def _skill_method(ctx, params):
    reply = await _skill_proxy(ctx, params)
    if reply is None:
        raise _SkillsError(code=-32601, message="Skills unavailable on this server")
    return reply


mcp_app.middleware.append(_skill_capabilities)
mcp_app.add_request_handler("skills/list", types.PaginatedRequestParams, _skill_method)
mcp_app.add_request_handler("skills/get", _GetSkill, _skill_method)
'''
source = source.replace(anchor, anchor + "\n" + handlers)
source = source.replace(known, known + '\n        "skills/list", "skills/get",')
compile(source, str(transport), "exec")
transport.write_text(source)
