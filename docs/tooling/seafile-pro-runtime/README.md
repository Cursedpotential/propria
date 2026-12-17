# Seafile Pro in the existing MCP runtime

Stage this directory's `server.py` and the sibling `seafile-pro-development` package on the active Linode runtime's persistent volume. The resulting paths are `/srv/mcp/seafile-pro/server.py` and `/srv/mcp/seafile-pro/seafile-pro-development/plugin.json`. Copy from the pinned repository commit on the VPS. Use the existing runtime's `servers.json` with one entry.

```json
{"name":"seafile-pro","transport":"stdio","command":"uv","args":["run","--script","/srv/mcp/seafile-pro/server.py"]}
```

Set `SEAFILE_CONNECTION_FILE` to a protected JSON file, or use `connection.json` beside `server.py`. Set `base_url` to `https://seafile.int.mitechconsult.com` over the tailnet to Hetzner and `api_token` to the configured Seafile account token. Store this file with mode `0600` on the runtime volume.

The server reads the connection file on every call. After a configuration change verify `initialize`, `tools/list`, the `seafile_docs` query `litellm`, and `seafile_instance` operations `status` and `libraries` through the private ContextForge virtual server. The Go runtime exposes the Python server through Streamable HTTP.

Reference [mcp-runtime README](../../../modules/Probata/probata/modules/engine/cmd/mcp-runtime/README.md).
