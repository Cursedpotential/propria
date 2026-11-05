"""Authenticate native ContextForge routes without proxying or projecting MCP.

Byline: Codex · GPT-6 · 2026-11-05.
Inputs: explicit resource origins and Traefik ForwardAuth requests. Outputs:
discovery metadata or a verified user bearer for ContextForge's own validation.
Effects: existing encrypted OAuth state reads; never executes an MCP request.
"""
from urllib.parse import urlsplit

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response
from starlette.routing import Route


def install_native_oauth(app, bridge, origins):
    """Install resource metadata and internal ForwardAuth handlers for named hosts.

    Inputs: Starlette app, configured GatewayOAuth and explicit domain/origin map.
    Outputs: registered HTTP routes. Effects: route registration only. Use this for
    native ContextForge servers; the older domain tool projection is not involved.
    """
    for domain, origin in origins.items():
        origin = origin.rstrip('/')
        provider_key = 'native-' + domain
        metadata_url = origin + '/.well-known/oauth-protected-resource/mcp'

        async def metadata(request, origin=origin, provider_key=provider_key):
            """Return public discovery for the exact external MCP resource URL."""
            return JSONResponse({
                'resource': origin + '/mcp',
                'authorization_servers': [bridge.issuer(provider_key)],
                'scopes_supported': ['openid', 'profile', 'email', 'offline_access'],
                'bearer_methods_supported': ['header'],
            }, headers={'Cache-Control': 'no-store'})

        async def check(request, origin=origin, provider_key=provider_key,
                        metadata_url=metadata_url):
            """Translate an OAuth bearer for Traefik while retaining native auth.

            Inputs: original request headers set by Traefik and Authorization.
            Outputs: 200 plus Authorization, or a discovery-bearing 401. Native
            ContextForge tokens pass through for ContextForge to validate; bridge
            tokens must validate against this resource before being translated.
            No request body, tool call or user credential is stored or logged.
            """
            challenge = {'WWW-Authenticate': 'Bearer resource_metadata="' + metadata_url + '"',
                         'Cache-Control': 'no-store'}
            host = request.headers.get('x-forwarded-host', '')
            path = urlsplit(request.headers.get('x-forwarded-uri', '')).path.rstrip('/')
            if host != urlsplit(origin).netloc or path not in ('/mcp', '/sse'):
                return Response(status_code=403, headers={'Cache-Control': 'no-store'})
            parts = request.headers.get('authorization', '').split(' ', 1)
            if len(parts) != 2 or parts[0].lower() != 'bearer' or not parts[1].strip():
                return Response(status_code=401, headers=challenge)
            try:
                token = await bridge.upstream_token(provider_key, parts[1].strip())
            except HTTPException:
                return Response(status_code=401, headers=challenge)
            return Response(status_code=200, headers={
                'Authorization': 'Bearer ' + token, 'Cache-Control': 'no-store'})

        app.router.routes.extend([
            Route('/native-oauth/' + domain + '/metadata', metadata),
            Route('/native-oauth/' + domain + '/check', check),
        ])
