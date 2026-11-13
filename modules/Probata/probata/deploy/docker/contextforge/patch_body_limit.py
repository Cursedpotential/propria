"""Raise the MCP SDK's 4 MiB Streamable HTTP request-body limit to the gateway's payload cap (image build time).

Byline: Claude Code · Opus 5.5 · 2026-11-13. Owner 2026-11-13 13:00: "Yes, apply both" (meta depth and body limit).

Inputs: none; finds the installed mcpgateway and mcp packages. Output: mcpgateway/transports/streamablehttp_transport.py
rewritten. Side effects: writes that one file. Raises, failing the build, if the expected call is absent or the
installed SDK has no `max_request_body_size` parameter, since the pinned image would then differ.

Why: the MCP Python SDK's StreamableHTTPSessionManager wraps every /servers/<id>/mcp request in
RequestBodyLimitMiddleware with `max_request_body_size`, default 4 MiB. v1.1.0 (and v1.1.1, main) never passes the
argument and has no setting for it, so any tool call over 4 MiB got `413 Request body too large` before reaching the
plugin framework. Measured 2026-11-13: the cut is between 4094 and 4109 KB, the same on the tailnet port and through
mcp.mitechconsult.com. The limit now comes from `PROPRIA_MAX_PAYLOAD_SIZE` (bytes), default 64 MiB, the same value as
the plugin payload cap (patch_payload_size.py), so one setting sizes both. The SDK check itself stays.
"""

from __future__ import annotations

import importlib.util
import inspect
from pathlib import Path

OLD = (
    "        self.session_manager = StreamableHTTPSessionManager(\n"
    "            app=mcp_app,\n"
    "            event_store=event_store,\n"
    "            json_response=settings.json_response_enabled,\n"
    "            stateless=stateless,\n"
    "        )\n"
)
NEW = (
    "        self.session_manager = StreamableHTTPSessionManager(\n"
    "            app=mcp_app,\n"
    "            event_store=event_store,\n"
    "            json_response=settings.json_response_enabled,\n"
    "            stateless=stateless,\n"
    "            # Propria: body limit from PROPRIA_MAX_PAYLOAD_SIZE, default 64 MiB "
    "(deploy/docker/contextforge/patch_body_limit.py).\n"
    '            max_request_body_size=int(__import__("os").environ.get("PROPRIA_MAX_PAYLOAD_SIZE", '
    "str(64 * 1024 * 1024))),\n"
    "        )\n"
)


def main() -> None:
    """Check the SDK supports the argument, apply the patch and report the file changed."""
    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

    if "max_request_body_size" not in inspect.signature(StreamableHTTPSessionManager).parameters:
        raise SystemExit("installed mcp SDK's StreamableHTTPSessionManager has no max_request_body_size parameter")
    spec = importlib.util.find_spec("mcpgateway")
    target = Path(next(iter(spec.submodule_search_locations))) / "transports" / "streamablehttp_transport.py"
    source = target.read_text(encoding="utf-8")
    if source.count(OLD) != 1:
        raise SystemExit(f"expected one StreamableHTTPSessionManager call in {target}, found {source.count(OLD)}")
    target.write_text(source.replace(OLD, NEW), encoding="utf-8")
    print(f"Streamable HTTP body limit now PROPRIA_MAX_PAYLOAD_SIZE (default 64 MiB) in {target}")


if __name__ == "__main__":
    main()
