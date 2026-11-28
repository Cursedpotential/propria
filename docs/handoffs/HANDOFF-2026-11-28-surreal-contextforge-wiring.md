# Surreal ContextForge wiring

## DEAD

The retired Keycloak and OAuth bridge paths stay retired.

## PIVOTED

Use the existing Coolify MCP runtime, one read/write virtual server per hosted Surreal target, and the existing ContextForge and Logto. The IBM ContextForge reference now lives in the existing Dev Docs virtual server.

## RULINGS

The owner approved `tag:docker` for the three new private Tailscale services and authorized creating the database-level Editor credential and the Agent Memory read/write key. The two vendor credentials belong to the ContextForge upstreams. Human sign-in stays with the owner's Logto identity.

## UNCOMMITTED

The local `E:\AI_Workspace\Projects\Propria` drive stopped responding during the session. The earlier local staging handoff was preserved. The short-route proxy file is staged on `ovh-app` at `/tmp/propria-surreal-wire.hr2V4tHI/propria-surreal-connectors.yaml`. No new application build was needed. The staged proxy file has not been installed.

## BLOCKED ON OWNER

Surreal Cloud's one-time device authorization is required to provision the approved vendor credentials. The first CLI session timed out after 600 seconds without approval. A fresh device authorization uses the same isolated CLI directory. Do not send any vendor token or password in chat.

## Verified and remaining

- Exact Tailscale services `surreal-cloud-db`, `surreal-agent-memory`, and `contextforge-docs-mcp` use `tag:docker`, TCP 443, and the approved `ovh-files` service host. All three HTTPS health endpoints returned 204 from the running ContextForge container.
- Dev Docs retained its seven original tools and gained two IBM reference tools. An authenticated MCP search and exact-source read through `https://mcp.mitechconsult.com/dev-docs/mcp` returned the OAuth virtual-server documentation at `manage/sso/#mcp-and-ide-virtual-server-configuration`.
- Created the OAuth-enabled, team-visible Surreal virtual servers `a23fe9af556c4f19841c67b55f2a7cf5` and `73e159b542594f47828a373a9c53bf39`. Their exact short-route Logto resources use `mcp:access`, linked to the existing Propria MCP access role whose sole member was verified as `msalem85`. No upstream Surreal credential was created and neither virtual server has its tool membership yet.
- After Cloud authorization, use the official CLI in `/tmp/propria-surreal-wire.hr2V4tHI` on `ovh-app`. Scoped provisioning, ContextForge registration, and actual public read/write verification procedures are staged there. Verify the database Editor is scoped to `a-bridge2-far` `main/main`, and the Agent Memory service key only grants `memory:read` and `memory:write` for `rustic-panther`. Attach both team upstreams, apply the two short routes, then perform the actual operations and verify their exact records. Sign out the temporary Cloud CLI session after provisioning.
- Existing Coolify runtime deploy receipt is [commit 07cec1fd](https://github.com/Cursedpotential/propria/commit/07cec1fd25ab0547b886e129f7003c0821024974). Coordination is in [Stele TASK-35](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-35) and Engram `conv_vwg745xc4mms409-TpoDc`.
