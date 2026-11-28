# Every way in: route audit, 2026-11-22

> _Byline: Claude Code · Opus 5.5 · 2026-11-22 ~09:30 EST._ Read-only. Nothing was changed while making this.
> Matt asked: "Just check all of the fucking routes. All of the ways in complete audit."
> The **Proposed** column is mine, not Matt's. Nothing changes until he marks a row.

## How it was checked

| Source | What it gave | Limit |
|---|---|---|
| ovh-files over SSH (`ubuntu`, new key) | listening ports, Docker port bindings, Traefik labels and files, Tailscale serve | no sudo: no process names for host listeners, no firewall rules |
| Coolify API (ion-control) | every app and service, its server, ports in its compose, Traefik rules, fqdn | compose port lists are parsed text |
| Cloudflare DNS zone (MCP, after access was restored 09:30) | every record | — |
| HTTPS request to every public name | status and redirect | — |
| TCP connect to public and tailnet IPs | which ports answer | ovh-app, ion-control and the trial hosts: port answers only, no process |
| ContextForge API | MCP gateways and virtual servers | — |
| `tailscale status` | tailnet machines | Tailscale services on hosts other than ovh-files are not visible |

**Correction (09:20):** the old `ovh` key still works as root on ovh-app and both trial hosts; I had only tried it as `debian`. ovh-app's internals were not yet read for this audit.

## Matt's rulings on this audit (09:20)

- Only ovh-app's proxy and ion-control answer from the internet. Every other server is tailnet only.
- The public MCP names go through Cloudflare's proxy.
- Subdomain and domain names follow one consistent pattern.
- Dawarich is publicly accessible.
- Trial servers ovh-trial-app and ovh-trial-data are dead (09:22, not paid for).
- Naming (09:23): `int.` for internal routing, the root domain for external, `mcp.` for MCP behind Cloudflare's proxy and reverse-proxy protection.
- Proposed by Matt (09:24, a question): `ts.` names to mask the tailnet URLs.
- The new key goes on ovh-app and ion-control (09:22). Done on ovh-app and ion-control (verified 10:09: the new key logs in as root on both).

## SSH access (checked 09:20)

| Server | Old key `~/.ssh/ovh` (SHA256:tZLFiQ28…, Coolify's "ovh-fleet-key") | New key `ovh-files-devbox-2026-11-21` |
|---|---|---|
| ovh-app | **works** as root | refused |
| ovh-trial-app, ovh-trial-data | **work** as root | not tried |
| ovh-files | **refused** (root and ubuntu) | works as ubuntu |
| ion-control | refused as root (already refused in earlier sessions; Coolify reaches it with its own "localhost's key") | refused |

On ovh-files, `/home/ubuntu/.ssh/authorized_keys` was rewritten 2026-11-21 15:36 (server time) and now holds only the new key (comment `micah-ovh-files-devbox-2026-11-21`). Coolify's ovh-files server was switched to user `ubuntu` with that key at 18:31 UTC the same day. That is how the old key lost ovh-files.

## Machines

| Machine | Tailnet | Public | Public ports that answer | Coolify items |
|---|---|---|---|---|
| ovh-app | 100.72.169.40 | 40.160.5.19 | 80, 443 | 20 |
| ovh-files | 100.91.190.107 | 51.81.83.191 | **none** (firewall holds) | 33 |
| ion-control (Coolify itself) | 100.98.98.38 | 74.208.130.34 | 80, 443 (answers 503) | 0 |
| ovh-trial-app | 100.84.202.29 | ? | not probed | 3 trial services |
| ovh-trial-data | 100.108.135.88 | ? | not probed | 0 (port 5433 answers on tailnet) |
| tool-gateway-node | 100.126.220.36 | — | — | (a tsnet node, no ports answered) |

Tailnet: **157 machines, 6 online. 145 are offline `codex-*` nodes.**

## Full DNS zone (Cloudflare, read 09:32 after access was restored)

`mitechconsult.com`: 82 records (71 A, 2 AAAA, 3 MX, 6 TXT). `msalem.space`: 2 A records, both Cloudflare-proxied, not part of this platform.

Only the apex, `www` and `logto` go through Cloudflare's proxy. **Every other name points straight at a server's public IP, not proxied:** 69 at ovh-app (40.160.5.19), and 2 (`milvus`, `windmill`) at ovh-files (51.81.83.191), which time out.

What each name does today (HTTPS request to each):

| Pattern | Count | Behaviour | Names |
|---|---|---|---|
| `<name>.mitechconsult.com` | 41 | **already an alias:** ovh-app's proxy answers with a 302 redirect to `<name>.tilapia-skilift.ts.net` | attu, cloudbeaver, contextforge, coolify, coolify-mcp, dbgate, desk, devbox, docstore-api, fileflows, files, filestash, homepage, infisical, kasm, legal, legal-api, librechat, llm-probe, llm-probe-ui, metabase, n8n, neo4j, opencode, pgadmin, platform-api, platform-tools, portal-edit, portkey, spacedrive-gate, surreal, surreal-docs, surreal-intake, surrealist, temporal, tool-gateway, weaviate, weaviate-ui, workbench |
| `<name>.int.mitechconsult.com` | 23 | Keycloak sign-in in front, whether or not the app behind it is alive | attu, contextforge, databasement, devbox, edit, family-court, fileflows, files, filestash, homepage, infisical, kasm, legal, librechat, llmprobe, metabase, n8n, neo4j, opencode, portkey, progress, temporal, workbench, plus `id.int` (Keycloak itself) |
| `*.mcp` + `mcp` | wildcard | ContextForge for named routes; any other name gets the 503 page | — |
| no route | 3 | 503 default page | agentos, browser, chat |
| dead | 2 | time out | milvus, windmill (ovh-files' public IP) |

Of the 39 tailnet names those redirects lead to, **19 answer**: contextforge, coolify, coolify-mcp, devbox, files, filestash, homepage, kasm, legal, legal-api, platform-api, platform-tools, surreal, surreal-docs, surreal-intake, temporal, tool-gateway, weaviate, workbench.

**20 are dead or broken:**
- 502 from the tailnet service (nothing behind it): desk, docstore-api, infisical, librechat, llm-probe, llm-probe-ui, metabase, n8n, portal-edit, portkey, surrealist, weaviate-ui.
- No answer at all: attu, cloudbeaver, dbgate, fileflows, neo4j, opencode, pgadmin.
- Name does not exist: spacedrive-gate.

`docstore-api` returns 502 through its tailnet name, even though Docstore answers on its port.

Against Matt's naming rule (09:23):
- The 41 bare-name redirects are the `ts.` aliases he described, sitting under the root domain, which is meant for external names. → move them to `<name>.ts.mitechconsult.com` (proposed).
- Names for retired or dead systems (agentos, neo4j, weaviate, weaviate-ui, portkey, metabase, librechat, n8n, infisical, llm-probe ×3, windmill, milvus, and the dead targets above) → remove (proposed).

## ovh-app and ion-control from the inside (10:30, root with the new key, read-only)

**Firewalls.** Both hosts drop every public TCP port except 80 and 443 (iptables; ovh-app also drops 22 off the tailnet). Both **accept every public UDP port** (`-A INPUT -i <public nic> -p udp -j ACCEPT`); on ovh-app `systemd-resolved` listens on UDP/TCP 5355 (LLMNR) on all addresses. → close public UDP except 443/QUIC (proposed).

**ovh-app proxy (Traefik) routes**

| Source | What it holds | State |
|---|---|---|
| `propria-tailnet-shortnames.yaml` | the 41 bare-name redirects to `*.tilapia-skilift.ts.net` | 20 of their targets are dead (see the DNS section) |
| `propria-public-portal.yaml` | the 25 `*.int` routes, each behind oauth2-proxy (Keycloak) | **13 point at nothing:** progress (:3020), metabase (:9074), attu (ovh-files :3001), neo4j (ovh-files :7474), fileflows (ovh-files :9076), family-court (:9077 on both hosts), n8n (:5678), portkey (:8787), llmprobe (:8031), infisical (:8880), databasement (:3022), kasm (ovh-files :8443), librechat (:3080). Live: edit, homepage, workbench, legal, filestash, files, temporal, contextforge, opencode, devbox, id |
| ContextForge container labels | `mcp.mitechconsult.com` plus 19 `<name>.mcp` routes and 22 `mcp/<name>/mcp` path routes | routes still exist for dead backends: `n8n`, `superindex`, `think` (virtual servers); `/runner` goes to the tool runner |
| `logto.yaml` + Logto container | `logto.mitechconsult.com` (Cloudflare-proxied) | Logto and its own Postgres still run beside Keycloak |

**ovh-app Tailscale services**

| Name | Points at | State |
|---|---|---|
| contextforge, coolify (via `coolify-tailnet-forward` 127.0.0.1:8001), coolify-mcp, filestash, homepage, legal, legal-api, litellm, platform-api, platform-tools, workbench | ovh-app ports | answer |
| `homepage/progress` | :3020 | nothing |
| `desk` | ovh-app :6901 | **nothing there** (the devbox is on ovh-files) |
| `metabase` | :9074 | nothing (Metabase removed 2026-11-04) |
| `portal-edit` | :9077 | nothing |
| `portkey` | :8787 | nothing (Portkey replaced by LiteLLM) |

**Containers on ovh-app** (29): besides the Coolify apps listed earlier: `utm-skills-surreal-20261116`, `thinking-mcp`, `logto` + `postgres`, `coolify-tailnet-forward`. `superset` binds 8088 on all addresses (dropped by the firewall).

**ion-control**

- Runs only Coolify (`coolify`, `coolify-db`, `coolify-redis`, `coolify-sentinel`) and its proxy.
- Its proxy has a route for `coolify.mitechconsult.com` → Coolify. Public DNS sends that name to ovh-app instead, which redirects it to the tailnet. So the route on ion-control is never reached, and public 80/443 there only ever returns the 503 page.
- Coolify binds 8000 and 6001-6002 on all addresses; the firewall drops them publicly. No Tailscale serve.

## The three ways in, as they exist today

### 1. Public (DNS → proxy)

The zone `mitechconsult.com` is on Cloudflare. Only the bare domain and `logto` go through Cloudflare's proxy. Every other public name points straight at ovh-app's public IP (40.160.5.19), where Coolify's Traefik answers.

| Name | DNS | Answers | App | Proposed |
|---|---|---|---|---|
| `*.mcp.mitechconsult.com` (wildcard) | 40.160.5.19, not proxied | ContextForge (uvicorn) | exec-contextforge | keep; decide whether it should go through Cloudflare |
| `mcp.mitechconsult.com` | 40.160.5.19 | ContextForge: `/admin` 401, `/tools` 401, `/health` 200 | exec-contextforge, propria-tool-runner (`/runner`) | keep |
| `advocatio`, `cloudflare-docs`, `codex`, `context7`, `coolify`, `court`, `dev-docs`, `docstore` `.mcp` | via wildcard | ContextForge; MCP needs a bearer token (401 with OAuth metadata) | exec-contextforge | keep |
| `id.int.mitechconsult.com` | 40.160.5.19 | Keycloak | keycloak | keep |
| `workbench.int`, `files.int`, `family-court.int`, `librechat.int` | 40.160.5.19 each (no `*.int` wildcard) | Keycloak sign-in (oauth2-proxy) | — | `librechat.int` and `family-court.int`: app gone or stopped → remove name and route |
| `n8n.mitechconsult.com` | 40.160.5.19 | redirects to `n8n.tilapia-skilift.ts.net` | casebible-n8n (stopped) | remove |
| `logto.mitechconsult.com` | Cloudflare proxied | Logto | logto (service, ovh-app) | Keycloak is the one auth server (2026-11-09): ask Matt |
| `mitechconsult.com` | Cloudflare proxied | 200 | — | keep |
| `a09j5j6tu7tt2tjrlfkw0gne…`, `tvnv932wjspjd6xj8uvb2r0f…`, `logto-otj5…` | **do not resolve** | — | memsearch-mcp, propria-portal, logto fqdn in Coolify | remove the dead fqdn from Coolify |
| 12 `*.sslip.io` names | Coolify defaults | — | most apps | remove (unused default routes) |

ovh-files' own Traefik has one route label, `files.int` on openlist, but it is switched off (`traefik.enable=false`) and names the dead Authentik middleware. `files.int` is actually served by ovh-app. → remove the dead label.

### 2. Tailscale services and serve (ovh-files)

| Tailnet name | Points at | What is there now | Proposed |
|---|---|---|---|
| `svc:dawarich` | :3000 | Dawarich | keep |
| `svc:devbox` | :6901 | devbox | keep |
| `svc:kasm` | :6901 | **same as devbox** | remove (duplicate) |
| `svc:docstore-api` | :8072 | Docstore (unhealthy) | keep |
| `svc:files` | :5244 | OpenList | keep |
| `svc:temporal` | :8233 | Temporal UI | keep |
| `svc:surreal` | :8471 | surreal-analysis | keep one name |
| `svc:surreal-docs` | :8472 | **same surreal-analysis** | merge into one |
| `svc:surreal-intake` | :8473 | **same surreal-analysis** | merge into one |
| `ovh-files:8444` | :8472 | same surreal-analysis again | remove |
| `ovh-files:8445` | `172.25.0.16:5173`, **a container's internal IP** | unknown; breaks on restart | find owner, then remove or fix |
| `ovh-files:5433` (TCP) | 127.0.0.1:5475 | casebible-pg | keep |
| `svc:weaviate` | :8082 | Weaviate (**retired** for the platform) | remove with Weaviate |
| `svc:librechat` | :3080 | **nothing** (removed) | remove |
| `svc:n8n` | :5678 | **nothing** (removed) | remove |
| `svc:superindex` | :8765 | **nothing** (dead) | remove |
| `svc:llm-probe`, `svc:llm-probe-ui` | :8030, :8031 | **nothing** (stopped) | remove |
| `svc:infisical` | :8880 | **nothing** (stopped) | remove |
| `svc:family-court` | :9077 | **nothing** (stopped) | remove |
| `svc:weaviate-ui` | :8501 | **nothing** (stopped) | remove |
| `svc:surrealist` | :8095 | **nothing** listening | remove |

None of these is on Funnel: every entry is "tailnet only".

### 3. Direct ports

**ovh-files** (bound to the tailnet IP unless noted):

| Port | Container / process | Proposed |
|---|---|---|
| 22 | sshd (all addresses; not public) | keep |
| 80, 443, 8080 | coolify-proxy (all addresses; not public). Only route: Coolify's 503 page | keep proxy; see "routing on ovh-files" below |
| **3000 on all addresses** | dawarich_app | Matt 09:20: Dawarich is to be **public**, through the main proxy on ovh-app |
| 5244 | openlist | keep |
| 5432 | probata-db | keep |
| 127.0.0.1:5475 | casebible-pg (served on 5433 via Tailscale) | keep |
| 6901, 7681, 8384, 13389, 22000 | devbox (VNC, terminal, Syncthing, RDP) | keep; check whether 7681 terminal is wanted |
| 7233, 8233 | Temporal server, UI | keep |
| 8072, 8175 | Docstore API, Docstore MCP | keep (being fixed) |
| 8078 | Unity Catalog | keep |
| 8082, 50052 | Weaviate (**retired**) | remove |
| 8096 | Brain | keep |
| 8471, 8472, 8473, 8479 | **one** surreal-analysis on four ports | keep one port |
| 8476 | memsearch-mcp | keep |
| 8790 | intake-engine | keep |
| 9091, 19530 | memsearch Milvus | keep |
| 9494, 9495 | duckdb-elt | keep |
| 127.0.0.1:13992 | `reader` of the unity-casevault-message-trial (with a SurrealDB 3.3.4) | trial: ask Matt |
| **8787** | **not a container**: systemd unit `propria-remote-codex.service` (`/opt/remote-codex-mcp/server.py`, up since 2026-11-16); ContextForge gateway `propria-remote-codex` | put it under Coolify or remove |
| 4096 | systemd socket `propria-opencode-portal.socket` (not Coolify) | put it under Coolify or remove |
| 8091 | proffer-starter (host network) | merges into proffer-worker (Matt's standing ask) |
| 5252, 41893, 8444, 8445, 5433 | tailscaled (serve and its own ports) | — |

**ovh-app** (from Coolify compose; ports that answered on the tailnet): 3010/3012 portal, 3011/8010 legal-workspace, 3023 filestash preview, 4110 LiteLLM, 4444 ContextForge, 8000/9071 Platform API, 8085/8090 tool runtime, 8088 Superset, 8765 coolify-mcp, 8791 ContextForge docs, 9076 Keycloak, 9078 oauth2-proxy. `superset 8088:8088` and `legal-workspace 8010:8010` bind all addresses; the public probe shows only 80 and 443, so the firewall holds. Tailscale serve on ovh-app was not visible.

**ion-control**: 22, 80, 443, 6001, 8000 (Coolify dashboard and its realtime port).

**ovh-trial-app**: 13000, 18880, 18881 (unity-catalog-message-trial UI and API). **ovh-trial-data**: 5433.

## MCP (ContextForge on ovh-app)

24 gateways, 21 virtual servers.

| Gateway | Target | State | Proposed |
|---|---|---|---|
| `family-court` | ovh-files:9077 | **unreachable** (app stopped) | remove |
| `n8n` | ovh-files:5678 | **unreachable** (removed) | remove |
| `mem` | ovh-files:8471/mcp | **unreachable** (SurrealDB has no /mcp there) | remove |
| `propria-remote-codex` | ovh-files:8787 (host process, not Coolify) | reachable | see 8787 above |
| `advocatio` | `http://legal-api:8010` (Docker name) | reachable | keep |
| `docs` | `surreal-docs.tilapia-skilift.ts.net/mcp` | reachable | follows the surreal name merge |
| 6 external gateways disabled (Parallel, Audioscrape, Vercel, 2× Cloudflare, GitHub) | — | disabled | remove or keep disabled: Matt |
| the other 12 | — | reachable | keep |

Virtual servers for dead apps: `superindex`, `n8n`, `family-court-console`. → remove.

## Coolify records for things that are gone or dead

| Record | Server | State | Proposed |
|---|---|---|---|
| superindex | ovh-files | exited (dead, never deploy) | delete the record |
| casebible-n8n | ovh-files | exited (removed with Matt's "sure") | delete the record |
| librechat, librechat-mongo | ovh-files | exited (removed with Matt's "sure") | delete the records; Mongo data folder stays until Matt says |
| surreal-intake-backup | ovh-files | exited (Matt: "Get rid of it") | delete the record; **the daily Intake backup to B2 no longer runs** |
| llm-probe, llm-probe-ui, infisical, family-court-console, parser-activity-runtime | ovh-files | exited | Matt |
| weaviate-ui | ovh-files | exited | delete with Weaviate |
| workbench | ovh-app | exited (the Platform API serves the Workbench on 9071) | delete the record |
| unity-real-message-trial | ovh-trial-app | exited | Matt |
| leftover containers: `kc-jar-verify` (created, never run), `sandbox-certs` | ovh-files | — | remove |

## Not finished

- Firewall on ovh-files (sudo, 09:23): no ufw; iptables INPUT policy ACCEPT, with one rule dropping port 22 from outside the tailnet. The proxy (80/443/8080) and Dawarich (3000) bind all addresses yet do not answer publicly, so something upstream (likely OVH's network firewall) blocks them. ovh-app and ion-control: see their section.
- ovh-files `/root/.ssh/authorized_keys` was also rewritten 2026-11-21 15:36; it holds only Coolify's pre-deploy guard key (forced command).
- Trial hosts: not audited (dead, Matt 09:22).
- The 145 offline `codex-*` tailnet machines: listed, not removed.
