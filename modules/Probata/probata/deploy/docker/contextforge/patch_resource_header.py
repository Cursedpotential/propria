"""Keep RFC 9728 metadata and its authentication challenge on the same public alias.

Byline: Claude Code · Fable 5.1 · 2026-11-09.

Inputs: installed mcpgateway package and adjacent resource_identity.py helper.
Outputs: metadata route and Streamable HTTP challenge builder patched at image build.
Fails closed if expected source anchors differ. No issuer/audience validation is changed.

Why: v1.1.0 builds the metadata's `resource` as `<base_url>/servers/<uuid>/mcp`, the gateway's internal path. Our
Traefik routers publish each virtual server at a clean address (`https://<name>.mcp.mitechconsult.com/mcp`, later
`https://mcp.mitechconsult.com/<name>/mcp`) and rewrite the path on the way in, so the metadata named a URL the client
never used. Claude Code refuses that per RFC 9728 ("Protected resource … does not match expected …"). Each Traefik
router now sets the request header `X-MCP-Resource` to the address it serves, and this patch makes the metadata use
it when present. Without the header the behaviour is unchanged. Upstream request to follow (ContextForge issue).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

OLD = '    resource_url = f"{base_url}/servers/{server_id}/mcp"\n'
PREVIOUS_NEW = (
    '    resource_url = f"{base_url}/servers/{server_id}/mcp"\n'
    '    # Propria: the reverse proxy names the public address it serves this server at (see deploy/contextforge.yaml).\n'
    '    forwarded_resource = request.headers.get("x-mcp-resource", "").strip()\n'
    '    if forwarded_resource.startswith("https://"):\n'
    '        resource_url = forwarded_resource\n'
)

NEW = (
    OLD
    + '    # Propria: metadata and WWW-Authenticate must identify the same external MCP URL.\n'
    + '    from mcpgateway.propria_resource_identity import public_resource_url\n'
    + '    resource_url = public_resource_url(request.headers.get("x-mcp-resource", ""), base_url, resource_url, server_id)\n'
)

CHALLENGE_OLD = '    return f"{base}/.well-known/oauth-protected-resource/servers/{server_id}/mcp"\n'
CHALLENGE_NEW = (
    '    # Propria: follow the ingress alias in the challenge, not the rewritten internal path.\n'
    '    from mcpgateway.propria_resource_identity import public_resource_url, public_resource_metadata_url\n'
    '    resource_url = public_resource_url(Headers(scope=scope).get("x-mcp-resource", ""), base, "", server_id)\n'
    '    if resource_url:\n'
    '        return public_resource_metadata_url(resource_url)\n'
    + CHALLENGE_OLD
)

TEAM_METADATA_OLD = (
    '        if getattr(server, "visibility", "public") != "public":\n'
    '            raise ServerNotFoundError(f"Server not found: {server_id}")\n'
)
TEAM_METADATA_NEW = (
    '        # Propria: explicit login-discovery opt-in only; never grants server/tool access.\n'
    '        from mcpgateway.propria_resource_identity import metadata_visibility_allowed\n'
    '        if not metadata_visibility_allowed(server_id, getattr(server, "visibility", "public")):\n'
    '            raise ServerNotFoundError(f"Server not found: {server_id}")\n'
)


def replace_once(source: str, old: str, new: str, label: str) -> str:
    """Apply one source-anchored patch, accepting an already-patched source unchanged."""
    if new in source:
        return source
    if source.count(old) != 1:
        raise SystemExit(f"expected one {label} anchor, found {source.count(old)}")
    return source.replace(old, new)


def main() -> None:
    """Patch discovery identity only, preserving all authentication and audience checks."""
    spec = importlib.util.find_spec("mcpgateway")
    package = Path(next(iter(spec.submodule_search_locations)))
    metadata = package / "routers" / "well_known.py"
    transport = package / "transports" / "streamablehttp_transport.py"
    service = package / "services" / "server_service.py"
    metadata_source = metadata.read_text(encoding="utf-8").replace(PREVIOUS_NEW, OLD)
    metadata_source = replace_once(metadata_source, OLD, NEW, "metadata resource")
    transport_source = replace_once(transport.read_text(encoding="utf-8"), CHALLENGE_OLD, CHALLENGE_NEW, "metadata challenge")
    service_source = replace_once(service.read_text(encoding="utf-8"), TEAM_METADATA_OLD, TEAM_METADATA_NEW, "scoped metadata visibility")
    helper = Path(__file__).with_name("resource_identity.py").read_text(encoding="utf-8")
    aliases = Path(__file__).with_name("propria_resource_aliases.json").read_text(encoding="utf-8")
    # Resolve every anchor before writing any file.
    (package / "propria_resource_identity.py").write_text(helper, encoding="utf-8")
    (package / "propria_resource_aliases.json").write_text(aliases, encoding="utf-8")
    metadata.write_text(metadata_source, encoding="utf-8")
    transport.write_text(transport_source, encoding="utf-8")
    service.write_text(service_source, encoding="utf-8")
    print("Public resource metadata and challenge URLs now share validated ingress identity")


if __name__ == "__main__":
    main()
