# Routing and external MCP sign-in plan — 2026-11-29

Status: step 0 executed under TASK-293 (see Execution log); steps 2–3 wait on Cloudflare access. Owner words are in Engram
`conv_0vJmrj0toHs9M5QK5e0ic` (20:16–20:32 EST). This file is Claude's summary.

## Target exposure model (owner)

| Name | Reachable from | How |
|---|---|---|
| `mitechconsult.com` (root) | Outside | Public |
| `mcp.mitechconsult.com` (possibly `mcp.int.`, shape to decide) | Outside | Only through the MCP server, behind the proxy, with authentication |
| `<service>.int.mitechconsult.com` | Inside only | Internal proxy, for ease of use; never exposed externally |

- Filestash is externally available only through MCP.
- Go services and MCP servers use mcp-go with tsnet, so each gets its own Tailscale address and service.
- Coolify's proxy terminates HTTPS. Every name keeps HTTPS.
- ContextForge virtual servers have UUID URLs; each gets a short MCP alias.
- Nothing may break: test every working route before and after each change.

## Facts so far

- Every `*.int` name is a public Cloudflare A record to ovh-app (40.160.5.19). This violates the model, and the owner attributes it to Codex.
- `id.int.mitechconsult.com` does not resolve at all, publicly or locally, yet MCP configs name it as the identity host. If that is the issuer, no external client can sign in.
- Cloud agents (Letta Cloud is a remote agent with remote MCP connections) fail with roughly "no authorized callback URL". Auto-discovery is not working properly.
- The old routing used Authentik plus an extra worker and proxy. That design is retired, so do not restore it. Logto has never been made to work correctly.
- Four systems interact: Cloudflare DNS, Logto, Coolify/Traefik and ContextForge.

## Steps

0. **External MCP sign-in.** Get Logto OAuth, OIDC and dynamic client registration working correctly.
   - Build from current Logto and ContextForge documentation.
   - Trace one real failing cloud connection; Letta is the test case.
   - Coordinate with TASK-35 (Logto migration, Codex), not duplicate it.
   - Evidence probe in progress: `step0-oauth-evidence.md`, to be committed here.
1. **Inventory today's routes**, all four layers per service. Reuse Stele DOC-229 and DOC-101 and `docs/planning/mcp-discovery-20261128/`.
2. **Target map**, one row per service, for the owner's sign-off. Open questions:
   - Is the external name `mcp.` or `mcp.int.`?
   - Where does sign-in live publicly?
   - Which browser UIs stay external?
3. **Fix routing one service at a time.**
   - Record each DNS record and route before changing it.
   - Switch internal certificates to DNS validation. This needs a Cloudflare DNS-edit token, which we do not have.
   - Do Logto and Coolify last.
   - Re-test the full list after each change.
4. **Upgrade ContextForge** to the current release, with the optional web UI, desktop companion app and CLI.
   - Record virtual-server IDs before the upgrade; re-check every alias after it.
5. **Drift check.** A read-only script compares the four layers against the map and reports drift. It blocks nothing.

## Coolify's documented method (read 2026-11-29)

Sources: coolify.io/docs/knowledge-base/how-to/secure-your-server, .../proxy/traefik/dns-challenge, .../proxy/traefik/wildcard-certs, .../servers/firewall.

- **DNS-01:** in Servers > server > Proxy > Configuration, add `CF_DNS_API_TOKEN` to the traefik service environment. Replace the `httpchallenge` flags with `--certificatesresolvers.letsencrypt.acme.dnschallenge.provider=cloudflare` and `...dnschallenge.delaybeforecheck=0`, then restart the proxy. The token needs DNS edit on the zone.
- **Wildcard:** a Proxy > Dynamic Configuration file with a `HostRegexp` router, `tls.certResolver: letsencrypt` and `domains: main/sans ['*.int.mitechconsult.com']`. It covers one level only.
- **Server hardening:** close ports in the provider firewall, because Docker bypasses UFW. Allow 22 only from the owner's IP. Keep 80/443 open. Close 8000/6001/6002 once the dashboard works by domain or on the Tailscale IP. The dashboard can be moved to the Tailscale IP. Verify with an external `nmap`.
- Private names follow the `expose-private-service` skill: an A record to the tailnet IP with `proxied=false`, plus one Traefik route file per service.

## Execution log (TASK-293, Claude Code · Opus 5.5, 2026-11-30 UTC)

### Step 0, external sign-in: done and verified (commit 10d1e5c99)

- **Cause found.** Letta Cloud (user agent `node`, Google Cloud addresses) reached Logto on 2026-11-29 17:26–17:28 UTC. It read the protected-resource document, then OIDC discovery, then `POST /oidc/reg` returned 400 four times. The 250-byte body is `invalid_redirect_uri`, the hosted-callback allow-list.
- **DCR patch.** `propria-dcr.ts` no longer has an allow-list. Any well-formed redirect URI of up to 512 characters registers, one to five per client. At `/oidc/auth`, oidc-provider exact-matches the registered value. Public clients only, PKCE S256 required.
- **What still registers.** `http://example.org/cb` and loopback both return 201. `javascript:` is refused by the provider. No extra guard was added.
- **Consent.** A fresh DCR client gets `mcp:access` on every `mcp.` resource, including memsearch and coolify, the two Letta tried. It also gets `profile` and `email`. This matches the scopes the protected-resource documents advertise.
- **Image.** `local/propria-logto:1.46.0-dcr-r3` was built on ovh-app, because the devbox has no Docker daemon. Build args and env match r2. The bundle no longer contains the allow-list. Logto service `otj5marmhwyfgwls7rnwq7n7` runs r3. Rollback: `set-service-image` to `-r2`, then restart the service.
- **RFC 8414.** The Traefik file `propria-logto-oauth-metadata.yaml` (repo `deploy/docker/logto/oauth-metadata.traefik.yaml`) serves these from the OIDC document:
  - `/.well-known/oauth-authorization-server/oidc`
  - `/.well-known/openid-configuration/oidc`
  - `/oidc/.well-known/oauth-authorization-server`

  All three return 200 publicly, with issuer `https://login.mitechconsult.com/oidc`. Rollback: delete the file.
- **Holdings aliases.**
  - `/holdings/mcp` routes to holdings-read (`fe850a62…`, 13 tools).
  - `/holdings-write/mcp` routes to holdings-write (`371eceef…`, 18 tools).
  - The ContextForge app `git_commit_sha` was changed from `27fe46f94` to `10d1e5c99`, then deployed.
  - Both servers are private with OAuth off, so they accept the gateway bearer only. Their protected-resource documents return 404.
- **Verified live:**
  - Registration with `https://app.letta.com/oauth/callback` returned 201, as public and native.
  - Registrations with `https://example.org/cb` and the claude.ai callback both returned 201.
  - `client_secret_post` is still refused with 400 `invalid_client_metadata`.
  - `/oidc/auth` with S256 and `resource=…/docstore/mcp` returned 303 to `/sign-in?app_id=…`, which is the interaction before consent.
  - A mismatched `redirect_uri` returned 400 `invalid_redirect_uri`.
  - A request without PKCE was rejected with "requires PKCE".
  - The probe clients were deleted (204).
- **Route matrix.** All 35 aliases plus the two new ones were probed before and after: anonymous initialize, the protected-resource document, and authenticated `tools/list`. The only changes are the two Holdings aliases, which went from 404 to 200. Anonymous calls return 401 everywhere. An anonymous `tools/call` of `holdings-filestash-rm` on `/holdings-write/mcp` returned 401.
- **Already broken before this work.** cloudflare-docs, context7, context-awesome and remote-mcp return 404 even with a token, because their servers no longer exist. `/think/mcp` has 0 tools and its protected-resource document returns 404.
- **`id.int` configs.** No local MCP config names `id.int`. surreal points at `https://mcp.mitechconsult.com/surrealdb/mcp`, whose protected-resource document already advertises `login.`. unified-thinking points at `/think/mcp`, but its challenge advertises a protected-resource document that returns 404 "Server not found", even at the canonical `/servers/0b1f…/mcp` path. That is a ContextForge-side fault, which clearing auth will not fix. The stale issuer is cached Claude Code OAuth state in `~/.claude/.credentials.json` (9 references). The owner clears it with `/mcp` > server > clear authentication or re-authenticate. The agent did not edit credentials.

### Step 1, `int.` inventory (2026-11-30 03:40 UTC)

- All 23 names below have a public A record to 40.160.5.19, answered by 1.1.1.1. That means the records are DNS-only, not proxied.
- From outside, each name returns 302 on 443.
- Each name is served by a Traefik file route on ovh-app in `propria-public-portal.yaml`. filestash also has routes in `filestash-owner-logto.yaml`.
- `coolify.int` and `id.int` do not resolve (NXDOMAIN).
- The old value of every record below is A 40.160.5.19.

| Name | Upstream |
|---|---|
| attu | 100.91.190.107:3001 |
| contextforge | 100.72.169.40:4444 |
| databasement | 100.72.169.40:3022 |
| devbox | https 100.91.190.107:6901 |
| edit | 100.72.169.40:9077 |
| family-court | 100.91.190.107:9077 |
| fileflows | 100.91.190.107:9076 |
| files | 100.91.190.107:5244 |
| filestash | 100.72.169.40:3023 |
| homepage | 100.72.169.40:3012, plus progress 3020 and oauth2-proxy 9078 |
| infisical | 100.91.190.107:8880 |
| kasm | https 100.91.190.107:8443 |
| legal | 100.72.169.40:3011 |
| librechat | 100.91.190.107:3080 |
| llmprobe | 100.91.190.107:8031 |
| metabase | 100.72.169.40:9074 |
| n8n | 100.91.190.107:5678 |
| neo4j | 100.91.190.107:7474 |
| opencode | 100.91.190.107:4096 |
| portkey | 100.72.169.40:8787 |
| progress | 100.72.169.40:3020 |
| temporal | 100.91.190.107:8233 |
| workbench | 100.72.169.40:9071 |

Three of these names belong to dead systems: neo4j, portkey and infisical.

### Steps 2–3: waiting on Cloudflare

This session has no Cloudflare code-mode connector, and no Cloudflare DNS-edit token is on file. Two steps need it:

- the DNS-01 resolver, which needs `CF_DNS_API_TOKEN` in the Traefik environment;
- repointing the A records to the tailnet IP with `proxied=false`.

No `int.` name has been moved. (Superseded below.)

### Steps 2–3, done 2026-11-30 04:40–05:00 UTC, after the owner authorized Cloudflare

- **Records moved.** 22 `int.` A records now point to 100.72.169.40 (ovh-app tailnet), `proxied=false`. progress went first, then the rest. The old values (A 40.160.5.19) and record ids are in a TASK-293 comment.
- **n8n removed.** The owner ruled n8n dead. Its record and router are deleted.
- **Routers restricted.** Every `int.` router in `propria-public-portal.yaml` and `filestash-owner-logto.yaml` now carries `tailnet-only@file`. That middleware is an ipAllowList for 100.64.0.0/10 and fd7a:115c:a1e0::/48. Live copies are in `traefik/`; backups are `*.bak-task293` on ovh-app.
- **Verified for every name:**
  - From the tailnet: HTTPS valid, 302 to sign-in.
  - Public IPv4 with the Host header: 403.
  - Public IPv6: no response.
- **Unchanged after the moves.** `mcp.` returns 401 anonymous and `login.` discovery returns 200.
- **DNS-01 resolver and wildcard certificate: waiting on the owner.** The steps are in `traefik/PROXY-DNS01-CHANGE.md`. The deadline is about 2026-12-01, when the `kasm.int` renewal starts.
- **Not done: public names outside `int.`** About 45 names still point to public IPs, for example `coolify.`, `workbench.`, `weaviate.` and `agentos.`. Many are dead or redirect-only, and each needs an owner decision.

The inventory comes from the Traefik routes, not the DNS zone. The zone may hold further records. ovh-app also answers these names on its public IP by Host header, so a DNS move alone does not make them unreachable from outside. Each route also has to be bound to the tailnet, or the public entry points refused.

## Standing checks

- `holdings-write` (delete tools) must refuse unauthenticated calls from outside. Re-check after every auth change.
- Simplification items 2–7 (TASK-259..264) must not change routing or auth hosts while this plan runs.

### oauth2-proxy to Logto, stable names, dead hosts (2026-11-30 10:00–10:20 UTC, Claude Code · Opus 5.5)

- **oauth2-proxy signs in at Logto.** Logto app "Propria Portal" (`is8oufncmjkcby7r3en0j`, traditional web, redirect `https://homepage.int.mitechconsult.com/oauth2/callback`) already existed (made 2026-11-27); it was reused, not duplicated. Coolify project shared variables `LOGTO_ISSUER_URL`, `OAUTH2_PROXY_CLIENT_ID`, `OAUTH2_PROXY_CLIENT_SECRET` (secret) hold the values; the app env references `{{project.*}}`. The compose (commit cc03b6d7a) reads the issuer from `LOGTO_ISSUER_URL`. Redeployed. `homepage.int/` now 302 to `login.mitechconsult.com/oidc/auth?client_id=is8ouf…`, then 303 to `/sign-in?app_id=…`. Full sign-in needs the owner's password and is not verified.
- **Stable upstream names.** Raw tailnet IPs replaced with MagicDNS machine names (`ovh-app`, `ovh-files`, `ion-control` `.tilapia-skilift.ts.net`) in `propria-public-portal.yaml`, `filestash-owner-logto.yaml`, `propria-coolify-int.yaml`. `propria-logto-oauth-metadata.yaml` now uses `http://logto:3001` (the Logto compose service alias on its network, which coolify-proxy joins). Shared variables added: `TAILNET_DOMAIN`, `OVH_APP_TAILNET_HOST`, `OVH_FILES_TAILNET_HOST`, `ION_CONTROL_TAILNET_HOST`. Route files hold the names literally: Traefik file routes can only read variables through the proxy's own environment, which needs a proxy restart (not done).
- **Dead hosts removed from routing** (DNS records untouched): `infisical`, `neo4j`, `portkey` `.int` routers and their services, plus the unused `n8n-svc`; `infisical`, `n8n`, `neo4j`, `portkey`, `weaviate`, `weaviate-ui` from `propria-tailnet-shortnames.yaml`. Those names now return 404.
- **Per-host certificates.** The shortnames https router (one combined certificate, main `attu.mitechconsult.com`) is split into one router per host. Traefik keeps serving the existing combined certificate (valid to 2027-02-21) until renewal, then requests each name on its own.
- **Backups** now live outside the watched directory: `/data/coolify/proxy/backups/task293-20261130/` (this run's `.bak` files plus the two older `*.bak-task293`).
- **Route matrix** before and after every file: unchanged except the dead names (302/403 to 404). Coolify (`coolify.int`, ts.net, ion-control :8000), `login.` discovery and the three RFC 8414 paths (200), `mcp.` anonymous (401) unchanged.
- **ContextForge 1.1.0** accepts a caller-chosen server `id` at creation, but validates it as a UUID (`ServerCreate.validate_id` → `SecurityValidator.validate_uuid`). No slugs. A deterministic UUID (for example UUIDv5 of the alias) would survive recreation. Alias map for TASK-294 is in the TASK-293 comment of this date.
- **Pre-existing faults seen:** `propria-agent-workers.yaml` routes to `contextforge@docker`, which no longer exists (error on every reload). The `int.` names have no valid certificate (HTTP-01 fails on the tailnet IP; DNS-01 waits on the owner).

### TASK-298: old portal and oauth2-proxy removed; shortnames to the tailnet (2026-11-30 13:30-14:10 UTC, Claude Code · Opus 5.5)

Owner 08:35 "yes remove those"; 08:36 shortnames to tailnet-only DNS. Backups of the live route files before this run: ovh-app `/data/coolify/proxy/backups/task298-20261130/`.

- **`int.` routers.** `oauth2-forwardauth`, `-token`, `strip-legacy-identity` and `portal-editor-frame-ancestors` removed from `propria-public-portal.yaml`; every router carries only `tailnet-only@file` (opencode keeps `opencode-native-auth@file`). Public IP: 403 for all. Tailnet: workbench, files, opencode, temporal 200; contextforge 303 to /admin; filestash 302 to Logto (its own sign-in); legal 401 `Authenticated public UI session required` (its BFF still wants the old oauth2-proxy session; app change needed); devbox 401 (Kasm basic auth). attu, databasement, edit, family-court, fileflows, kasm, librechat, llmprobe, metabase return 502: their upstream ports refuse connections (apps not running); the login redirect used to hide this.
- **Portal leftovers removed.** Routers `oauth2-proxy-paths`, `homepage-progress-path`, `homepage-public`, `progress-public`; services `oauth2-proxy-svc`, `homepage-public-svc`, `progress-board-svc`; `tailnet-shortname-homepage`. Kept: `edit.int` (code-server on :9077, a separate app; it is down).
- **Coolify deleted.** Apps `propria-portal` `tvnv932wjspjd6xj8uvb2r0f` and `oauth2-proxy` `aarflwqxkcgvkixy9lfzwsr9` (no volumes existed). Shared variables `LOGTO_ISSUER_URL` (id 36), `OAUTH2_PROXY_CLIENT_ID` (37), `OAUTH2_PROXY_CLIENT_SECRET` (38) still exist: no API, and the direct database delete was refused. Nothing references them.
- **Logto.** App "Propria Portal" `is8oufncmjkcby7r3en0j` deleted (204, then 404).
- **DNS deleted.** `homepage.int` d03ffe08bb585e5d93e06ffd55dde137 (was A 100.72.169.40), `homepage` 3c483951708080ad291ddb1ee841da65 (was A 40.160.5.19), `progress.int` 3e06696674821d72a7bb3a5b4c8099f3 (was A 100.72.169.40).
- **Shortnames repointed** to A 100.72.169.40, proxied=false; old value was A 40.160.5.19 for every one. Every shortname router and the :80 router now carry `tailnet-only@file` first, then the redirect to `<name>.tilapia-skilift.ts.net`. Tailnet: 302. Public IP: 403.

| name | record id |
|---|---|
| attu | 26544497b3a818a6303e226fa67400e9 |
| cloudbeaver | 264e3ead2e11ac101acdd6da83f5c157 |
| contextforge | c85b015ae63c74310efe6514edb38b5f |
| coolify | b283a897301affb77dd224bfab430f92 |
| coolify-mcp | 096e5d8e0b01df194fbc15531c526b4f |
| dbgate | 44e33fa19269cd60e1e093194313b335 |
| desk | 7fcd0e95eba916f8770c3ac4b657f4b2 |
| devbox | 89ea0bd21ca2f0c2c68c477515d4c3b2 |
| docstore-api | be7d0392f4899081b42a5d0c230e1296 |
| fileflows | c40ac2fc8f572c86c7df47d1491fbeaf |
| files | 3b8f65c04eddc5b428a63b414dbb13d7 |
| filestash | 6c4ee99167d6c79802ff771484227364 |
| kasm | 01349274c5765f10e928e6762af8f68f |
| legal | 9d93e5e7566ab313393f42d69a12cbb6 |
| legal-api | 7824e197e3b99d6c5f06d36bf1e68e6f |
| librechat | 12759f0e3284163e5651f1df6599438e |
| llm-probe | bcecd14cba1c43a70bf8eae1c905f901 |
| llm-probe-ui | 9c5438095171d8f55ef7664a91ca43b1 |
| metabase | 225ce78ee327b11f74d0ea65cbeee39c |
| opencode | 95a41f919f9186d8ba2238357a24e892 |
| pgadmin | 59922b9cb0805197c64edfa69274f76e |
| platform-api | 1575ab9e6fab0477151b97fe7a7c63b0 |
| platform-tools | 46b8d671b018707a575e77ddff0df410 |
| portal-edit | a6c1ca5fa5d49329b28b291af65639f7 |
| spacedrive-gate | 44a0396fa25afeb438ce2819f9d609b3 |
| surreal | 049069c54712d811c0f808a6446da71a |
| surreal-docs | 0d081f936b9bd1f4e5e7a509456fac9f |
| surreal-intake | 3e0a8657b4a64c76126e148826408aa2 |
| surrealist | 239844b3423534cb5f78e10efc4bc566 |
| temporal | a545a7a7408fb85bddd19dc99925a2da |
| tool-gateway | 7561a5f238a3ba5ba7aaaefa7f709e13 |
| workbench | 2fe1276ef88c3fbadf3a0fb43a837cde |

- **Root `mitechconsult.com`.** Served by a proxied AAAA `100::` record (Cloudflare), not by the portal; 200. Untouched. The owner decides what it serves.
