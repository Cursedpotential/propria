# Seafile Pro on Linode and private MCP plugin

## DEAD

- The initial Seafile bootstrap failed before creating tables because the three database names were omitted. The repaired deployment reused the existing volumes.
- Dragonfly rejected `DFLY_PASSWORD` on the pinned image. The Git-backed app uses `DFLY_requirepass` with the same generated secret.

## PIVOTED

- The active shared MCP runtime is on Linode. The docs initially named a Hetzner runtime. Hetzner hosts the ContextForge gateway and shared cache. A restart requested against the old Coolify runtime record ran on OVH before its actual primary destination was identified. The existing Linode runtime was reloaded in place.
- Seafile Pro uses released image 13.0.32 pinned by digest, replacing the staged beta image before first initialization.
- The account plugin uses the existing private ContextForge virtual server's bearer authentication. ContextForge keeps anonymous OAuth metadata hidden for private virtual servers.

## RULINGS

- Activate the plugin first, use its deployment runbook, deploy the existing Linode Coolify app, then bind and verify its live connector.
- Keep one Seafile plugin and one instance, with credentials outside the package.

## UNCOMMITTED

- Coolify variables and the 0600 connector connection file are outside Git. The latter is `/data/probata/volumes/mcp-runtime/seafile-pro/connection.json` on Linode. It uses the private Docker alias `http://propria-seafile`.

## BLOCKED ON OWNER

- The private ChatGPT plugin package was saved. A fresh ChatGPT client needs its ContextForge bearer connection configured. The server-side integration was verified independently with the authorized owner credential.

## Evidence and paths

| Item | Live evidence |
| --- | --- |
| Documentation | Loaded v0.2.1 in the existing runtime. Retrieved the Docker runbook over stdio, three LiteLLM runbooks over Tailnet MCP and the AI/LiteLLM runbook via authorized ContextForge. |
| Seafile app | Coolify `gnzgkykprdutkia34nsnq7eq`, deployment `qvjqlgcwktybgfhswirn5bpr`, commit `62603ce03`. `running:healthy`, private `/api2/ping/` returned `"pong"`, and `/accounts/login/` returned 200. |
| Shared cache | Hetzner Coolify `uro3ojpcjpfrlnycuoqhebaj` at `c130085d0`. Seafile's credential passed an authenticated Redis PING from Linode. |
| ContextForge | Private virtual server `01b4805f34054426b9fd88fb76255257` and gateway `7aac5dd51ede4931a49b3d38af1683b4`. Its anonymous endpoint returned 401. The owner retrieved the docs and performed an authenticated Seafile status, library and folder listing, and exact write/read of `Seafile deployment receipt 2026-12-14.md`. |
| ChatGPT plugin | [Seafile Pro Development v0.3.0](https://chatgpt.com/plugins/plugins_6b1fffe0ce208191a0e6dbd1cbe8d807), private personal release `splugrel_6b1fffe1c95c8191bb426365d3ce2e5e`. Eight bundled skills and one remote MCP connection. |

The deployment uses local persistent volumes. WebDAV is configured. SeaSearch, Office, Seafile AI and additional storage backends are documented and separate from the live acceptance above.

Tracked in [TASK-327](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-327).
