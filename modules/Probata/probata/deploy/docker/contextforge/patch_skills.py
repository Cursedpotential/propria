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
_PROFILES = "io.modelcontextprotocol/server-variants"
_WORKSPACE = "173c2aecbd994ca7b90d46dccc21b1f1"


class _InterceptorFilter(types.RequestParams):
    event: str | None = None


class _ValidationRequest(types.RequestParams):
    name: str
    event: str
    phase: str
    payload: dict
    config: dict | None = None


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
            workspace = str(gateway_id) == _WORKSPACE
            hook = workspace and "interceptors" in (client.server_capabilities.experimental or {})
            if params is None:
                allowed = {k: v for k, v in extensions.items() if k == _SKILLS or (workspace and k == _PROFILES)}
                return allowed, hook
            if ctx.method in ("interceptors/list", "interceptor/invoke"):
                if not hook or not _token_allows_catalog_read(user, "tools.read"):
                    return None
                if ctx.method == "interceptor/invoke":
                    if _should_enforce_streamable_rbac(user):
                        if not _check_scoped_permission(user, "tools.execute") or not await _check_streamable_permission(
                                user_context=user, permission="tools.execute",
                                check_any_team=_check_any_team_for_server_scoped_rbac(user, server)):
                            return None
                    if params.name != "surreal-reviewed-change" or params.event != "tools/call" or params.phase != "request":
                        raise _SkillsError(code=-32602, message="Unknown validation hook")
            elif _SKILLS not in extensions:
                return None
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
                allowed, hook = extension
                if allowed:
                    caps["extensions"] = {**(caps.get("extensions") or {}), **allowed}
                if hook:
                    caps["experimental"] = {**(caps.get("experimental") or {}), "interceptors": {}}
                result = {**result, "capabilities": caps}
        except Exception as exc:
            logger.warning("Skills capability unavailable (%s)", type(exc).__name__)
    return result


async def _skill_method(ctx, params):
    reply = await _skill_proxy(ctx, params)
    if reply is None:
        raise _SkillsError(code=-32601, message="Extension unavailable on this server")
    return reply


mcp_app.middleware.append(_skill_capabilities)
mcp_app.add_request_handler("interceptors/list", _InterceptorFilter, _skill_method)
mcp_app.add_request_handler("interceptor/invoke", _ValidationRequest, _skill_method)
mcp_app.add_request_handler("skills/list", types.PaginatedRequestParams, _skill_method)
mcp_app.add_request_handler("skills/get", _GetSkill, _skill_method)
'''
source = source.replace(anchor, anchor + "\n" + handlers)
source = source.replace(known, known + '\n        "skills/list", "skills/get", "interceptors/list", "interceptor/invoke",')
compile(source, str(transport), "exec")
transport.write_text(source)
