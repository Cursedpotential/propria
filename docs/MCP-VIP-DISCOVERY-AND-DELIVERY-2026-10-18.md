# Propria MCP VIP discovery and delivery — 2026-10-18

Byline: Codex · GPT-6 · 2026-10-18. Scope: the owner's MCP correction request and subsequent VIP, Family Court, Admin metadata, legacy retirement, and documentation-delivery clarifications. This is an operational receipt, not approval of case content or Workbench implementation.

The existing hosted Family Court application, its database connection, and its original plugin library remain intact. This correction changes gateway exposure, tool routing, client binding, and discoverability. It does not redesign the mobile app or merge custody workflows into platform administration.

## Live exposure verified

Gateway source: `E:/AI_Workspace/Projects/Propria/_worktrees/mcp-corrections-20261018/modules/tool-runner`; deployed commit `df08d3723`, server version 0.2.3. Source review: https://github.com/Cursedpotential/propria/pull/20. The source branch is pushed and the gateway application deployment completed; the PR remains separate from runtime deployment status.

| Selectable domain | Exact endpoint | Native exposure |
|---|---|---|
| Family Court | `https://mcp.mitechconsult.com/court/mcp` | 31 native tools, 243 resources, two prompts; 36 listed tool schemas including five discovery helpers |
| Docstore | `https://mcp.mitechconsult.com/docstore/mcp` | All 58 existing operations named individually, plus original generic query and five helpers: 64 schemas |
| Search / Memsearch | `https://mcp.mitechconsult.com/search/mcp` | All four Memsearch tools within 19 native search tools; 24 schemas including helpers |

Docstore previously exposed its operations behind a generic query interface. The gateway now gives all 58 operations their own validated names while forwarding through the existing governed operation API. Fifty-four expanded schemas match the captured source schemas; the remaining four operations overlap original entry tools. Write validation, explicit confirmation, request IDs and replay protection remain enforced. A live unapproved named write returned HTTP 409. Two real named reads passed.

Family Court's existing hosted app remains at `https://family-court.tilapia-skilift.ts.net/`, with public authentication through `https://family-court.int.mitechconsult.com/`. Its dashboard read and health check passed with store connected. The original library retains 36 skills, seven commands, nine agents and 178 supporting files: 230 units with unchanged hashes. The Family Court application was not restructured or redeployed for this correction. Signed-in public/mobile user journeys were not repeated.

The complete human tool runner lists 346 unique tools across its eight existing domains. Marketplace/plugin selection remains a separate package-management choice. Root and other non-VIP domain endpoints retain progressive discovery. n8n placement is unchanged.

## Discoverability and client bindings

Admin descriptions name Coolify, Docker and Tailscale in the text clients read. Structured discovery metadata includes services, aliases, keywords and 54 registered application names. A Tailscale search returns the 43 Admin native tools. Tailscale is identified as infrastructure connectivity context; this does not claim a separate Tailscale management API exists.

Generated skill frontmatter uses portable string metadata values and matching skill/directory names. Structured catalogs retain arrays. Original Family Court and Think skill sources were not rewritten. Portability was checked against the Agent Skills specification: https://agentskills.io/specification.

The existing Codex Docstore binding, canonical `propria-docstore/.mcp.json`, and active Claude Docstore cache now use the Docstore VIP endpoint. Existing credential references and unrelated settings are unchanged. The existing machine credential successfully listed 64 tools before binding changes were written. A fresh connected-client catalog refresh and new interactive OAuth sign-in remain unverified.

Canonical plugin source: `E:/AI_Workspace/plugins/plugins/propria-docstore/.mcp.json`, local commit `139c2dc7dfc337217326bb50461b576c14166a5f`. An isolated one-file branch avoids pushing unrelated divergent main history: `codex/docstore-vip-client-20261018`, commit `b9107cc7894d44acb218f8dc77e7d14599da85dd`, draft PR https://github.com/Cursedpotential/propria-plugins/pull/5. The PR is not merged. Eight unrelated staged files were preserved.

## Replacement and read safeguards

The legacy Propria virtual server now exposes only `propria-runner-open-runner`: one tool rather than the earlier 130. Its authentication anchor remains intact. Replaced legacy memberships were removed only after replacement endpoint reads passed. Native tools and stored data were not deleted.

Memsearch source is `E:/AI_Workspace/plugins/forks/memsearch`, deployed commit `f711b55`, server version 1.0.3. Its MCP reader cannot create a missing collection during a read. Indexing clients retain their existing creation default. All four original tools have truthful read-only/idempotent annotations. All four real reads passed through the replacement Search endpoint before and after final legacy removal.

The two replaced trial applications, trial Coolify MCP and trial Docstore on ovh-trial-app, were stopped; auto-deploy is disabled. Independent checks found no running containers matching those two application IDs. Production services remained healthy. No host power action, data deletion or container cleanup occurred. This is an application-service stop, not a host shutdown.

## Documentation and recall delivery

Current source handoff: `document:ziz9n3o0g85u45wwyvav`, superseding `document:e5h7gajtkrpd8o2idmzi`. Local source: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/HANDOFF-CURRENT.md`, SHA256 `6d1f53922921ac4adeda70cabb9315823f9fefb927867aba331e01399815b4fc`.

The complete 91-file Workbench package plus one scoped byte-preservation rule is committed locally at `31d74c3bea78087ba6a2c2dd64e676b92fe48aca`. All 92 Git blobs match original local bytes. The configured Propria GitHub repository is public; the package contains private application screenshots and ZIP archives. Full-package publication awaits the owner's destination choice. No full-package push occurred.

Eight current Markdown documents were explicitly delivered through supported Docstore source controls. Existing 1,625 source members were retained, eight added, and none retracted. All eight indexed bodies exactly match their uploaded source text. One normal incremental retry resolved three enrichment timeouts. Final run `cb336913ba674888b407060385c92d4e` finished with CDC verified, 1,194 eligible documents, zero missing documents, zero hash mismatches, zero unexpected documents and zero enrichment failures.

Ordinary keyword/vector search found the current plan, handoff, review-mark document and README using `domain=docs,status=all`. Source projections retain `unverified` status; search/index verification does not approve source content. Three independently read-back flags record current Workbench decisions, MCP scope, and the publication boundary.

Engram now has the consolidated handoff in private conversation `conv_xssJlRjuVdQGKp5FK2658`, with independent retrieval and two hosted search hits. Its readback contains one automatic path redaction, so it is not the exact archive copy; exact originals remain in the repository and Docstore. The receipt's `stored_characters` field records returned text length, not independently inspected storage bytes.

Claude memory, locked CNF manual records and current-first `.remember` summaries were reconciled while preserving historical entries. Codex received verified update notes through its supported extension lane; regeneration of its managed master memory remains unverified. A final Memsearch journal correction was appended and retrieved through the hosted Search VIP using the existing watcher. No manual corpus reindex was started.

CCC remains the separate project code-index lane. Docstore's CocoIndex/source tracking and Memsearch's journal watcher performed their scoped roles. These observations do not establish a universal sync pipeline across all stores. Generic automatic future Docstore handoff-to-repository delivery remains unrepaired; this package's local copies and deliveries were explicit. The full binary/CSV/JSON Workbench package was not uploaded to Docstore.

## Validation and remaining boundaries

The existing VPS containers passed 48 focused gateway checks and four mock-only Memsearch reader checks. Live verification additionally covered endpoint inventories, native Family Court resources/prompts, dashboard/store health, two named Docstore reads, all four Memsearch tools, write rejection, Admin discoverability, complete human catalog and launcher-only legacy exposure. No case-data mutation was used to demonstrate these repairs.

Remaining: full-package publication destination; new signed-in client/browser acceptance; Codex managed-memory regeneration; a generic automatic handoff-to-repository delivery contract and receipt; and any broader storage-administration acceptance beyond the verified existing 28-tool storage domain. This receipt does not claim those tasks complete.

Detailed machine receipts are adjacent under `docs/receipts/mcp-platform-20261018/vip-delivery/` in the owning repository, with a versioned private audit copy under `docs/audits/mcp-platform-20261018/vip-delivery/` in propria-plugins. Original private configuration and memory backups are excluded from publication.
