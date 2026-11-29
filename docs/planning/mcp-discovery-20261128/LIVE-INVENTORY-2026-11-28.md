# Propria MCP live inventory

**November 28, 2026 · read-only.** The live ContextForge MCP server identified itself as **1.1.0**. Its registry has **20 enabled virtual servers**, **23 gateway registrations** and **18 operator-catalog entries**. These are different inventories. Five virtual servers are excluded from the detail and consolidation review at the owner's direction. The **15 in scope** expose **139 tool memberships** across **41 configured URL forms**.

Each in-scope public path challenged anonymous initialization with HTTP 401, then initialized and listed tools using the existing machine credential. All 41 configured URL forms supplied protected-resource metadata naming Logto. The live Logto discovery document advertised its registration endpoint and PKCE S256. Machine calls and OAuth discovery are separate evidence from each harness's signed-in Logto authorization and refresh.

## Virtual servers and actual upstreams

Tool counts are what the probe principal could list, and all matched the registered membership for the 15 in scope. `public` and `team` describe ContextForge visibility. The public path still requires authentication.

| Virtual server and public route | Visibility and tools | Current upstream | Actual call or observation |
| --- | --- | --- | --- |
| `agent-workers` [/agent-workers/mcp](https://mcp.mitechconsult.com/agent-workers/mcp) | team · 12 | `propria-remote-codex` at `http://100.91.190.107:8787/mcp` + Same host has three A2A endpoints under `http://100.91.190.107:8787/a2a/` (`/`, `/codex`, `/opencode`). | Bridge health returned live status; A2A transport and jobs untested. |
| `cloudflare-docs` [/cloudflare-docs/mcp](https://mcp.mitechconsult.com/cloudflare-docs/mcp) | public · 2 | `cloudflare-docs` at `https://docs.mcp.cloudflare.com/mcp` | Documentation query returned 20 hits. This is the documentation endpoint. |
| `context7` [/context7/mcp](https://mcp.mitechconsult.com/context7/mcp) | public · 2 | `context7` at `https://mcp.context7.com/mcp` | Go library resolution returned results. |
| `coolify-write` [/coolify/mcp](https://mcp.mitechconsult.com/coolify/mcp) | public · 48 | `coolify-write` at `http://100.72.169.40:8765/mcp` + Also exposes two direct LLM Probes reads at `http://100.91.190.107:8030/results/summary` and `/providers/tracked-models/all`. | Project list and hosted CLI skill passed. Prior real CLI description change and exact restoration verified. |
| `dev-docs` [/dev-docs/mcp](https://mcp.mitechconsult.com/dev-docs/mcp) | public · 7 | `cloudflare-docs` at `https://docs.mcp.cloudflare.com/mcp` + `context7` at `https://mcp.context7.com/mcp` + `glide-docs` at `https://docs.grid.glideapps.com/~gitbook/mcp` | All three upstream lookups passed. Seven tools include Glide feedback, which was left unused. |
| `docstore` [/docstore/mcp](https://mcp.mitechconsult.com/docstore/mcp) | public · 6 | `docstore` at `https://docstore-mcp.tilapia-skilift.ts.net/mcp` | Real search passed. The public listing includes the picker launcher and UI resource. ChatGPT picker receipt below. |
| `glide-data-grid` [/glide/mcp](https://mcp.mitechconsult.com/glide/mcp) | public · 3 | `glide-docs` at `https://docs.grid.glideapps.com/~gitbook/mcp` | Documentation search returned content. |
| `hugging-face` [/hugging-face/mcp](https://mcp.mitechconsult.com/hugging-face/mcp) | public · 4 | `Hugging Face` at `https://hf.co/mcp` | Public model repository search returned results. |
| `memsearch` [/memsearch/mcp](https://mcp.mitechconsult.com/memsearch/mcp) | public · 4 | `memsearch` at `https://memsearch-mcp.tilapia-skilift.ts.net/mcp` | Status and semantic search passed, with two hits on retry after the first short probe timed out. |
| `remote-codex` [/codex/mcp](https://mcp.mitechconsult.com/codex/mcp) | public · 6 | `propria-remote-codex` at `http://100.91.190.107:8787/mcp` | Bridge health returned live status. No job was started. |
| `search` [/search/mcp](https://mcp.mitechconsult.com/search/mcp) | public · 6 | `docstore` at `https://docstore-mcp.tilapia-skilift.ts.net/mcp` + `memsearch` at `https://memsearch-mcp.tilapia-skilift.ts.net/mcp` | Docstore search and MemSearch semantic search passed. No standalone Search process or hosted claude-context binding. |
| `storage-read` [/storage-read/mcp](https://mcp.mitechconsult.com/storage-read/mcp) | team · 3 | Direct OpenList REST at `http://100.91.190.107:5244/api/fs/` (`list`, `search`, `get`). | OpenList stat of /exchange returned code 200. |
| `storage-write` [/storage-write/mcp](https://mcp.mitechconsult.com/storage-write/mcp) | team · 7 | Same direct OpenList REST at `http://100.91.190.107:5244/api/fs/`, plus `copy`, `mkdir`, `move`, `rename`. | OpenList stat of /exchange returned code 200. Write operations untested. |
| `surrealdb` [/surrealdb/mcp](https://mcp.mitechconsult.com/surrealdb/mcp) | public · 28 | `docs` at `https://surreal-docs.tilapia-skilift.ts.net/mcp` + `mem` at `http://100.91.190.107:8471/mcp` | Docs INFO returned status ok. The Memory upstream is marked unreachable and mem-info returned Unknown tool. |
| `tools` [/tools/mcp](https://mcp.mitechconsult.com/tools/mcp) | public · 1 | `atomic-tools` at `https://tool-gateway.tilapia-skilift.ts.net/mcp` | Read-only discovery returned 13 families. No atomic action was run. |

## Upstream registrations without current membership

**Planned Dev Docs consolidation.** The snapshot above shows the three current standalone documentation virtual servers. The owner directed keeping their upstreams in Dev Docs, adding the version-matched ContextForge reference and retiring the duplicate virtual servers once client replacement is verified. Tailscale and Coolify references will travel with those operational connectors and skills. Dev Docs also gains the adopted donor and fork references, starting with Timesketch, SBV and INITE Brain. [Documentation routing and retirement plan](README.md#documentation-routing-and-connector-consolidation) · [Adopted donors](README.md#adopted-donor-and-fork-documentation)

Fourteen of the 23 gateway registrations are attached to a live virtual server. These nine registrations have no current virtual-server tool, resource or prompt membership.

| Registration | Target | Registry setting | Upstream auth |
| --- | --- | --- | --- |
| `Audioscrape` | `https://mcp.audioscrape.com` | Disabled | OAuth |
| `Cloudflare Observability` | `https://observability.mcp.cloudflare.com/sse` | Disabled | OAuth |
| `Cloudflare Workers` | `https://bindings.mcp.cloudflare.com/sse` | Disabled | OAuth |
| `courtlistener` | `https://mcp.courtlistener.com/` | Enabled | OAuth |
| `GitHub` | `https://api.githubcopilot.com/mcp` | Disabled | OAuth |
| `Parallel Search` | `https://search-mcp.parallel.ai/mcp` | Disabled | OAuth |
| `propria-runner` | `https://mcp.mitechconsult.com/runner/mcp` | Enabled | None configured |
| `tailscale-docs` | `https://tailscale.mcp.kapa.ai/` | Enabled | OAuth |
| `Vercel` | `https://mcp.vercel.com/` | Disabled | OAuth |

- [Runner](https://mcp.mitechconsult.com/runner/mcp) is a separate public MCP endpoint. Anonymous initialization and listing succeeded and exposed one launcher, `open-runner`. It was not invoked. The gateway registers Runner as an upstream without a virtual-server binding.
- `/superindex/mcp`, `/n8n/mcp`, `/n8n-docs/mcp` and `/propria/mcp` returned a generic 401 anonymously and **404 with the current machine credential**. The URLs do not resolve to serving virtual servers at those paths.
- **Cloudflare Docs** works. Cloudflare Workers and Observability vendor OAuth registrations are disabled and unbound. CourtListener and Tailscale Docs are enabled upstream registrations with no virtual-server membership.
- **Missing or separate surfaces.** No dedicated native Coolify read-only, PostgreSQL, Tailscale administration, ContextForge administration, Sync or hosted `claude-context` virtual server was found. The running **ContextForge Docs** container is a separate service and is not an upstream of **Dev Docs**. **Agent Workers** has the existing worker bridge and three A2A endpoints. A standalone Bridge or Agent Cards client is a different integration.

## What works in each harness

| Harness | Proven in that harness | Configured, failed or unverified |
| --- | --- | --- |
| **Public MCP from the VPS** | A real read or discovery operation returned results on each of the 15 in-scope virtual servers. | SurrealDB Memory failed even while its tools were listed. Worker job submission and Storage mutations were left untested. |
| **ChatGPT Work** | Prior actual **Docstore (Logto)** picker search, preview, exact reference, and confirmation that the source was added to chat. [Picker test](https://chatgpt.com/c/6b0a64cb-2648-83ea-b2d0-a042202e854b) · [Receipt](../../handoffs/HANDOFF-2026-11-27-propria-plugin-retirement.md#chatgpt-picker-verified) | Old **Coolify RW** had a tool error and reconnect went to retired Keycloak. **Coolify (Logto)** reached Logto consent in the prior check. No owner tool call recorded on the new listing. Fresh ChatGPT client calls for MemSearch, Search and Storage were not verified. |
| **Current Codex desktop session** | Repeated actual calls through installed **Docstore (Logto)**, **Storage Read**, **Storage RW** for reads, and **SurrealDB Docs** succeeded. | Installed legacy **Coolify RW** and **MemSearch** returned `-32603`. **SurrealDB Memory** failed. The public Coolify and MemSearch routes work independently of those installed listings. |
| **Local Codex CLI configuration** | Actual configuration has `agent-workers` and `surrealdb` without explicit disable. | Several dedicated entries are disabled, including Coolify, MemSearch, Search and Docstore. The enabled `contextforge-platform` entry points at a UUID absent from the live registry. No fresh CLI invocation proof. |
| **Claude.ai** | Vendor documents remote MCP connection by URL and OAuth. | No authenticated Propria tool or picker call located. [Claude connector setup](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) |
| **Claude Code local** | Configuration inspected. It contains `agent-workers`, local A2A entries and local stdio `claude-context`. | An old n8n UUID is absent from the live registry. Fresh authenticated tool invocation unverified. |
| **Claude Code Cloud** | Vendor documents delivery of Claude.ai account connectors. | No Propria cloud-session invocation located. [Claude Code connector paths](https://code.claude.com/docs/en/mcp#how-connectors-reach-claude-code) |
| **Codex Cloud and OpenAI API agents** | OpenAI documents direct remote MCP tools for API agent sessions. | No Propria invocation receipt for either surface. Propria's Devbox Codex worker is a separately owned runtime. [Codex Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments) · [API agent MCP](https://developers.openai.com/api/docs/guides/agents-api/tools/mcp) |
| **Letta Platform and Letta Code** | Vendor documents remote MCP registration and attaching selected tools. Letta Code is installed locally. | No relevant entry in inspected local settings and no live tool-call, interactive Logto or workload renewal proof located for these routes. [Letta MCP registration](https://docs.letta.com/api/typescript/resources/mcp_servers/methods/create) |
| **Local OpenCode** | Actual config has Docstore, Coolify, MemSearch and SurrealDB remote entries, plus stdio `claude-context` and `propria-search`. | No new OpenCode invocation. Old n8n UUID absent from the live registry. |

[Prior hosted Coolify CLI write and restoration](../../handoffs/HANDOFF-2026-11-28-coolify-write-and-mcp-discovery.md#live-proof).

## What can share one Coolify app

**Use the existing `propria-mcp-runtime` on `ovh-files` as the consolidation target.** It is healthy and already runs **Docstore control/picker and the pinned MemSearch fork in one container**, with separate advertised Tailscale services. The gateway uses those two private service addresses. The former standalone containers still exist. The standalone Docstore container was unhealthy and standalone MemSearch was healthy when checked. The backing Docstore and MemSearch services retain their own lifecycles. [Runtime Compose](../../../modules/Probata/probata/deploy/mcp-runtime.yaml) · [Private route receipt](../../handoffs/HANDOFF-2026-11-27-propria-plugin-retirement.md#consolidated-mcp-runtime-follow-up)

| Candidate | Fit in the shared Coolify app | Reason |
| --- | --- | --- |
| **Docstore + MemSearch** | **Already consolidated.** | Separate private addresses and successful calls preserve the client contracts. Keep their backing services where they are. |
| **Search** | **Already uses those two servers.** | ContextForge combines their tools. A future scoped code-search adapter can be considered after hosted repository and index access is defined. The existing `claude-context` integration is local stdio. |
| **Discovery, ContextForge docs adapter, read-only Agent Cards** | **Good candidates for a small shared service.** | Read-only adapters can use separate routes and scoped upstream credentials. Confirm source ownership; the current docs container is distinct. |
| **Coolify Write** | **Conditional as a separately isolated service in the same app.** | The healthy writer runs in `coolify-mcp` on `ovh-app`, revision `cbe3819`. A move crosses hosts and must preserve scoped write credentials, pre-deploy guards and an operator recovery path independent of the shared app. Keep the native vendor read connection separate at the upstream boundary. |
| **Storage Read and Storage Write** | **No MCP process to consolidate today.** | ContextForge maps directly to OpenList REST, with different memberships. A future approved CLI service would have its own keys, filesystem access and process isolation. |
| **Atomic Tools** | **Federate the existing responding endpoint.** | Its directory of families works. Preserve the owning Tool Gateway and its execution controls. The comprehensive atomic tool catalog remains deferred. |
| **SurrealDB and future PostgreSQL** | **Keep database services separate.** | Federate native methods or add an independently scoped adapter. A shared hosting app need not own either database or credential. |
| **Remote Codex, Devbox and worker A2A** | **Keep privileged execution and the bridge on the Devbox host.** | The bridge uses host services and the existing Kasm executor. Read-only cards or a scoped adapter could share the runtime. [Worker deployment shape](../../../modules/Probata/probata/deploy/devbox/remote-worker/README.md) |
| **Vendor services** | **Federate.** | Context7, Cloudflare, Glide, Hugging Face and similar providers are external. Bind approved public virtual servers and prove upstream OAuth where required. |
| **Sync** | **Hold.** | Ownership and allowed operations are unresolved. |

The proposed next members are low-privilege adapters. Use one Coolify **application** with isolated services where credentials, mounts, dependencies or recovery differ. Preserve the existing ContextForge virtual server routes. The evidence supports leaving the working Docstore/MemSearch runtime in place while those dependencies are assessed.

## Virtual server IDs and alternate hosts

Every listed ID also has a configured public `/servers/<id>/mcp` URL on `mcp.mitechconsult.com`. Together with the named paths above and alternate hosts below, these are the 41 checked forms in scope.

| Virtual server | Registry ID | Alternate host |
| --- | --- | --- |
| `agent-workers` | `f990cae48500447d8e7339782ced64a2` | — |
| `cloudflare-docs` | `cdb7aa4198bc4fc394ee8b11037559d6` | [cloudflare-docs.mcp.mitechconsult.com](https://cloudflare-docs.mcp.mitechconsult.com/mcp) |
| `context7` | `afab426b3755478080a349052f99254a` | [context7.mcp.mitechconsult.com](https://context7.mcp.mitechconsult.com/mcp) |
| `coolify-write` | `e0bc95b5e93148e785154c350fc72830` | [coolify.mcp.mitechconsult.com](https://coolify.mcp.mitechconsult.com/mcp) |
| `dev-docs` | `e6bf594590134686a2f10990c244f97b` | [dev-docs.mcp.mitechconsult.com](https://dev-docs.mcp.mitechconsult.com/mcp) |
| `docstore` | `87cc9de6ea614d6b9bb816061be4c172` | [docstore.mcp.mitechconsult.com](https://docstore.mcp.mitechconsult.com/mcp) |
| `glide-data-grid` | `4c217785d57f48da9b12014eec7d91e7` | [glide.mcp.mitechconsult.com](https://glide.mcp.mitechconsult.com/mcp) |
| `hugging-face` | `22a05294f54140ab89167f8020e1db42` | — |
| `memsearch` | `3b578fe024194f4ca1ef93c8ad362d95` | [memsearch.mcp.mitechconsult.com](https://memsearch.mcp.mitechconsult.com/mcp) |
| `remote-codex` | `184bba45ab93427696fea7f62d578ade` | [codex.mcp.mitechconsult.com](https://codex.mcp.mitechconsult.com/mcp) |
| `search` | `5ed4b88921104386876ffbb3ba8fc326` | [search.mcp.mitechconsult.com](https://search.mcp.mitechconsult.com/mcp) |
| `storage-read` | `c83487af917a423b96aa2e8c601a5605` | — |
| `storage-write` | `e97971505cba4833ab5c1149f233c323` | — |
| `surrealdb` | `b67cbe99052a46209acad26308a871e9` | [surrealdb.mcp.mitechconsult.com](https://surrealdb.mcp.mitechconsult.com/mcp) |
| `tools` | `85016c5244f6440eb665e2e9c9338eb1` | [tools.mcp.mitechconsult.com](https://tools.mcp.mitechconsult.com/mcp) |

## Surreal service addresses

Read back the advertised Tailscale service definitions on `ovh-files`, then tested from the running ContextForge container. The three database addresses returned `surrealdb-4.0.1` at `/version` and answered native MCP initialization. The common version proves reachability per address and does not identify the authorized datastore behind each one.

| Existing service hostname | Tailscale service IP | Gateway or UI result |
| --- | --- | --- |
| `surreal.tilapia-skilift.ts.net` | `100.101.116.108` | Native MCP initializes. The current ContextForge `mem` registration uses the raw node endpoint and `mem-info` failed. |
| `surreal-docs.tilapia-skilift.ts.net` | `100.113.9.234` | Current ContextForge Docs upstream. `docs-info` returned `ok` in the installed connector and in the gateway probe. |
| `surreal-intake.tilapia-skilift.ts.net` | `100.78.240.17` | Native MCP initializes. No active ContextForge virtual-server binding observed for this address. |
| `surrealist.tilapia-skilift.ts.net` | `100.64.211.198` | Studio service address resolves. The web root returned HTTP 502. |

The owner also identified an existing free hosted SurrealDB database and managed Agent Memory context. No account-specific identifiers were recovered in this inventory. Each target gets a separately scoped connection and an advertised Tailscale service for its private adapter. [Surreal integration and official skill inventory](README.md#surreal-connector-skills-and-service-addresses)

## Evidence method

The registry inventory was a read-only join of live server, tool, resource, prompt, A2A and gateway records. URL credentials and query strings were excluded. The public route tests ran from the existing VPS. Only harmless reads and discovery were invoked. The installed Codex connector tests used their existing connections. ChatGPT evidence is linked to the prior real chat test. No connector installation, owner consent, gateway change, data mutation or deployment was performed in this inventory.
