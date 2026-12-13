# Seafile Pro in the existing MCP runtime

Stage this directory's server.py and the sibling seafile-pro-development package on the existing Hetzner runtime's persistent volume. The resulting paths are /srv/mcp/seafile-pro/server.py and /srv/mcp/seafile-pro/seafile-pro-development/plugin.json. Copy from the pinned repository commit on the VPS. Use the existing Coolify app and update its current servers.json file mount with one entry.

```json
{"name":"seafile-pro","transport":"stdio","command":"uv","args":["run","--script","/srv/mcp/seafile-pro/server.py"]}
```

Restart the existing runtime. Confirm its actual host and test initialize, tools/list and seafile_docs with query "litellm", then fetch the returned AI runbook page. Register the actual upstream URL ending in /seafile-pro/mcp through the existing ContextForge cf.py workflow with STREAMABLEHTTP, attach its one tool to the desired virtual server, and repeat the same smoke call through its live URL. The Go runtime bridges the Python SDK's stdio server to Streamable HTTP. No rebuild is needed.

Reference [mcp-runtime README](../../../modules/Probata/probata/modules/engine/cmd/mcp-runtime/README.md).
