
Twin check (docs/planning/2026-11-04-mcp-catalog-cleanup-proposal.html): HTML is an earlier visual summary of the same proposal (about 8 KB of text vs 24 KB in the .md). It carries only the proposal options (status "proposal only, nothing changed"); it does NOT contain the owner decisions (D1c, D7 "tools", D9, 09:20 "stop asking", approved plan 11:07) found in .md sections 6-8. Differs materially: yes, it is a stale subset; nothing extra extracted.

### docs/planning/2026-11-09-keycloak-replaces-authentik.md (2026-11-09; status note 2026-11-12)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-09 08:56-09:05 | owner | "Then replace it … Or Keycloak. Fine. Replace it with something that works. Make it work." and "include Muse AI by Meta" | auth, keycloak, muse | y (Authentik; Keycloak itself later superseded by Logto per brief) |
| 2 | 5 | 2026-11-12 | owner | "(g) done 2026-11-12 (owner 'kill authentik': backed up to B2, unrouted, stopped); deleting the stopped Coolify app and its volumes waits on Matt." | auth, authentik-removal | y (Authentik) |
| 3 | 9 | 2026-11-09 | agent | "the authorization server must accept anonymous dynamic registration (DCR) or Client ID Metadata Documents (CIMD)." Clients that must sign in: claude.ai, ChatGPT, Meta Muse, Claude Code, Codex | mcp-oauth, requirement | y (Keycloak era) |
| 4 | 13 | 2026-11-21 | agent | Amendment: CIMD disabled in deployed Keycloak 26.8.2 (strict parser rejects token_endpoint_auth_methods_supported); anonymous DCR remains the selected cross-client path | mcp-oauth | y (Keycloak) |
| 5 | 17-18 | 2026-11-09 | agent | "Registration only creates a client record; a token still requires the owner's Keycloak login, and ContextForge still validates every token. Cap: the Max Clients policy." Keycloak sub is a UUID, admin rights re-granted per app | mcp-oauth, security | y (Keycloak) |
| 6 | 20-30 | 2026-11-09 | agent (defaults "owner can veto any") | Host `https://id.int.mitechconsult.com`; realm `propria`; users Matt (`msalem85`), service accounts `propria-automation`, `devbox`; one audience `https://mcp.mitechconsult.com`; oauth2-proxy v7.15.6 forward-auth replaces authentik-forwardauth on ~24 public routes; overlap "Stated exception to 'no parallel stacks'." | auth, contract | y (Keycloak/Authentik) |
| 7 | 32-40 | 2026-11-09 | agent | Sequence (a)-(g): deploy Keycloak; repoint 16 ContextForge servers; path routers `https://mcp.mitechconsult.com/<name>/mcp` (tool-runner loses /oauth/*, keeps /runner; per-host `<name>.mcp` routers kept 7 days); oauth2-proxy; OIDC apps re-pointed (Coolify, LiteLLM, Temporal UI, Dawarich, OpenList, Workbench API); clients; Authentik removed | auth, mcp-routes | y |
| 8 | 43 | 2026-11-09 | agent | Receipts in `docs/receipts/keycloak/` | receipts | y |

### docs/planning/2026-11-09-mcp-one-url-authentik-only.md (2026-11-09)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-09 08:46-08:51 | owner | "almost all of the MCP servers served by ContextForge are broken … OAuth doesn't dynamically discover … VIP servers not accessible" | mcp, oauth, vip | n |
| 2 | 3 | 2026-11-09 | owner | "they're all supposed to have normalized URLs that match `https://mcp.mitechconsult.com/docstore/mcp`" | mcp-routes | n |
| 3 | 3 | 2026-11-09 | owner | "Authentik is supposed to be the authentication server … I don't even know why we have a 3rd authentication gateway" | auth, third-gateway | y (Authentik) |
| 4 | 3 | 2026-11-09 | owner | "pull the newest specifications for MCP, apps, plugins for Claude, ChatGPT and Codex." | process | n |
| 5 | 10-11 | 2026-11-09 | agent | Live sweep: transport correct on all 16 hosts; sign-in broken for every dynamic client; path form served by propria-tool-runner "the third gateway" | status | y |
| 6 | 16 | 2026-11-09 | agent | "MCP authorization 2026-07-28: client registration order is pre-registered client → CIMD → DCR (deprecated) → ask the user." | mcp-spec | n |
| 7 | 28-33 | 2026-11-09 | agent (proposal A default; superseded by Keycloak plan) | One URL `https://mcp.mitechconsult.com/<name>/mcp` via Traefik labels on the ContextForge container; pre-registered `propria-gateway`; remove tool-runner OAuth (`oauth_bridge.py`, `native_oauth.py`, `native-docstore-discovery`), keep `/runner` | mcp-routes | y (Authentik part) |
| 8 | 35 | 2026-11-09 | agent | Verify live: every name anonymous 401 + metadata; tools/list with bearer = expected count; one real OAuth sign-in each from Claude Code and Codex | acceptance | n |
| 9 | 37 | 2026-11-09 | agent | Known risk: metadata `resource` = `/servers/<uuid>/mcp` vs path URL; fallback per-server `oauth_config.resource` | mcp-oauth | n |
| 10 | 39 | 2026-11-09 | agent | Proposal B (keep tool-runner shim): "Not recommended." | alternative | y |

### docs/planning/2026-11-12-repo-cleanup-proposal.md (2026-11-12)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-12 11:19 | owner-approved (per doc) | "Status: approved and in progress (Matt, 2026-11-12 11:19)." | repo-cleanup | n |
| 2 | 8 | 2026-11-12 | owner | "Tiers 0–3 approved at their defaults." | repo-cleanup | n |
| 3 | 9 | 2026-11-12 | owner | "4c: drop the Go `vendor/` folder." (done 890c06954, 50643b27d) | go-vendor | n |
| 4 | 12 | 2026-11-12 | owner | "4a: flatten the paths. To be done with Matt when he is back from work, not before." | path-layout | n |
| 5 | 13 | 2026-11-12 | owner | "4b stays at its default: forks remain in the tree." | forks | n |
| 6 | 14 | 2026-11-12 | owner | "The root `deploy/` folder stays where it is. The Coolify apps dragonfly, dwarich and superset build from it ... It moves with the 4a flatten." | deploy | n |
| 7 | 15 | 2026-11-12 | owner | "Weaviate deploy files stay. `data-weaviate-native-v1` is still running in Coolify." | deploy | y (Weaviate) |
| 8 | 16-18 | 2026-11-12 | owner | "3b is held for the flatten session. `deploy/docker/family-court-console/src` is the committed deployment mirror of the plugin `.../family-court-toolkit`, per its README. `modules/FL-MCP` is a different product, the Vite/Tauri workbench." Options: leave, or `modules/family-court-console/` | deploy, family-court | n |
| 9 | 19-20 | 2026-11-12 | owner | "3a done (a1090aec3): data-neo4j.yaml, the Graphiti MCP image build and the Agno agent-ui Dockerfile moved to deploy/_retired/." Still to rule on: deploy/compose.yaml, gateway.yaml, sandbox.yaml | deploy, retired | y (Neo4j, Agno) |
| 10 | 37-49 | 2026-11-12 | agent | Defects found: committed node_modules; handoff folders mostly run output (probata/docs/handoffs 1,517 files, 156 md); duplicate benchbook PDFs; large data committed as docs; 34 AGENTS.md and 30 AGENT_MEMORY.md, root AGENTS.md 58 KB; to-do/log files in several places; deploy files describe retired stores; root clutter; deep path nesting (750 files + 39 CI lines reference modules/Probata/probata) | findings | y (Weaviate, Neo4j, Agno) |
| 11 | 42 | 2026-11-12 | agent | "The rule says `Consignatio/docs/LOG.md` and `URGENT-TODO.md`." | todo-log | n |
| 12 | 59-60 | 2026-11-12 | agent (approved default) | Tier 0: untrack node_modules, add `**/node_modules/` to .gitignore; keep one copy of duplicated benchbook PDFs | cleanup | n |
| 13 | 72 | 2026-11-12 | agent (approved default) | "End state: the root holds only AGENTS.md, README.md, SYSTEM-BOUNDARIES.md, SURFACE-DESIGN-CONTRACT.md, dot-config, design-contract/, docs/, modules/, scripts/ and .github/." | repo-layout | n |
| 14 | 71 | 2026-11-12 | agent | Ignored root files: "record it in the `si` catalog, copy it to B2 ... with checksum verification, then remove the local copy. Count and size get stated before anything moves." | b2, move | y (si catalog = Superindex) |
| 15 | 76-81 | 2026-11-12 | agent (approved default) | 2a option A: run output (json/png/log/txt/py/gz) to B2 under one prefix with manifest; 2b one layout per module `docs/decisions/`, `docs/receipts/`, `docs/planning/`, `docs/handoffs/` (markdown only), `docs/reference/`; 2c one to-do list and one log (`URGENT-TODO.md`, `COMPLETED-TODO.md`, `LOG.md`) | doc-layout | n |
| 16 | 83-85 | 2026-11-12 | agent | "The root AGENTS.md keeps routing, commands and live rules. Dated decision history moves to docs/decisions/ with a one-line pointer back." | agents-md | n |
| 17 | 88-89 | 2026-11-12 | agent | "Move the deploy files of stopped Weaviate, Neo4j and Agno apps into deploy/_retired/. Deploy files of running apps stay where they are." | deploy | y |
| 18 | 99 | 2026-11-12 | agent | "keep them in the tree, as ruled on 2026-09-26" (forks and donor code) | forks | n |
| 19 | 111-114 | 2026-11-12 | agent | "Each move is one commit with explicit-path staging. Paths that other sessions have changed in the working tree are left alone. Anything leaving git goes to B2 and the catalog first." | process | n |
| 20 | 116-124 | 2026-11-12 | agent | "Added by Claude, not stated by Matt": tier split/order, root end-state list, 2b doc layout, root docs/ for to-do/log, "media-tools", `docs/runs/`, defaults on 2a/3b/4a/4b/4c | agent-additions | n |

### docs/planning/2026-11-12-docs-move-map.csv (2026-11-12)

Machine-generated move map (621 rows; columns path, kind, proposed_path, reason, confidence, superseded_by; header byline "Claude Code · Sonnet · 2026-11-12"). Kinds: review 116, receipt 115, run-output 115, planning 88, decision 74, handoff 66, reference 45, index 2; confidence high 399 / low 222; only 2 rows carry a superseded_by value. No decisions beyond classification. Classified as artifact, no requirements. One sample contract row: `modules/Probata/probata/docs/adr/0020-multi-domain-knowledge-engine.md` ... superseded_by "superseded by ADR-0053 (2026-08-13): five lanes (platform · legal · personal_history ·" (line 2 of data; agent-classified).

### docs/planning/2026-11-13-server-cleanup-inventory.md (2026-11-13)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3 | 2026-11-13 | agent | "Nothing was changed by this inventory; actions wait for Matt's decisions." Correction: `proffer-worker`'s `http://surreal-case:8000` still works because `surreal-analysis` carries the Docker alias `surreal-case` | status | n |
| 2 | 5 | 2026-11-13 | agent | Hosts: ovh-files 100.91.190.107, ovh-app 100.72.169.40; also ovh-trial-data, ovh-trial-app, ion-control | infra, hosts | n |
| 3 | 8 | 2026-11-13 | agent | `unity-casevault-message-trial` is a Coolify service (SurrealDB v3.3.4, `--unauthenticated memory`), not an orphan; only truly non-Coolify container `coolify-tailnet-forward` (socat 127.0.0.1:8001 -> 8000) | infra | n |
| 4 | 9 | 2026-11-13 | agent | Disk: ovh-files `/mnt/data` 72% (348G used); `/data/probata/volumes` 215G: memsearch-milvus 72G, casebible-pg18 55G, surreal-analysis 35G, devbox 25G, proffer 24G | infra, disk | n |
| 5 | 11 | 2026-11-13 | agent | "Retired products still running": superindex (+worker), data-weaviate-native-v1, weaviate-ui; PORTKEY_* env in librechat/workbench; AUTHENTIK_* env in legal-workspace | cleanup | y (Superindex, Weaviate, Portkey, Authentik) |
| 6 | 12 | 2026-11-13 | agent | Dependency bug: proffer-worker env `ANALYSIS_SURREAL_URL=http://surreal-case:8000` plus SURREAL_CASE_* creds | config | n |
| 7 | 13 | 2026-11-13 | agent | Coolify apps that cannot rebuild: `workbench` (compose only at `deploy/_retired/workbench.yaml`), `family-court-console` (no compose in git); `parser-activity-runtime` exited (1) | infra | n |
| 8 | 21-23 | 2026-11-13 | agent (proposed action awaiting owner) | workbench: "Owner decision: delete app (retired compose) or repoint"; family-court-console: "Delete app (parked, per owner rule)"; parser-activity-runtime: owner decision delete or read logs | open-decision | n |
| 9 | 24-26 | 2026-11-13 | agent | superindex app: "Retired 2026-11-11 ... Stop, then delete app after dependents are cleared"; Weaviate "retired. Stop then delete" | cleanup | y (Superindex, Weaviate) |
| 10 | 27 | 2026-11-13 | agent | librechat PORTKEY_* env: "Owner decision: remove PORTKEY env / repoint to LiteLLM" | open-decision | y (Portkey) |
| 11 | 29 | 2026-11-13 | agent | proffer-starter: `PLATFORM_DEV_AUTH_BYPASS` IS SET; "Dev mode removed 2026-10-31"; owner decision to delete env var | security, open-decision | n |
| 12 | 31 | 2026-11-13 | agent | legal-workspace: "Owner said legal workdesk store is known broken, ignore; AUTHENTIK env is cleanup only" | cleanup | y (Authentik) |
| 13 | 33 | 2026-11-13 | agent | casebible-pg 55.2G: "do not touch without confirming `si` already archived (`b2:salem-data/server-archives/casebible-pg-si` exists)" | open-decision, b2 | y (si schema) |
| 14 | 35-39 | 2026-11-13 | agent | trial services (unity-casevault/real/catalog-message-trial, crewai-semantica-trial, propria-filestash-preview): owner decisions to delete | open-decision | n |
| 15 | 44-45 | 2026-11-13 | agent | "Leave" list of healthy apps (surreal-analysis v4.0.1, surreal-intake-backup now backs up surreal-analysis, unity-catalog, propria-docstore, tool-gateway etc.) | inventory | n |
| 16 | 58 | 2026-11-13 | agent | B2 prefixes: `cleanup-archive/...`, `server-archives/{authentik-final-20261112T155213Z, casebible-pg-si, ovh-app, ovh-files}`, `server-staging/ovh-files/...`, `superindex/{_backup/20261109,_migration}` | b2, path-layout | y (authentik, superindex archives) |
| 17 | 62-93 | 2026-11-13 | agent (proposals) | Table C proposed actions: move dated run output/quarantine to B2 verified then remove; "Owner rule: quarantine/to_be_deleted off servers"; `source-objects` 12.78G "Possibly live originals; 'servers hold nothing'"; devbox home 25.6G owner decision | disk, b2, rules | n |
| 18 | 69 | 2026-11-13 | agent (cites owner rule) | "Owner rule: quarantine/to_be_deleted off servers" | rule | n |
| 19 | 110 | 2026-11-13 | agent | "'yes' means a matching prefix exists, not that the content was compared. Dated source-to-destination sizes still need a dry run before any move." | verification | n |

### docs/planning/DRAGONFLY-CONCURRENCY-ASSESSMENT-20261021.md (2026-10-21)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-5 | 2026-10-21 | agent (owner requested subagent) | "read-only inspection and proposal ... No database installation, service change, restart, data write or mutation test occurred." | status | n |
| 2 | 9-11 | 2026-10-21 | agent | "It is not necessary to install Redis or another cache to repair Memsearch's health-file bug." Dragonfly v1.30.0 on ovh-files serves Infisical; maxmemory 512 MiB | dragonfly | n |
| 3 | 24-27 | 2026-10-21 | agent | "Memory headroom does not establish that sharing the instance is appropriate ... Separate logical database numbers do not isolate those policies." | dragonfly, requirement | n |
| 4 | 31-34 | 2026-10-21 | agent | Memsearch health JSON repaired by tolerant reading + atomic replacement; concurrent read/merge/replace can still lose a diagnostic baseline update; "use local process serialization if exact baseline updates are required." | memsearch | n |
| 5 | 36-42 | 2026-10-21 | agent | MCP gateway keeps SESSIONS/LOGIN_STATES (app.py) and RESULTS/SUBMISSIONS (domains.py) in process memory; "Authoritative execution receipts and durable job ownership remain in the existing PostgreSQL/Temporal contracts. A cache miss or restart must not authorize duplicate writes or erase the only record of a completed operation." | state, durability | n |
| 6 | 46-58 | 2026-10-21 | agent (plan) | Keep Infisical Dragonfly dedicated; do not change eviction policy; if shared cache needed deploy one separately bounded Dragonfly with namespaces, TTLs and service credentials; "Keep existing Go/Temporal orchestration; add no general queue framework." Acceptance: two-worker access, identity separation, expiry, duplicate requests, worker failure, cache unavailability | dragonfly, acceptance | n |

### docs/planning/VIP-EXPOSURE-PROPOSAL-20261021.md (2026-10-21)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 3-6 | 2026-10-21 | agent | "Status: proposal only. ... No tool exposure, backend capability, write access or database installation changes are authorized by this document." | status | n |
| 2 | 12-16 | 2026-10-21 | agent | Baseline: Docstore 59 native ops, 64 current upfront tools, 22 proposed; Search 19 native, 24 current, 15 proposed | vip, contract | n |
| 3 | 27-32 | 2026-10-21 | agent (proposal) | Docstore 13 direct tools: docstore-search, -get, -compact, -memory-recall, -memory-remember, -handoff-write, -related-updates, -flags, -set-flags, -adr, -graph, -reconcile-query, -source-read | vip, docstore | n |
| 4 | 36-43 | 2026-10-21 | agent (proposal) | Six dispatchers: Sources and revisions; Indexing; Runs; Advanced graph; Reconciliation; Administration; plus `docstore-capabilities`, `docstore-query`, `resource` | vip, docstore | n |
| 5 | 56-66 | 2026-10-21 | agent (proposal) | Search 15 upfront: 4 Memsearch, 3 Superindex lanes (chunks, filesystem, images), Docstore search/get, Context7 x2, one docs-provider dispatcher, `discover`, `inspect`, `resource` | vip, search | y (Superindex lanes) |
| 6 | 73-77 | 2026-10-21 | agent | "Do not place every hidden schema inside one giant union and claim a prompt-size reduction." | vip, requirement | n |
| 7 | 85-89 | 2026-10-21 | agent | "The default must work with a static initial tool list through the focused dispatchers. Do not assume a returned schema automatically becomes a client-callable tool. Version catalog metadata so cached schemas can be refreshed" | vip, requirement | n |
| 8 | 94-112 | 2026-10-21 | agent | Delivery/acceptance: generate full native-name mapping asserting no missing operations; alternate balanced view on existing backend, keep full view; test journeys in ChatGPT, Claude, Codex; "No new gateway confirmations or blanket read-only rules."; make balanced view default only after journeys pass; "keep the human runner showing every tool" | vip, acceptance | n |
| 9 | 114 | 2026-10-21 | agent | "No Family Court exposure change is proposed here." | family-court | n |
| 10 | 132-136 | 2026-10-21 | agent | Provisional allocation: local file writes use local atomic serialization; durable ownership uses Temporal/database contracts; shared cache for short-lived caches, rate limits, leases only; "The exposure layout itself does not require a new database." | state | n |

Note: the proposal text records "The owner requested discussion and a plan on 21 October."

### docs/planning/vip-exposure-proposal-20261021.json and vip-exposure-inventory-20261021.json

See Artifacts section (proposal JSON read below; inventory is bulk).

### docs/planning/portkey-cloud-migration-20261026.md (2026-10-26; update 2026-10-27)

Whole file concerns Portkey Cloud migration (Portkey dead per brief). Rows:

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | whole file | 2026-10-26 | agent | "Portkey Cloud migration — prepared, NOT deployed"; Portkey OSS gateway portkeyai/gateway:1.15.2 at http://100.72.169.40:8787/v1; LibreChat depends on it | portkey | y (Portkey) |
| 2 | 6 | 2026-10-26 | owner (per doc "The owner supplied a workspace service key ... separately from a workspace user key") | "Do not copy either value into Git or logs." | secrets | y (Portkey) |
| 3 | 13, 18 | 2026-10-26 | owner (per doc "owner glm-5.1 ban", "owner-banned `glm-5.1`") | "Never reintroduce owner-banned `glm-5.1` or previously rejected GLM/Cloudflare choices." | model-ban | n (applies beyond Portkey) |
| 4 | 18 | 2026-10-26 | agent | "`OPENAI_API_KEY` remains reserved. The OpenRouter key and the fourth Gemini key are pending owner rotation; do not import unverified/revoked credentials." | secrets, models | n |
| 5 | 19 | 2026-10-26 | agent | "For existing Graphiti vectors the index is 4096-dimensional: no fallback to an incompatible embedding dimension." Tracked lanes: chat.json, classify.json, embed.json, embed-general.json, rerank.json | embeddings | y (Graphiti/Portkey) |
| 6 | 20 | 2026-10-26 | agent | "Verify the plan's data-handling and logging/redaction options before sending real custody-case evidence or private documents; use synthetic smoke-test prompts." | privacy | y (Portkey) |
| 7 | 31 | 2026-10-26 | agent | "A `finished` deployment alone is not a user-level pass." | acceptance | n |
| 8 | 33 | 2026-10-26 | agent | "do not create new proxies/sidecars to make the migration happen." | portkey | y |

