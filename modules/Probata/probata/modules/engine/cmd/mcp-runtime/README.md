# mcp-runtime

One Coolify app that runs our custom MCP servers on one tailnet name,
`mcp-runtime` (tagged `tag:docker`, no inbound auth inside the tailnet).
Each server answers at `http://mcp-runtime.<tailnet>.ts.net/<name>/mcp`.
Stele TASK-301. Image: `deploy/docker/mcp-runtime/Dockerfile` (Go + Node + uv, built once).

## Add a server (no rebuild)

1. In Coolify, open the `mcp-runtime` app, Persistent Storage, and edit
   `/srv/mcp/servers.json`. Add one entry:
   - stdio server: `{"name": "time", "transport": "stdio", "command": "uvx", "args": ["mcp-server-time"]}`
   - HTTP server: `{"name": "x", "transport": "http", "command": "npx", "args": ["-y", "pkg"], "port": 3002, "path": "/mcp"}`
     (the runtime sets `PORT` for it and proxies `/<name>/mcp` to `127.0.0.1:<port><path>`).
   - Local code: put it under `/srv/mcp/<folder>` and set `"dir"`.
   - Secrets: add the value as a Coolify variable and list only its NAME in `"env": ["VAR"]`.
2. Restart the app in Coolify (restart, not redeploy).
3. Register it in ContextForge:
   `python cf.py add-remote <name> http://mcp-runtime.<tailnet>.ts.net/<name>/mcp --transport STREAMABLEHTTP`
   and add its tools to a virtual server with `cf.py server-tools`.

## Variables

None to set. The `tag:docker` auth key is a Coolify file storage on this app,
mounted read-only at `/run/secrets/tsnet-authkey` (`TSNET_AUTHKEY_FILE`); the owner's copy
is the workstation file `~/.secrets/tsnet-authkey`. It is used only on first registration;
tsnet state is kept in `/srv/mcp/tsnet`.
