# MCP catalog cleanup: proposal for sign-off

> _Byline: Claude Code · Opus 5.5 · 2026-11-04_
> Status: **proposal, nothing changed yet.** ContextForge, `modules/tool-runner/domain_registry.json` and tool docstrings change only after the owner signs off below.
> Evidence: live ContextForge `GET /servers` and `GET /tools` (21 servers, 208 tools), read 2026-11-04 07:55 EST with `CF_MCP_CLIENT_TOKEN`; source files named inline.
> Authority: owner decision 2026-10-21 (Docstore flag `docstore_flag:1b388c83…`, "Focused hosted plugins, progressive VIP discovery"): the large `propria` connection is a temporary fallback, not the target; the target is small, focused, separately selectable connections. Owner 2026-11-04: "136 tools is too fucking much"; "The docstore endpoint needs to exist. and work."

## Answer first

- **`propria` can go with almost no tool loss.** 135 of its 136 tools already live in a smaller server. Only `propria-runner-open-runner` has no other home.
- **What actually depends on `propria`** is the tool-runner hub: `https://mcp.mitechconsult.com/mcp` pings it and uses it as its OAuth resource (`domain_registry.json` → `auth_server_id`, `domains.py:36`), plus the `MCP_URL` fallback (`app.py:36`, `compose.yaml:16`). The human runner's execute path does not (it routes by `_domain` → `target(domain)`, `app.py:354-358`). The hub needs a new backing server before `propria` is deleted (decision D1).
- **`/docstore/mcp` stays and works.** Server `87cc9de6` is untouched by this proposal. Verified 2026-11-04 08:00 EST: a `docstore-search` call through the `propria-docstore` plugin, whose `.mcp.json` points at `https://mcp.mitechconsult.com/docstore/mcp`, returned 6 results.
- **`propria-docstore` (`aca1b85d`) is an exact duplicate** of `docstore`: the same 5 tool IDs. No local client config points at it. Retire it.
- **Five more duplicates** turned up (table in section 2).
- **Tool defects at the source:** coolify `list_servers` returns full records; write tools in coolify, advocatio and remote-codex carry no `readOnlyHint`/`destructiveHint`; family-court descriptions start with `action:` or name internal files; one description has broken characters; several names stutter (`atomic-tools-atomic-tools`, `propria-remote-codex-codex-health`).

## 1. Decisions needed

Each has a default (marked ★). Reply with the letters you want, e.g. "D1a D2a D3a …", or "all defaults".

| # | Decision | Options |
|---|---|---|
| D1 | What backs the hub `/mcp` once `propria` is gone | **★a** new small ContextForge server `hub` holding only `open-runner`; point `auth_server_id`, `MCP_URL` and compose at it · b drop `/mcp`; clients pick a domain address · c keep `propria` but empty it to `open-runner` only (same ID, no client re-auth) |
| D2 | `propria-docstore` (`aca1b85d`) | **★a** delete; `docstore` (`87cc9de6`, `/docstore/mcp`) is the one Docstore server · b keep as an alias |
| D3 | `admin` and `coolify-write` hold the identical 43 tools | **★a** keep one ContextForge server (`coolify-write` → renamed `coolify`); registry `admin` and `coolify` both point at it; delete the `admin` server · b keep both |
| D4 | `search` mixes case/memory search with developer documentation | **★a** `search` = memsearch 4 + Docstore search/get 2 + Superindex 3 (9 tools); the 10 developer-doc tools leave `search` for `dev-docs` · b leave as is |
| D5 | `storage` (28 SurrealDB tools, read and write) vs `surrealdb` (10 of the same) | **★a** one server `surrealdb` with all 28; `/storage` becomes an alias of it; fix the false "file-store" wording · b keep two, rename `storage` to `surrealdb-write` and `surrealdb` to `surrealdb-read` and drop `mem-run`/`docs-run`/`mem-query`/`docs-query` from the read one (they write) |
| D6 | `platform` (44 tools, 31 of them family-court, hidden by a runner filter) | **★a** retire `platform`: advocatio claims 5 → `advocatio` (all 10 together); `atomic-tools` → `processing`; llm-probes 2 → `admin`; family-court stays only in `court` · b keep `platform` as the case workdesk (advocatio claims + llm-probes), remove the 31 family-court tools |
| D7 | `atomic` and `processing` are two registry entries for one server (`85016c52`) | **★a** `processing` is the name; `/atomic/mcp` stays as an alias; rename the ContextForge server `atomic-tools` → `processing` · b keep both names as equals |
| D8 | Gateway slugs that make bad tool names (tool name = slug + original name) | **★a** rename slugs in one batch with every client allowlist: `coolify-write`→`coolify`, `propria-remote-codex`→`codex`, `atomic-tools`→`processing`, `docs`→`surreal-docs`, `mem`→`surreal-case` · b leave slugs; fix only via ContextForge custom names · c no renames |
| D9 | 10 tools attached to no server | **★a** attach to `dev-docs`: agno-docs 3, context-awesome 2, hugging-face 4, remote-mcp 1 · b remove those gateways from ContextForge |
| D10 | The single-library doc servers (`context7`, `cloudflare-docs`, `n8n-docs`, `glide-data-grid`), all inside `dev-docs` | **★a** keep them (small, focused; nothing breaks) · b delete them; `dev-docs` is the one docs connection |
| D11 | `admin.managed_applications` in the registry: a hand-typed list of 53 app names, including `retired-*` and `trial-*` | **★a** remove it; discovery calls the live Coolify list · b generate it from Coolify at deploy |

D8 is the only one that breaks existing clients: renamed tools invalidate saved permission allowlists (`mcp__…coolify-write-list-servers`) in Claude Code, Codex and claude.ai connectors. Every other change is additive or removes a duplicate path.

## 2. Duplicates found

| Servers | Relationship | Proposal |
|---|---|---|
| `docstore` (`87cc9de6`) = `propria-docstore` (`aca1b85d`) | identical 5 tool IDs | D2: delete `propria-docstore` |
| `admin` (`84e9d0ed`) = `coolify-write` (`e0bc95b5`) | identical 43 tool IDs | D3 |
| registry `atomic` and `processing` | same `server_id` `85016c52` | D7 |
| `storage` (`6410561e`) ⊃ `surrealdb` (`b67cbe99`) | 28 ⊃ 10, same gateways | D5 |
| `search` ⊃ `memsearch`, `dev-docs`, `context7`, `cloudflare-docs`, `n8n-docs`, `glide-data-grid` | subsets | D4, D10 |
| `platform` ⊃ `family-court-console`, `advocatio`, `atomic-tools` | subsets | D6 |
| `propria` ⊃ 10 servers | 135/136 already elsewhere | section 3 |

Dangling client pointer (not a ContextForge server any more): `servers/a14b17330a3d432e8eb1a87369b8af8c/mcp` in `~/.claude.json` and `~/.codex/config.toml`. Remove both entries when D-changes are applied.

`dev-docs` says it includes agno-docs; it does not (agno-docs is one of the 10 unattached tools, D9).

## 3. `propria` (136 tools) → home

| Tools | Count | Already also in | Home after cleanup |
|---|---|---|---|
| `n8n-*` | 54 | `n8n` | `n8n` |
| `coolify-write-*` | 43 | `admin`, `coolify-write` | `coolify` (D3, D8) |
| `advocatio-*` file tools (metadata, scrub, OCR, Office→PDF, image order) | 5 | `advocatio`, `platform` | `advocatio` |
| `advocatio-*` claim tools (`create-case-claim`, `case-claims`, `case-claim-gaps`, `plan-claim-followup`, `open-probata-legal-response`) | 5 | `platform` | `advocatio` (D6) |
| `propria-remote-codex-codex-*` | 6 | `remote-codex` | `codex` (D8 names: `codex-health`, `codex-start` …) |
| `docstore-*` (capabilities, query, health, search, get) | 5 | `docstore`, `propria-docstore` | `docstore`; search/get also in `search` |
| `docs-*` read (info, list, query, run, select) | 5 | `storage`, `surrealdb` | `surrealdb` (D5) |
| `mem-*` read (info, list, query, run, select) | 5 | `storage`, `surrealdb` | `surrealdb` (D5) |
| `memsearch-*` | 4 | `memsearch`, `search` | `memsearch`, `search` |
| `llm-probes-tracked-models`, `llm-probes-results-summary` | 2 | `platform` | `admin` (D6) |
| `atomic-tools-atomic-tools` | 1 | `atomic-tools`, `platform` | `processing` (D7) |
| `propria-runner-open-runner` | 1 | **none** | `hub` (D1a) |

**No home today:** `propria-runner-open-runner` only. **Unattached anywhere:** the 10 tools in D9.

## 4. Per-domain audit

"Ours" = docstring in a Propria-owned repo, fixed at the source. "Upstream" = third-party server; we change grouping and ContextForge display names only.

### coolify / admin (ours: `E:/AI_Workspace/plugins/plugins/coolify-write/scripts/server.py`)

| Item | Current | Proposed |
|---|---|---|
| `list_servers` (server.py:344) | Docstring promises "summary (uuid, name, ip, is_reachable)"; body returns raw `GET /servers` (~77 KB for 5 servers on 2026-11-04, overflows client tool-output limits) | Add `"server": ("uuid","name","ip","is_reachable","description")` to `_SUMMARY_FIELDS` (server.py:374) and a `full: bool = False` flag, matching the 2026-09-28 fix to the other four list tools. `get_infrastructure_overview` already projects servers correctly (server.py:332); `get_server` stays full by design. |
| Write tools (`create_*`, `delete_*`, `deploy_*`, `start/stop/restart_*`, `update_*`, `upsert_*`, `set_service_image`, `coolify_api`) | No annotations; clients cannot tell reads from writes | `readOnlyHint: false`; `destructiveHint: true` on `delete_*`, `stop_*`, `coolify_api` |
| Docstrings | Up to 2,073 characters, carrying dated change notes ("Added 2026-09-28 (Claude Code · Opus 5)", "Pre-deploy guard (2026-10-02)") that ship to every client | Keep first line + inputs/outputs/effects/when-to-pick (repo docstring rule); move change history into code comments |
| Names | `coolify-write-list-servers` reads as a write | Slug `coolify` → `coolify-list-servers` (D8) |
| Grouping | Two servers, two addresses, same 43 tools | D3 |

### docstore (ours: hosted Docstore ctl) — **endpoint kept**

| Item | Current | Proposed |
|---|---|---|
| Address | `/docstore/mcp` → `87cc9de6`, working | unchanged |
| `docstore-search` (original `coco_docstore_search`) | "Primary documentation search: CocoIndex/NIM vectors searched in SurrealDB; compact uses bounded DuckDB presentation." Says how, not when. | "Search Propria project documentation, decisions, ADRs and handoffs. Start here for any documentation question." Implementation detail moves below the first line. |
| `docstore-query` | "Invoke a discovered operation." | "Run one Docstore operation found with `docstore-capabilities` (58 operations: decisions, handoffs, indexing, memory, verification). Read mode refuses writes." |
| Duplicate server | `propria-docstore` | D2 |

### court (family-court, ours: family-court-toolkit plugin)

| Tool | Defect | Proposed |
|---|---|---|
| `case-eval`, `case-evidence-log`, `case-memo`, `case-status` | Description opens with `action: "put" …`; no purpose sentence | Lead with the purpose, e.g. "Save or list evaluations and reports for the case." then the `action` values |
| `case-timeline` | Broken characters (`âˆª` for ∪): encoding fault in the source string | Re-save as UTF-8; write "plus" instead of ∪ |
| `court-language-review` | Opens "Owner-requested tool 2:" | Drop the prefix |
| `case-summary` | "Returns the same shape as core.ts's case_facts tool" names an internal file | Describe the fields instead |
| `case-reference` | Description says "Read …" but `readOnlyHint: false` | Confirm it only reads; set `readOnlyHint: true`, or split read from write |
| `calculate-planning-date` | Opens "Calculate using explicit days…": never says what it calculates | "Calculate a planning date from a start date and a day count or a named deadline rule. Not legal advice." |
| `case-put` | Name says nothing about what is saved | `case-save-record` (needs D8-style allowlist update) |

### advocatio (ours: `modules/Legal-desktop`)

| Item | Current | Proposed |
|---|---|---|
| Annotations | None on all 10, including reads (`case-claims`, `case-claim-gaps`, `read-file-metadata`) | `readOnlyHint: true` on reads; `false` on `create-case-claim`, `plan-claim-followup`, `scrub-pdf-metadata`, `convert-…`, `open-probata-legal-response` |
| `case-claims` | "Read the same saved claims … as the workdesk." | "List the case's saved claims with their legal responses and Probata source pointers." |
| `open-probata-legal-response` | "Open" hides whether it writes | Rename after checking the code: `create-legal-response` if it saves a record |
| Grouping | File tools in `advocatio`; claim tools only in `platform` | All 10 in `advocatio` (D6) |

### codex (ours: remote-codex bridge)

| Item | Current | Proposed |
|---|---|---|
| Names | `propria-remote-codex-codex-start` (codex twice) | `codex-start` etc. (D8) |
| Annotations | None; `codex-start`/`codex-resume` say "read-only by default" in prose only | `readOnlyHint: true` on health/status/result/recent; `false` on start/resume |

### processing / atomic (ours: tool gateway)

| Item | Current | Proposed |
|---|---|---|
| Name | `atomic-tools-atomic-tools` | `processing-atomic-tools` (D7, D8) |
| Annotations | none on a tool that can run writes | `readOnlyHint: false` |
| Registry | two domains, one server | D7 |

### surrealdb / storage (upstream: SurrealDB's own MCP)

| Item | Current | Proposed |
|---|---|---|
| Names | `docs-run`, `mem-select`: nothing says SurrealDB or which instance | `surreal-docs-*` (instance `surreal-docs`), `surreal-case-*` (instance `surreal-case`) (D8) |
| `storage` description | "Native database and file-store operations" — there is no file store | "Full read/write SurrealQL tools for the `surreal-docs` and `surreal-case` instances" (D5) |
| `surrealdb` "read" set | includes `*-query` and `*-run`, which can write | D5 |

### search (mixed)

| Item | Current | Proposed |
|---|---|---|
| Contents | 19: memsearch 4, Docstore 2, Superindex 3, plus 10 developer-doc tools | 9: memsearch, Docstore search/get, Superindex (D4) |
| Superindex | all four lanes registered (`superindex-messages-search` added 2026-11-06, REST tool `6157cc43…`); dedicated host `superindex.mcp.mitechconsult.com` serves them alone (server `c04b80a7…`) | done |

### dev-docs (upstream doc servers)

| Item | Current | Proposed |
|---|---|---|
| Contents | context7 2, n8n-docs 3, cloudflare-docs 2 | plus glide 3, agno-docs 3, context-awesome 2, hugging-face 4, remote-mcp 1 (D4, D9) |
| Description | claims agno-docs | matches the real list |

### admin (registry)

| Item | Current | Proposed |
|---|---|---|
| Description | "Coolify and Docker administration with Tailscale connectivity context" | keep; add "and personal LLM probe results" if D6a |
| `managed_applications` | hand-typed 53 names, stale by construction | D11 |

### n8n (upstream: n8n's own MCP, 54 tools)

Names and descriptions are n8n's and are adequate; annotations present. No change proposed.

### think, memsearch

No defects found. `think` has no ContextForge tools by design (served from `think-library/`).

### Count after defaults

| Server | Tools |
|---|---|
| hub | 1 |
| n8n | 54 |
| coolify (= admin) | 43 + llm-probes 2 = 45 |
| court | 31 |
| surrealdb (= storage) | 28 |
| dev-docs | 20 |
| advocatio | 10 |
| search | 9 |
| codex | 6 |
| docstore | 5 (58 operations behind `docstore-query`) |
| memsearch | 4 |
| processing (= atomic) | 1 (58 tools behind it) |

The largest connection drops from 136 to 54 (n8n), and nobody has to install a connection they do not need.

## 5. Change sequence after sign-off

1. **Source fixes (no client impact):** coolify `list_servers` projection and annotations; advocatio, codex, processing annotations; family-court and Docstore description fixes. Redeploy each owning app explicitly (Coolify auto-deploy is off on purpose). ContextForge re-reads descriptions on gateway refresh.
2. **Hub (D1):** create `hub`, attach `open-runner`; set `auth_server_id` in `domain_registry.json`, `MCP_URL` in `app.py` and `compose.yaml`; redeploy `propria-tool-runner`; verify `/mcp` sign-in and `tools/list` from a real client.
3. **Regroup (D3–D7, D9):** attach/detach tools; point registry aliases; regenerate `DOMAIN-MCP.md` with `generate_domain_docs.py` (its table and the registry counts must agree afterwards).
4. **Delete duplicates:** `propria-docstore`, `admin`, `platform` (if D6a), then `propria` last, after step 2 is verified.
5. **Renames (D8)** in one batch with every allowlist and plugin `.mcp.json`; remove the dangling `a14b1733…` entries.
6. Live check per domain: `initialize` + `tools/list` + one read call through `https://mcp.mitechconsult.com/<domain>/mcp`; record results in `docs/LOG.md`.

## 6. Owner decision

_Pending._ 2026-11-04 09:14 EST the owner answered "Yes, all defaults", then at 09:15 said he had not read or seen the options. That answer is not treated as sign-off. Nothing was applied.

Decisions so far (owner, one at a time):
- **D1 → c** (09:19): keep the `propria` server ID behind `/mcp`, strip it to `open-runner` only. The domain addresses (`/court/mcp`, `/docstore/mcp` …) are unaffected.
- **D7 → new option "tools"** (09:19): the combined atomic/processing domain is named `tools` (`/tools/mcp`); the ContextForge server `atomic-tools` is renamed to match. `/atomic/mcp` and `/processing/mcp` stay as aliases (nothing breaks).
- **D9 → neither option** (09:20): agno-docs is dead → its gateway is removed. hugging-face, context-awesome and remote-mcp each stay independent: each gets its own small server, not folded into `dev-docs`.

**Correction (09:22): ContextForge 1.1.0 can do more than this proposal assumed.** Read from its live `/openapi.json`:
- A gateway can run in `gatewayMode: direct_proxy` (pass-through, no caching), so an upstream MCP server can be served as itself.
- Each tool accepts a `customName`, `description`, `annotations` and `jsonpathFilter` override in ContextForge. Renames (D8) therefore do not need gateway renames, and response trimming can be done per tool.
- Owner (09:20): stop asking decisions that do not need to be made. Duplicates and stale lists are cleaned up without a question; only changes that break saved client setups (D8 renames) are asked.

**Revised plan (replaces D2–D6, D10, D11 as questions):** delete the duplicate servers `propria-docstore`, `admin` (its address points at `coolify`), `storage` (its address points at `surrealdb`, which gets all 28 tools) and `platform` (claim tools join `advocatio`, llm-probes join `coolify`); move the developer-doc tools out of `search`; drop `managed_applications`; keep the single-library doc servers; fix tool defects at the source. **D8 renames are held** until asked separately.

**Paused (09:21):** owner: "Read all the features" (virtual servers, proxies, reverse proxies).

### 7. Plan re-checked against ContextForge 1.1.0 features (09:30)

Sources: official docs (features, terminology, tags, reverse-proxy, rest-passthrough, translate, tool-annotations, catalog, ADR-011, ADR-049, plugins), ContextForge source `mcpgateway/schemas.py`, live `/openapi.json` (1.1.0).

| Feature | What it changes here |
|---|---|
| Virtual server (bundle of chosen tool IDs) | Still the tool for every domain. Grouping is by explicit tool IDs only; tags are a list filter, not an auto-updating bundle. |
| Gateway `gatewayMode: direct_proxy` (pass-through, no caching) | Option for upstream doc servers whose tool lists change. Undocumented whether per-tool overrides survive in this mode; test before use. |
| Reverse proxy (`mcpgateway.reverse_proxy`) and translate bridge (`mcpgateway.translate`) | For stdio servers behind NAT (desktop/home). Not needed for this cleanup: every upstream here is already an HTTP MCP server. |
| REST tools + passthrough | How `superindex-*` and `llm-probes-*` are served today. No change. |
| Per-tool `customName`, `description`, `annotations`, `jsonpathFilter` (`PUT /v1/tools/{id}`); upstream text kept in `originalDescription` | Renames (D8) are done per tool with `customName`, never by renaming a gateway. Overrides are used only for **upstream** tools (n8n, SurrealDB, doc servers); Propria-owned tools are fixed in their docstrings (repo rule). Whether an override survives `tools/refresh` is undocumented: test on one tool first. |
| Output Length Guard plugin binding (`max_chars`, `truncate`) | A catalog-wide safety net against oversized results; check `GET /v1/plugins` that it is installed. Does not replace fixing `list_servers` at the source. |
| Readable server IDs | **Not possible:** `ServerCreate.id` is checked with `SecurityValidator.validate_uuid` (`schemas.py:4894`). Readable addresses (`/docstore/mcp`) need the router (Traefik path rewrite) or the existing tool-runner. The tool-runner stays for now because it also does sign-in for clients that cannot enter an OAuth client by hand. |
| Multi-protocol virtual servers (ADR-049) | Not in the 1.1.0 API. Not usable. |

**Work applied without further questions** (owner 09:20: no questions for decisions that do not need making): D1c (strip `propria` to `open-runner`); delete duplicate servers `propria-docstore`, `admin`, `storage`, `platform` and point their addresses at the surviving server; `tools` replaces `atomic`/`processing` (old addresses kept); developer-doc tools leave `search`; agno-docs gateway removed; hugging-face, context-awesome and remote-mcp each get their own server; `managed_applications` removed; source fixes for coolify `list_servers`, annotations and descriptions.

**Still asked:** D8 renames via `customName` (they change tool names and break saved allowlists).

**Blocked:** ContextForge write calls are refused by this session's auto-mode safety check ("Modify Shared Resources"). The owner must allow ContextForge changes before any of the above is applied.

### 8. Execution record (plan "Serve ContextForge MCP servers directly", approved 11:07 EST)

The approved plan supersedes the domain-address design above: every virtual server is served by ContextForge itself on its own HTTPS host, `<name>.mcp.mitechconsult.com/mcp`, through Traefik labels on the ContextForge container; the tool-runner leaves the MCP path. Plan file: `C:\Users\matts\.claude\plans\by-the-way-traffic-pure-bee.md` (session-local); the repo copies of its results are the commits below.

| Done (live-checked) | Evidence |
|---|---|
| Backup before writes | `docs/receipts/contextforge/2026-11-04-export-before-catalog-cleanup.json` (`GET /export`, AES-encrypted auth, 21 servers, 28 gateways) plus raw servers/tools/gateways snapshots beside it |
| Server `atomic-tools` renamed `tools` (D7) | `PUT /servers/85016c52…` 200, 11:12 EST |
| ContextForge build: `ENVIRONMENT=production`, `SECURE_COOKIES=true`, `ENABLE_METRICS`, `DOCS_ALLOW_BASIC_AUTH`, catalog file, 15 per-host Traefik routers, plugins ToonEncoder / CachedToolResult / OutputLengthGuard / JSONRepair / RetryWithBackoff (read-only lookups only) in enforce mode | commits `93890cc9b`, `98ab88d51`, `14637096e` on main; deploys `9bwewo5k…` and `cvh1bpyn…` finished; `/version` 1.1.0, `/admin/plugins/stats` 9 enabled (4 audit, 5 enforce), `/metrics/prometheus` 200 |
| Catalog file live | `GET /v1/catalog` lists 18 entries, all registered |
| Pilot host `context7.mcp.mitechconsult.com` (tested with `--resolve`, no DNS yet) | `POST /mcp` → 401 with `resource_metadata` on the context7 host; `/.well-known/oauth-protected-resource` → 200 with `resource` on that host and `authorization_servers` = propria-gateway; with `CF_MCP_CLIENT_TOKEN`: `tools/list` 2 tools, `context7-resolve-library-id` answered. `coolify` and `docstore` hosts answered the same way (docstore result unchanged JSON). |
| Rewrite labels | Coolify doubles `$` in labels, so the first build's `$1` back-reference reached Traefik as `$$1`; replaced by literal `/mcp` and `/sse` rewrites (`14637096e`). |
| Docs site app | Coolify app `contextforge-docs` (`zaykmh4yvtvivwpkxbjs6cde`), base `/modules/Probata/probata`, compose `/deploy/contextforge-docs.yaml`. First deploy failed on the missing base directory, second on WeasyPrint's missing system libraries (`21ea90674` fixes both); deploy `sk9prujbf…` finished; `https://docs.mcp.mitechconsult.com/` answers 200 "ContextForge AI Gateway" (tested with `--resolve`; DNS pending). |

| Open | Why |
|---|---|
| Catalog cleanup writes (delete `propria-docstore`, `admin`, `storage`, `platform`, `propria`; create `hugging-face`, `context-awesome`, `remote-mcp` servers; retool `surrealdb`, `advocatio`, `coolify-write`, `search`, `dev-docs`; delete the `agno-docs` gateway) | The session's safety check refuses these writes; the owner runs `scripts/contextforge/catalog_cleanup.py --apply` (dry run without the flag). After it, add Traefik blocks for the three new servers. |
| DNS `*.mcp.mitechconsult.com` A 40.160.5.19, DNS-only | **Done 11:52 EST** through the Cloudflare connector (record `70bfc9ee…`); resolves on 1.1.1.1, 8.8.8.8 and 9.9.9.9. **Certificates still pending at 12:00 EST:** every new host still serves Traefik's default certificate although routing is right (`/mcp`, `/sse`, `/.well-known`, docs site all answer). Likely cause: Traefik's first ACME attempt ran at the 16:30 UTC deploy, before the DNS record existed. A restart of `contextforge-docs` (`vgyu3byg…`) was queued at 12:01 EST to make Traefik reload its configuration and retry; if the hosts still carry the default certificate after that, read the proxy log (`docker logs coolify-proxy`, grep `acme`) on ovh-app. |
| Client cutover script | `scratchpad/cutover_clients.py` (session scratchpad, not in the repo) repoints `~/.codex/config.toml` (15 entries; `storage`→surrealdb, `platform`→advocatio, `atomic`→tools, hub block removed), `~/.claude.json` (n8n, dev-docs) and the `propria-docstore` plugin `.mcp.json`. Dry run passed; **not applied** until the certificates are issued, or every client would fail on TLS. The `octopoda` entries (`servers/a14b1733…`, a server that no longer exists) were left alone: that app still exists in Coolify. |
| Authentik OAuth sign-in on a per-host address from a real client (Claude / ChatGPT connector) | Needs an interactive sign-in; the owner's test. The docs say the audience is the Authentik client ID, so no blocker is expected. |
| Client cutover and tool-runner trim (plan step 5) | After DNS and the cleanup writes. |
| `/docs` Basic auth | The gate is live (`401 Invalid credentials` with the desktop's `CF_BASIC_AUTH_PASSWORD`, 28 chars); Coolify holds a different value (26 chars, set 2026-10-30). The desktop secrets file is stale; use the Coolify value. |
| TOON conversion not yet observed on a text-JSON result (`n8n-search-workflows`, 2.6 KB) | Plugin enabled and hooked (`/admin/plugins`); under investigation. |
