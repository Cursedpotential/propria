"""Let the reverse proxy name the public resource URL in RFC 9728 metadata (image build time).

Byline: Claude Code · Fable 5.1 · 2026-11-09.

Inputs: none; finds the installed mcpgateway package. Output: routers/well_known.py rewritten.
Side effects: writes that one file. Raises if the expected line is absent, since the pinned image would then differ.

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
NEW = (
    '    resource_url = f"{base_url}/servers/{server_id}/mcp"\n'
    '    # Propria: the reverse proxy names the public address it serves this server at (see deploy/contextforge.yaml).\n'
    '    forwarded_resource = request.headers.get("x-mcp-resource", "").strip()\n'
    '    if forwarded_resource.startswith("https://"):\n'
    '        resource_url = forwarded_resource\n'
)


def main() -> None:
    """Apply the patch and report the file changed."""
    spec = importlib.util.find_spec("mcpgateway")
    target = Path(next(iter(spec.submodule_search_locations))) / "routers" / "well_known.py"
    source = target.read_text(encoding="utf-8")
    if source.count(OLD) != 1:
        raise SystemExit(f"expected one resource_url line in {target}, found {source.count(OLD)}")
    target.write_text(source.replace(OLD, NEW), encoding="utf-8")
    print(f"metadata resource now honours X-MCP-Resource in {target}")


if __name__ == "__main__":
    main()
