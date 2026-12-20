# Propria connection directory

Updated December 15, 2026 Eastern. Use Tailscale for addresses containing `.int.`. Open application links in a browser. Copy an MCP URL into a connector and use the named authorization method. A browser GET to an MCP address can return 401 or 405. Passwords, grants and keys stay in the existing credential stores.

## Start here

| Destination | Address | Access and verification |
| --- | --- | --- |
| Legal Work Desk | [Dashboard](https://legal.int.mitechconsult.com/) · [Review](https://legal.int.mitechconsult.com/review) | Owner workstation on Tailscale. The Linode Coolify app serves the workspace and the evidence catalog. Collabora uses the existing native Tailscale name. The separate Legal records API remains unavailable. |
| Court Filing System | [Private plugin](https://chatgpt.com/plugins/plugin_asdk_app_6b2187fe38488191b1841c9c588884cc) · [Forms, templates and drafts](https://court-filing-system.int.mitechconsult.com/) · [MCP](https://court-filing-system.mcp.mitechconsult.com/mcp) | Logto for MCP. Tailscale for template and draft links. Verified official form search, inspection, and PC 556 draft generation through ContextForge. |
| Workbench | [Workspace](https://workbench.int.mitechconsult.com/workspace) · [Current identity](https://workbench.int.mitechconsult.com/v1/me) | Private Platform API on Linode. Trusts some tailnet peers as owner. No public access granted. |
| Marmot | [Private catalog](https://marmot.int.mitechconsult.com/) | Existing Marmot sign-in on Tailscale. Managed by Coolify on Linode beside its PostgreSQL database. |
| Studio | [Source browser API](https://workbench.int.mitechconsult.com/api/proffer/sources) · [SMS sets](https://workbench.int.mitechconsult.com/api/studio/api/sms/sets) | Same Workbench origin. The endpoints responded with 200 and 202. |
| Coolify | [Sign in](https://coolify.int.mitechconsult.com/login) · [Tailscale service](https://coolify.tilapia-skilift.ts.net/login) · [Servers](https://coolify.int.mitechconsult.com/servers) · [Projects](https://coolify.int.mitechconsult.com/projects) | Hetzner controller. Use the existing dashboard account. |
| ContextForge | [Admin login](https://contextforge.int.mitechconsult.com/admin/login) · [Health](https://contextforge.int.mitechconsult.com/health) | Built-in admin UI. The [UI alias](https://contextforge-ui.int.mitechconsult.com/) redirects to this login. |
| Logto | [Private console](https://logto.int.mitechconsult.com/console) · [Issuer discovery](https://login.mitechconsult.com/oidc/.well-known/openid-configuration) | Admin console on Tailscale. Start regular sign-in from the application. |
| Filestash | [Files](https://filestash.int.mitechconsult.com/) · [Coolify deployment and audit](planning/2026-12-18-coolify-ownership-audit.md) | Owner Logto session. The live Hetzner app is `propria-filestash-hetzner`. The native WebDAV listener returned 207 for both Drive profiles and the S3 profile. People Discovery and the storage connectors use their existing Holdings-backed route. |
| Seafile | [Sign in](https://seafile.int.mitechconsult.com/accounts/login/) · [API check](https://seafile.int.mitechconsult.com/api2/ping/) | Seafile account. The API responds with pong. |
| Spacedrive | [Library](https://spacedrive.int.mitechconsult.com/) · [Coolify](https://coolify.int.mitechconsult.com/project/nbg0ocqqrf91xag492yjqf5i/environment/pqol69twwx07ln6c6ucoplkb/application/t1zh5qearrquo919xzshbrqq) | Owner Logto session. Coolify runs Spacedrive on Linode. Existing Drive, S3 and Holdings search failures are tracked in the [OVH exit audit](planning/2026-12-18-ovh-retirement.md). |
| LiteLLM | [Owner UI](https://litellm.mitechconsult.com/ui/) · [Private UI](https://litellm.int.mitechconsult.com/ui/) | Public entry uses Logto followed by native LiteLLM login. Private models API requires the assigned key. |
| Dawarich | [Private sign-in](https://dawarich.int.mitechconsult.com/users/sign_in) · [Map](https://dawarich.int.mitechconsult.com/map/v2) · [Coolify](https://coolify.int.mitechconsult.com/project/nbg0ocqqrf91xag492yjqf5i/environment/pqol69twwx07ln6c6ucoplkb/application/c5z6dw9soxa05cvnj6sm1y8k) | The map and sign-in redirects now stay on this hostname. Password sign-in returned 422. The old Keycloak issuer is retired. See the [redirect check](receipts/2026-12-14-dawarich-host.md). |
| OpenCode | [Private application](https://opencode.int.mitechconsult.com/) · [Health](https://opencode.int.mitechconsult.com/global/health) | Native Basic authentication. The Devbox is headless. |
| Public site | [mitechconsult.com](https://mitechconsult.com/) | Public landing page. |

## Servers and execution

The server links open Coolify and require a controller session. Use the existing SSH key profile for shell access. The dashboard and API have distinct credentials.

| Server | Admin link | Private connection | Purpose |
| --- | --- | --- | --- |
| Hetzner | [hetzner-control](https://coolify.int.mitechconsult.com/server/ecp2ngnwnr9m6eyog6dwnult) | `ssh hetzner-ts` · `100.77.129.19` | Coolify, proxy, Logto, ContextForge, hosted CLI, auth database, primary DNS |
| Linode | [linode-propria](https://coolify.int.mitechconsult.com/server/snqgfjkhypwrseewksjhlava) | `100.124.0.81` · `ssh -i ~/.ssh/ovh -o IdentitiesOnly=yes root@100.124.0.81` | Workbench, compute, data, Drive access, Filestash, Seafile, Devbox, secondary DNS |
| OVH application host | [ovh-app](https://coolify.int.mitechconsult.com/server/fmuao9enq3nxk8qw5hqjzzce) | `ssh ovh-app` · `100.72.169.40` | Retained legacy services and rollback state |
| OVH file host | [ovh-files](https://coolify.int.mitechconsult.com/server/cn89l8801u8gsginw1rxq5qt) | `ssh ovh-files-ts` · `100.91.190.107` | Retained legacy data |

Retired trials are omitted. The Windows terminal profile `coolify_tty-Feb` has terminal permission. The management CLI context `hetzner` uses the private dashboard URL. Use `coolify server list --context hetzner` to inspect it. Remote agents use the single Coolify connector below.

## Database connections

| Store | Address | Login and scope |
| --- | --- | --- |
| SurrealDB in Studio | `wss://surreal.int.mitechconsult.com` · [Version](https://surreal.int.mitechconsult.com/version) · [Health](https://surreal.int.mitechconsult.com/health) | Select namespace `analysis`, database `main`. Use a database credential. Verified 127 tables. |
| SurrealDB HTTP | [Server](https://surreal.int.mitechconsult.com) · [RPC](https://surreal.int.mitechconsult.com/rpc) · [SQL](https://surreal.int.mitechconsult.com/sql) | Use the SDK or authenticated protocol request. Studio takes the base address without a path. |
| SurrealDB service aliases | [Docs version](https://surreal-docs.int.mitechconsult.com/version) · [Intake version](https://surreal-intake.int.mitechconsult.com/version) | Same Linode server. Connector credentials and database scopes differ. |
| Application PostgreSQL | `probata-db:5432` | Linode private container network. Includes platform, holdings_ducklake, temporal, temporal_visibility, dawarich and litellm_admin. Use the owning service's database role. |
| Authentication PostgreSQL | `propria-auth-pg:5432` | Hetzner internal network. ContextForge and Logto databases. |
| Dragonfly | `propria-dragonfly:6379` | Hetzner private network. ContextForge DB 0 and owner ForwardAuth DB 2. |
| Seafile MariaDB | [Coolify application inventory](https://coolify.int.mitechconsult.com/api/v1/applications/gnzgkykprdutkia34nsnq7eq) | `db:3306` on the Seafile application network only. |
| Temporal | `100.124.0.81:7233` · [Dashboard](https://temporal.int.mitechconsult.com/) · [Tailscale service](https://temporal.tilapia-skilift.ts.net/) | Native gRPC on the tailnet. Both dashboards read live namespaces and workflows from Linode. |
| Unity Catalog | [Catalog list](https://unity-catalog.int.mitechconsult.com/api/2.1/unity-catalog/catalogs) | Private API returned two catalogs. |
| Think run databases | [Think connector](https://think.mcp.mitechconsult.com/mcp) | The host process owns embedded stores. Export retained graphs through Think. No separate Studio URL for an embedded process. |

## Storage locations

| Root in Filestash | Physical source | Evidence |
| --- | --- | --- |
| `/Google Drive salem85/` | [Google Drive](https://drive.google.com/drive/my-drive) with the Salem85 account | 63 top-level entries and a full 4,850-byte read |
| `/Desktop share/` | Windows `E:\AI_Workspace\Projects\Propria` via the existing `platform-workspace` share | Full 2,512-byte README matched its Windows hash |
| `/Probata exchange/` | Linode exchange | Both connectors read the same 1,383-byte README. A temporary 91-byte write was read back and removed. |

Salemnet and Salemnma need renewed Google consent. B2 is absent from active Filestash roots. Historical Holdings search still relies on unavailable DuckLake Parquet. A fresh Drive search does not reconstruct historic lineage.

## APIs and operator references

| Service | Entry point | Authorization |
| --- | --- | --- |
| Coolify REST | [Servers](https://coolify.int.mitechconsult.com/api/v1/servers) · [Applications](https://coolify.int.mitechconsult.com/api/v1/applications) · [Deployments](https://coolify.int.mitechconsult.com/api/v1/deployments) | Bearer with the required management scope. The hosted execution service already has its credential. |
| ContextForge REST | [Servers](https://contextforge.int.mitechconsult.com/servers) · [Gateways](https://contextforge.int.mitechconsult.com/gateways) · [Tools](https://contextforge.int.mitechconsult.com/tools) · [OpenAPI](https://contextforge.int.mitechconsult.com/openapi.json) | Operator bearer. Use the ContextForge skill and its packaged cf.py. |
| Logto | [OIDC](https://login.mitechconsult.com/oidc/.well-known/openid-configuration) | Use the registration and authorization endpoints in the issuer metadata. |
| Workbench | [API origin](https://workbench.int.mitechconsult.com/) · [Live stream](https://workbench.int.mitechconsult.com/api/live) | Private. The same origin serves Studio under /api/studio. |
| Legal | [API docs](https://legal-api.int.mitechconsult.com/docs) · [Work Desk identity](https://legal.int.mitechconsult.com/api/legal/v1/auth/whoami) | Use the Work Desk for signed requests. |
| Docstore | [API docs](https://docstore-api.int.mitechconsult.com/docs) · [Health](https://docstore-api.int.mitechconsult.com/health) | Private service and scoped Docstore access. |
| Holdings | [WebDAV root](https://holdings.int.mitechconsult.com/) | Authenticated WebDAV PROPFIND. The two REST gateway prefixes require their own service credentials. |
| Devbox | [A2A](https://devbox.int.mitechconsult.com/a2a/) | Authenticated POST. Git-backed Coolify app `propria-devbox-linode`. Use Agent Workers for MCP. |
| LiteLLM | [Model list](https://litellm.int.mitechconsult.com/v1/models) | Private API key. The authenticated list returned 802 model records. |

## ContextForge and MCP connections

[Private ContextForge MCP](https://contextforge.int.mitechconsult.com/mcp) accepts the configured client bearer. [Public gateway](https://mcp.mitechconsult.com/mcp) is the aggregate endpoint for existing authorized machine clients. Prefer the individual connector address below in ChatGPT.

| Service | Copy this endpoint | Use |
| --- | --- | --- |
| coolify | [https://coolify.mcp.mitechconsult.com/mcp](https://coolify.mcp.mitechconsult.com/mcp) | Logto · Native read-only inspection and hosted CLI, API, skills and code mode |
| think | [https://think.mcp.mitechconsult.com/mcp](https://think.mcp.mitechconsult.com/mcp) | Logto · Hosted graphs, memory and thinking methods |
| seafile | [https://seafile.mcp.mitechconsult.com/mcp](https://seafile.mcp.mitechconsult.com/mcp) | Logto · Seafile service access |
| docstore | [https://docstore.mcp.mitechconsult.com/mcp](https://docstore.mcp.mitechconsult.com/mcp) | Logto · Document search and source access |
| dev-docs | [https://dev-docs.mcp.mitechconsult.com/mcp](https://dev-docs.mcp.mitechconsult.com/mcp) | Logto · Developer documentation |
| propria-surreal-db | [https://propria-surreal-db.mcp.mitechconsult.com/mcp](https://propria-surreal-db.mcp.mitechconsult.com/mcp) | Logto · Propria analysis/main. Use this URL in Gemini. [Private bearer](https://contextforge.int.mitechconsult.com/propria-surreal-db/mcp) also available. |
| surrealdb | [https://surrealdb.mcp.mitechconsult.com/mcp](https://surrealdb.mcp.mitechconsult.com/mcp) | Logto · Docstore probata/docs |
| surreal-agent-memory | [https://surreal-agent-memory.mcp.mitechconsult.com/mcp](https://surreal-agent-memory.mcp.mitechconsult.com/mcp) | Logto · Shared graph memory |
| surreal-cloud-db | [https://surreal-cloud-db.mcp.mitechconsult.com/mcp](https://surreal-cloud-db.mcp.mitechconsult.com/mcp) | Logto · SurrealDB cloud operations |
| agent-workers | [https://agent-workers.mcp.mitechconsult.com/mcp](https://agent-workers.mcp.mitechconsult.com/mcp) | Logto · Devbox and worker tasks |
| storage-read | [https://storage-read.mcp.mitechconsult.com/mcp](https://storage-read.mcp.mitechconsult.com/mcp) | Logto · Read-only native Filestash tools (ls/cat/pwd/cd) |
| storage-write | [https://storage-write.mcp.mitechconsult.com/mcp](https://storage-write.mcp.mitechconsult.com/mcp) | Logto · Native Filestash read/write (ls/cat/pwd/cd/save/mkdir/touch/mv/rm) |
| search | [https://search.mcp.mitechconsult.com/mcp](https://search.mcp.mitechconsult.com/mcp) | Logto · Docstore search and retrieval |
| holdings-personal | [https://holdings-personal.mcp.mitechconsult.com/mcp](https://holdings-personal.mcp.mitechconsult.com/mcp) | Logto · Private catalog. Search still depends on unavailable historical Parquet |
| custom-runtime | [https://contextforge.int.mitechconsult.com/custom-runtime/mcp](https://contextforge.int.mitechconsult.com/custom-runtime/mcp) | Private bearer · Shared runtime utilities |
| file-toolkit | [https://contextforge.int.mitechconsult.com/file-toolkit/mcp](https://contextforge.int.mitechconsult.com/file-toolkit/mcp) | Private bearer · File operations and repair catalog |
| holdings-read | [https://contextforge.int.mitechconsult.com/holdings/mcp](https://contextforge.int.mitechconsult.com/holdings/mcp) | Private bearer · Holdings catalog broker reads (exact-version / metadata / browse) |
| holdings-write | [https://contextforge.int.mitechconsult.com/holdings-write/mcp](https://contextforge.int.mitechconsult.com/holdings-write/mcp) | Private bearer · Holdings catalog broker writes (copies / history / plan-migration) |
| people-discovery | [https://contextforge.int.mitechconsult.com/people-discovery/mcp](https://contextforge.int.mitechconsult.com/people-discovery/mcp) | Private bearer · Discovery sources |

## Hosted Coolify quick start

The Codex plugin initially enables eight operations. Use `coolify-write-get-hosted-cli-skill` for the operator guide. Call `coolify-write-describe` for the live catalog or pass an operation name to see the argument schema. Give `coolify-write-execute` this program to compare a CLI and API read on the existing deployment.

```python
app = cli_get_application(uuid="bxztsxwx5bspyhp7frz9gznn")
api = get_application(uuid=app["uuid"])
[app["name"], app["status"], api["status"]]
```

The hosted interpreter accepts named calls, literals, variables and indexed results. It does not run arbitrary shell commands. Use GitHub main and the existing Coolify resource for deployments. Verify the deployed commit and an actual authenticated operation.

[Operator skills](https://github.com/Cursedpotential/propria-plugins/tree/main/plugins/coolify-write/skills) · [Storage tests](receipts/2026-12-14-storage-filestash.md) · [Work Desk tests](receipts/2026-12-14-legal-workdesk-host.md)
