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

None. The owner answered all four questions on 2026-11-29 at 19:24; his words are verbatim in Engram. The follow-up below implements those answers.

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

## Follow-up: owner answers implemented (2026-11-30 00:55 UTC)

- **Read server widened.** `contextforge:holdings-canary` in `secrets/holdings/catalog/root-grants.json` now also holds `b2/internal-replay/salem-data`, `gdrive/internal-replay/salemnet` and `gdrive/internal-replay/salemnma`. The ELT broker timeout went from 12 s to 60 s, because a B2 bucket-root listing takes about 15 s.
- **Names.**
  - `svc:holdings` (100.76.152.232, `holdings.tilapia-skilift.ts.net`, `tag:docker`, auto-approved) is advertised from ovh-files and serves port 8316.
  - The Filestash `Holdings` preset now points at that name. A backup of the old config is at `config.before-holdings-name-*.json` in `secrets/filestash-auth`.
  - The existing `svc:filestash` on ovh-app gained `/sse` and `/messages` handlers. They forward to Filestash's native MCP, now bound to `127.0.0.1:8334`.
- **Gateway credential.** The credential is a static Filestash session bearer, minted once with Filestash's own session encryption. It is kept at `secrets/filestash-auth/mcp-gateway-bearer` on ovh-app. It is the gateway's `bearer` auth on the new private gateway `holdings-filestash`.
- **ContextForge fix.** `patch_empty_cursor.py` stops paging when the cursor is an empty string. Filestash returns `nextCursor: ""` for `prompts/list`, so without the fix the registration stored every prompt twice and failed. The ContextForge tests pass on the devbox.
- **Tool servers.**
  - `holdings-read` (`fe850a62acf4458eb6d6b966ae888bbf`) has 13 tools and no write tools.
  - `holdings-write` (`371eceefc50d40a6bcbab6b310bc37d0`) has 18 tools.
- **Deploys:**
  - ContextForge `wjg2h1m56gxms5bubeoud7hh`
  - ELT `akkc9o9stbaweijewtbmxk9m`, at `27fe46f94`
  - Filestash compose updated, then a service restart

### Live evidence

- Through the gateway, `holdings-read` browsed all three real roots: B2 `salem-data` (14 entries), salemnet and salemnma. Filestash `ls /` listed all five folders. A write tool called on `holdings-read` returned `Unknown tool`.
- Through the gateway, `holdings-write` ran `mkdir`, `save`, `cat` (exact text), `mv`, `ls`, `rm` and `rm` on `/B2 Holdings/_task265-scratch`, with no browser involved. Direct native MCP by Tailscale name did the same on Exchange. All five mounts return 404 for the scratch path afterwards.
- `holdings.tilapia-skilift.ts.net` answers 401 without a login. `filestash.tilapia-skilift.ts.net/sse` serves MCP to the bearer.
- `https://filestash.int.mitechconsult.com/`, `/sse` and `/messages` each redirect with 302 to Logto (`login.mitechconsult.com/oidc/auth`).
- Desktop PUT 502 is still open under TASK-68.

### Filestash native MCP as the storage gateway

1. Filestash's MCP plugin serves `/sse` and `/messages`. Its bearer token is an encrypted Filestash session holding one storage connection.
2. That connection is the one Holdings WebDAV tree. Its nine tools (ls, cat, pwd, cd, save, mv, mkdir, touch, rm) act on B2, both Drives, Desktop and Exchange through that tree.
3. The plugin itself has no read/write split. The split comes from the two ContextForge tool lists over the one gateway.
4. Yes: the read-write tool server is simply that MCP, reached through the gateway. Nothing else was built.
5. Limits: there are no ranged or version-pinned reads (the catalog's `holdings-read` covers those). Desktop writes still fail at the broker.
