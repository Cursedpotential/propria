# Holdings · one deployment, read and read-write tool servers

2026-11-29 Eastern · Claude Code (Opus 5.5) · [TASK-265](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-265) · Engram `conv_0vJmrj0toHs9M5QK5e0ic`

## DEAD

- The read-only rclone WebDAV on port 8315. It had zero connections since its last start (Docker DNAT counter 0), so it was removed.
- Per-root DAV logins (`b2`, `gdrive`, `prod-salem-data`, `prod-salemnet`, `prod-salemnma`) and the separate `prod-holdings` read login.
- The unshipped write-journal modules: `holdings_b2_put.py`, `holdings_operation_client.py`, `holdings_spool.py`, `holdings_asgi_gate.py`, `holdings_asgi_body.py`, and `patches/holdings-operation-id-transport.patch`. They were in no image and imported by nothing shipped.
- The writer capability and scope checks in `provider_dav_auth.py`.
- Server names `config.production.writable.candidate.json`, `provider-readonly/` and `*.writable.candidate.json`. They are quarantined under `to_be_deleted/` on ovh-files. Only the owner deletes from quarantine.

## PIVOTED

The read/write split moved out of the infrastructure and onto the tool servers, as the owner ruled. Superindex, Agno, AgentOS, Weaviate and Neo4j stay dead.

## RULINGS

The owner's 2026-11-29 ruling, verbatim in Engram:

- One Holdings deployment reads and writes.
- The only guard is the switch between the read tool server and the read-write tool server. There are no further guards, journals, receipts, approval steps or hashing.
- When the owner explicitly says to delete, confirm what will be deleted, then delete it.

## UNCOMMITTED

None from this lane. `modules/Probata/probata/deploy/litellm-model-gateway/db_models.json` was dirty in the shared checkout before this work and is not mine.

## BLOCKED ON OWNER

1. **Read tool server scope.** The read server is the private ContextForge `Holdings` server, which has nine read tools and no write tools. Its gateway grant covers only the public fixture roots. `holdings-browse` returns 404 for `salem-data`, `salemnet` and `salemnma`. To let agents read those three roots, the three production roots must be added to that gateway subject in `/data/probata/secrets/holdings/root-grants.json`. That widens what agents can read, so it needs your yes.
2. **Read-write tool server reachability.** The read-write server is Filestash's native MCP, which uses your Logto session over the same tree. Traefik routes public `/mcp` on `filestash.int.mitechconsult.com` to `noop`. Registering it in ContextForge as a second filtered server needs a Filestash credential stored at the gateway, and that is a new credential. Choose one: keep native MCP for owner sessions only, or approve storing a gateway credential.
3. **Port number.** The one DAV port stays 8316 (`HOLDINGS_DAV_PORT`). Filestash's `Holdings` preset URL is encrypted in its config, and changing it needs the Filestash admin password. The unused port 8315 is gone.

## What runs now

`holdings-provider-broker` (Coolify app `6xjiaoeqy5czdag6dkltdixr`, commit `30ddd1398`) runs:

- the native API on port 8314;
- one writable `rclone serve webdav` on 127.0.0.1:8330;
- `holdings-local-dav` on `0.0.0.0:8316`, which fronts the rclone tree and the two local folders.

It reads one config file, `/data/probata/config/holdings-provider-broker/holdings.json`, with `roots` and a single `unified` section. The ELT mounts the same file. Credentials come from one directory, `/data/probata/secrets/holdings/provider`. The bucket, prefix and Drive roots are unchanged: B2 `salem-data` at the bucket root, plus the `salemnet` and `salemnma` folder IDs.

## Evidence (live, 2026-11-30 00:06 UTC)

- The listeners are exactly 8314, 8316 and the internal 8330 to 8334. The port 8315 check returned closed. Unauthenticated PROPFIND returned 401, and a wrong login returned 401.
- The DAV root lists all five mounts.
- These mounts passed MKCOL, PUT, GET (exact bytes), MOVE, GET and DELETE on a scratch folder, and the folder then returned 404:
  - B2 Holdings
  - Google Drive salemnet
  - Google Drive salemnma
  - Probata exchange
- Desktop share PUT returned 502. That failure predates this change and is owned by the Codex TASK-68 lane. The scratch folder was removed.
- On the read server, `tools/list` and fixture `holdings-browse` returned entries. The production roots returned 404, as described in blocker 1.
- The ELT container is healthy.
- **Not verified by me:** the owner's Filestash browser and native MCP, which need your Logto session. Filestash's connection uses the same login and port as before.

## Resumption

1. Get the owner's answers on blockers 1 to 3.
2. On a yes to blocker 1, add the three production roots to the fixture gateway subject's grant. Then verify `holdings-browse` and `holdings-read` on each root.
3. Have the owner open Filestash and confirm all five folders.
4. Complete TASK-265.
