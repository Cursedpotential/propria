# Handoff 2026-12-02: Go MCP runtime on tsnet (TASK-301)

Task: Stele TASK-301, done and verified live.

- Code: `modules/engine/cmd/mcp-runtime/` (main.go + README with the add-a-server steps), `deploy/docker/mcp-runtime/Dockerfile`, `deploy/mcp-runtime.yaml`.
- Coolify app `mcp-runtime` (uuid `8o8h2iovumfh766cnewuzazw`) on ovh-app. Tailnet node `mcp-runtime.tilapia-skilift.ts.net` (tag:docker), each server at `http://mcp-runtime.tilapia-skilift.ts.net/<name>/mcp`.
- Servers: `everything` (stdio), `everything-http` (HTTP), `time` (stdio, uvx). `time` was added live by editing `servers.json` in Coolify and restarting; no image build.
- ContextForge gateways `runtime-everything`, `runtime-everything-http`, `runtime-time`; virtual server `custom-runtime` (`c67acc8362244ef8b3f9f8c8a381af87`, 30 tools). Called through it: `runtime-time-get-current-time`, `runtime-everything-echo`, `runtime-everything-http-get-sum` (2+40 = 42).
- tsnet key: a Coolify file storage on the app (`/run/secrets/tsnet-authkey`); the owner's copy is the workstation file `~/.secrets/tsnet-authkey`. It was minted 2026-12-02 (id kxpZt39Ch511CNTRL, reusable, preauthorized, tag:docker, 90 days).

Left behind on ovh-app: the bind mount of `/data/probata/secrets/proffer-starter/ts-authkey` (the file did not exist) made Docker create an empty directory at that path, and the earlier storage left an empty directory at `/data/coolify/applications/8o8h2iovumfh766cnewuzazw/tsnet-authkey`. Both are harmless; the owner removes them (no SSH from the agent).
