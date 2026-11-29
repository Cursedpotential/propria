
### docs/FINAL-ORCHESTRATION-STATUS-2026-09-23.md (2026-09-23)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 4 | 2026-09-23 | agent (Codex orchestrator) | "the whole-system release remains on HOLD" - gates: valid Cloudflare R2 credential, one owner-approved immutable release profile, green required CI, real identity and signed producer proof, native journeys, isolated whole-profile restore | release-gate | n |
| 2 | 39-45 | 2026-09-23 | agent | R2 credential recovery requires new credential for correct Cloudflare account: Object Read on `casebible-sorted`; Object Read and Write on `nexus`; "successful exact list/read proof plus staging-only write/read/delete proof before any deployment credential is changed." | r2, credentials | n |
| 3 | 55-64 | 2026-09-23 | agent | Release-blocking to-do list 1-8 (R2 credential; formatter baseline; immutable release profile; real human identity ingress + trusted D08 signer; W13/W18/W34; W29 restore; W33 owner release decision; D13 repair if guide published); "Keep W28 geo and W31 cache work parked unless the owner activates them." | release-gate | n |
| 4 | 66-70 | 2026-09-23 | agent | Access contract retained: "On Tailnet, Tailscale is the security boundary; user surfaces do not add a second application login or bearer prompt. Off Tailnet, user surfaces enter through one Authentik-backed shared portal." | access, tailnet | y (Authentik portal) |
| 5 | 53 | 2026-09-23 | agent | "No force push, reset, clean, stash, broad stage, host restart, history rewrite, or permanent deletion was performed." | process | n |
| 6 | 74 | 2026-09-23 | agent | Proof ceiling: does not prove synchronized whole-system candidate, native acceptance, complete recovery, publication readiness, or release authorization | acceptance | n |

### docs/MCP-LEGACY-CUTOVER-2026-10-18.md (2026-10-18)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 7 | 2026-10-18 | owner (per doc "The owner directed") | "replaced tools be struck from the old Propria plugin as their replacement endpoints come online, so tests exercise the intended endpoint." Legacy connector reduced from 130 native tools to 5 | mcp, legacy-cutover | n |
| 2 | 11-18 | 2026-10-18 | agent | Replacement endpoints: Admin/Coolify 43 `/admin/mcp`; Docstore 5 `/docstore/mcp`; Storage 10 `/storage/mcp`; n8n 54 `/n8n/mcp`; Platform 13 `/platform/mcp` (total 125) | mcp-routes, contract | n (routes later reworked) |
| 3 | 24-30 | 2026-10-18 | agent | Five remaining legacy tools: memsearch-expand/-recall/-search/-status and `propria-runner-open-runner` | contract | n |
| 4 | 32 | 2026-10-18 | agent | "Merely changing their read-only annotations would be inaccurate." Memsearch MCP reader lazy init can create a missing Milvus collection; fix = no-create store connection that fails if collection missing, "preserving the normal indexing clients." | memsearch, requirement | n |
| 5 | 38 | 2026-10-18 | agent | Human runner catalog 292 unique tools: n8n 54, Docstore 5, Storage 28, Platform 13, Court 31, Think 101, Search 19, Admin 43 | contract | n |
| 6 | 42 | 2026-10-18 | agent | Family Court `/court/mcp`: 31 native tools, 243 resources, 2 prompts; "The mobile app, its shared data and its source/reference library were not replaced" | family-court | n |
| 7 | 44 | 2026-10-18 | agent | "Do not repopulate the old aggregate to accommodate a stale client catalog." | mcp, requirement | n |
| 8 | 46-55 | 2026-10-18 | owner (per doc "The owner's annotation that the trial applications should have been shut down was applied") | trial-coolify-mcp (mid9czimlv3tfwdbwvlalll0) and trial-propria-docstore (ifghtuybr3ccmwptdqjmh6v0) stopped on ovh-trial-app; auto-deploy disabled | trial-apps | n |
| 9 | 59-63 | 2026-10-18 | agent (records "the owner's requested operating sequence") | Rule for cutovers: 1 record canonical source/domain/URL; 2 verify discovery and full schema fidelity, bounded read, "Keep schema verification distinct from successful write execution"; 3 remove only verified replacement's associations, preserve before-membership receipt; 4 read back both catalogs, "do not restore the broad legacy aggregate"; 5 retain local receipts; deployment/client refresh/hosted delivery/indexing separately verified | mcp, process | n |
| 10 | 65 | 2026-10-18 | agent | "This rule records the owner's requested operating sequence. It is not an unattended migration service." | mcp | n |

### docs/MCP-PLATFORM-CORRECTIONS-AUDIT-2026-10-18.md (2026-10-18)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 12-16 | 2026-10-18 | agent | "Shared Authentik sign-in retained. Maintained FastMCP OAuth proxies provide automatic dynamic registration and CIMD per selectable resource. Each resource has a separate issuer, audience, encrypted state and consent-cookie namespace." | mcp-oauth | y (Authentik, later replaced) |
| 2 | 16-18 | 2026-10-18 | agent | Main endpoint `/mcp` plus eight domains: n8n, docstore, storage, platform, court, think, search, admin; `/court/mcp` points to server `0b85f64905be468ba477d75cb2a80323` | mcp-routes, contract | n |
| 3 | 19-22 | 2026-10-18 | agent | Family: 31 native tools, 10 native resources, 2 prompts, 36 original skills, 7 commands, 9 agents, 178 supporting units; 230 original source hashes preserved | family-court, contract | n |
| 4 | 29-33 | 2026-10-18 | agent | Old Propria connector re-associated 130 tools by exact tool ID; "Retired Octopoda tools were not reintroduced." | mcp | n |
| 5 | 38-47 | 2026-10-18 | agent | `discover(kind=skills|commands|agents|resources|processes, query=...)` bounded metadata search; skill frontmatter carries Propria identity, domain, MCP connection, source registry, catalog URI, discovery schema version; "Original Family source files are not rewritten." | discovery, contract | n |
| 6 | 51-55 | 2026-10-18 | agent | Canonical owned marketplace `E:/AI_Workspace/plugins/.claude-plugin/marketplace.json`; 30 owned plugins under `E:/AI_Workspace/plugins/plugins/<name>/`, Memsearch under `forks/memsearch/`; private repo `Cursedpotential/propria-plugins` | plugins, path-layout | n |
| 7 | 62-70 | 2026-10-18 | agent | Surface/service/hosting table: tool-runner (propria-tool-runner, ovh-app), coolify-mcp (ovh-app), Family MCP/mobile (family-court-console, ovh-files), Docstore (propria-docstore, ovh-files; `modules/Probata/probata/plugins/docstore/control`), Memsearch MCP (memsearch-mcp, ovh-files), SurrealDB MCPs, vendor docs | hosting, contract | n |
| 8 | 108-116 | 2026-10-18 | agent | "The source marketplace marks all Family content/ and working docs/ local-only." Copied 157 content files moved to `to_be_deleted/20261018-family-library-publication-copies/content`; "only the owner may delete them." Host assets mounted read-only; public source retains 73 permitted files, authenticated delivery all 230 | publication-boundary, family-court | n |
| 9 | 133-134 | 2026-10-18 | owner (per doc "Owner clarification") | "documentation and handoffs retain a durable repository file; Docstore makes that material available/searchable online. Hosted record persistence, repository persistence, source-mirror delivery and indexing need separate receipts." | docstore, handoff | n |
| 10 | 136-143 | 2026-10-18 | agent | Defect: `handoff.py:111-162` writer creates hosted record only (`verified_readback:true, indexing_triggered:false`), no local file write; input model lacks repository destination | docstore, handoff, gap | n |
| 11 | 159-163 | 2026-10-18 | agent | "The current live retention repair supports seven governed roots and must be preserved ... Do not simply start a second indexing writer with fresh desktop tracking or use CCC's code-index state." | docstore | n |
| 12 | 165-172 | 2026-10-18 | agent (proposed correction design, not implemented) | "repository-first handoff write with raw-byte/hash readback; local registry-aware debounced source delivery through the existing exact plan/apply retention contract; one hosted live CocoIndex flow ...; durable process/change receipts; exact mirror-generation/source-hash and indexed document/chunk readback." | docstore, design-proposal | n |
| 13 | 174-181 | 2026-10-18 | agent | Verification limits: fresh real ChatGPT/Claude/Codex sign-in acceptance unverified; case-data mutations not exercised | acceptance | n |

### docs/MCP-VIP-DISCOVERY-AND-DELIVERY-2026-10-18.md (2026-10-18)

| n | line | date | who | quote | tags | dead? |
|---|---|---|---|---|---|---|
| 1 | 5 | 2026-10-18 | agent | "The existing hosted Family Court application, its database connection, and its original plugin library remain intact. ... It does not redesign the mobile app or merge custody workflows into platform administration." | family-court, scope | n |
| 2 | 11-15 | 2026-10-18 | agent | VIP domains: Family Court `/court/mcp` (31 tools, 243 resources, 2 prompts; 36 schemas incl. 5 helpers); Docstore `/docstore/mcp` (all 58 operations named individually + generic query + 5 helpers = 64 schemas); Search `/search/mcp` (19 native, 24 schemas) | mcp-routes, contract | n |
| 3 | 17 | 2026-10-18 | agent | "Write validation, explicit confirmation, request IDs and replay protection remain enforced. A live unapproved named write returned HTTP 409." | docstore, writes | n |
| 4 | 19 | 2026-10-18 | agent | Family Court hosted at `https://family-court.tilapia-skilift.ts.net/`, public auth via `https://family-court.int.mitechconsult.com/`; library 36 skills, 7 commands, 9 agents, 178 supporting files: 230 units | family-court, hosting | n |
| 5 | 21 | 2026-10-18 | agent | "The complete human tool runner lists 346 unique tools across its eight existing domains. Marketplace/plugin selection remains a separate package-management choice." | contract | n |
| 6 | 25 | 2026-10-18 | agent | "Tailscale is identified as infrastructure connectivity context; this does not claim a separate Tailscale management API exists." (Admin description names Coolify, Docker, Tailscale; 54 registered application names) | admin, discovery | n |
| 7 | 27 | 2026-10-18 | agent | "Generated skill frontmatter uses portable string metadata values and matching skill/directory names. Structured catalogs retain arrays." per Agent Skills spec | skills, contract | n |
| 8 | 35 | 2026-10-18 | agent | "The legacy Propria virtual server now exposes only `propria-runner-open-runner`: one tool rather than the earlier 130." | mcp | n |
| 9 | 37 | 2026-10-18 | agent | Memsearch deployed f711b55 v1.0.3: "its MCP reader cannot create a missing collection during a read. Indexing clients retain their existing creation default. All four original tools have truthful read-only/idempotent annotations." | memsearch, contract | n |
| 10 | 45 | 2026-10-18 | agent | "The configured Propria GitHub repository is public; the package contains private application screenshots and ZIP archives. Full-package publication awaits the owner's destination choice." (92-blob Workbench package local commit 31d74c3be) | publication, open-decision | n |
| 11 | 49 | 2026-10-18 | agent | "Source projections retain `unverified` status; search/index verification does not approve source content." | docstore, status | n |
| 12 | 55 | 2026-10-18 | agent | "CCC remains the separate project code-index lane. ... These observations do not establish a universal sync pipeline across all stores. Generic automatic future Docstore handoff-to-repository delivery remains unrepaired" | docstore, gap | n |
| 13 | 61 | 2026-10-18 | agent | Remaining: full-package publication destination; signed-in client acceptance; Codex managed-memory regeneration; "a generic automatic handoff-to-repository delivery contract and receipt"; broader storage-administration acceptance beyond 28-tool storage domain | open-items | n |

