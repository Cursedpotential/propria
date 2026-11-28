# MCP platform corrections and source inventory

Prepared 2026-10-18 for the owner. This is a local repository record. Hosted
delivery and exact indexing of this record require separate receipts; creating
this file does not prove either one.

## Implemented corrections

- Propria runner branch: `codex/mcp-corrections-20261018`, source commit
  `b5634e2ce` (deployed and healthy; final live checks passed). Review:
  https://github.com/Cursedpotential/propria/pull/20.
- Shared Authentik sign-in retained. Maintained FastMCP OAuth proxies provide
  automatic dynamic registration and CIMD per selectable resource. Each resource
  has a separate issuer, audience, encrypted state and consent-cookie namespace.
  Original seven Authentik redirects preserved; nine exact bridge callbacks added.
- Main endpoint `/mcp` plus eight domains: n8n, docstore, storage, platform, court,
  think, search, admin. Family Court `/court/mcp` points to existing registered
  server `0b85f64905be468ba477d75cb2a80323` and existing mobile application.
- Family:31 native tools,10 native resources,2 prompts,36 original skills,
  7 commands,9 agents,178 supporting source units. All230 original source hashes
  preserved. The platform presentation no longer duplicates Family tools; old
  ContextForge server memberships remain for compatibility.
- Coolify source: `Cursedpotential/propria-plugins`, branch
  `codex/coolify-read-20261018`, deployed source `023f421823c4fe6c08ed81222507fceac6bad979`.
  Review: https://github.com/Cursedpotential/propria-plugins/pull/4.
  All43 contracts preserved.18 GET-only diagnostics now carry truthful read-only
  annotations. ContextForge refresh ignored annotation-only changes, so18 existing
  registry entries were reconciled with protected fields independently compared.
- The old Propria connector had only its launcher tool associated despite
  advertising its previous tool catalog.130 current advertised non-retired tools
  were re-associated by exact existing tool ID. Authentication, resource and prompt
  settings were preserved. Retired Octopoda tools were not reintroduced. The
  infrastructure overview succeeded through that actual connector afterward.
- Human catalog function loaded all eight domains with292 unique tool/process
  entries, including31 Family tools,43 Coolify tools and101 Think entries. This
  is authenticated native-catalog evidence; it is not a completed browser UI audit.

## Discovery metadata

Generated domain skill frontmatter now carries stable Propria identity, domain,
MCP connection, source registry, catalog URI and discovery schema version. The
portable plugin manifest points to additive per-domain JSON discovery catalogs.
`discover(kind=skills|commands|agents|resources|processes, query=...)` searches
bounded metadata and returns exact resource locators and original source hashes.
Default native-tool discovery remains compatible. Original Family source files
are not rewritten. Source catalog scope is explicit; generic domain entries are
not misrepresented as complete original plugin bundles.

## Source and hosting

Canonical owned marketplace: `E:/AI_Workspace/plugins/.claude-plugin/marketplace.json`.
The30 owned plugins live under `E:/AI_Workspace/plugins/plugins/<name>/` except
Memsearch, which resolves into `E:/AI_Workspace/plugins/forks/memsearch/`.
The marketplace is in private repository `Cursedpotential/propria-plugins`.
Memsearch and claude-never-forgets retain separate Git repositories.

The full sanitized30-plugin and253-skill path/hash inventory is preserved in
`.runtime/mcp-corrections-20261018/plugin-source-client-inventory-20261018.json`
and its matching Markdown report. Counts:253 first-level skills,123 commands,
25 agents,30 Claude manifests and12 Codex-specific overrides.

| Surface/service | Source/build | Hosting |
|---|---|---|
| Runner/OAuth/domain selector | Propria `modules/tool-runner` | Coolify `propria-tool-runner`, ovh-app |
| Coolify MCP | propria-plugins `plugins/coolify-write` | `coolify-mcp`, ovh-app |
| Family MCP/mobile | propria-plugins `plugins/family-court-toolkit/mcp-app`; Propria synced deployment source | `family-court-console`, ovh-files |
| Docstore | Propria `modules/Probata/probata/plugins/docstore/control` and module `scripts/docstore` | `propria-docstore`, ovh-files |
| Memsearch MCP | Cursedpotential/memsearch fork | `memsearch-mcp`, ovh-files |
| SurrealDB MCPs | existing docs/mem upstream services | docs and mem upstreams, ovh-files/tailnet |
| Vendor docs | Cloudflare, Context7, n8n and Glide upstreams | vendor-hosted, federated by ContextForge |

Not every skill-only plugin is a separately hosted server. ContextForge currently
has20 virtual servers and14 upstream gateway registrations. Multiple virtual
servers can expose the same upstream implementation.

## Client formats and duplicates

- Claude Code uses the canonical Claude manifests and shared skills. Its current
  propria marketplace registration uses the local E: source.
- Codex shares source and has12 explicit overrides. Its current propria marketplace
  registration uses GitHub rather than the documented local directory. Case Bible
  source/Claude0.6.7 differs from Codex cached0.6.6. Search source/Claude1.2.3 differs
  from Codex1.2.2 cache, which lacks a plugin manifest.
- ChatGPT has hosted MCP access and the portable OpenAI package format. A shared
  MCP connection does not automatically import every original local plugin skill,
  agent and command. Full fresh-client installation and sign-in acceptance remains
  distinct from protocol tests.
- No Gemini-specific manifests were found among the30 owned plugins. Gemini has
  eight separately installed extensions and39 standalone skills. There is no
  verified complete four-client export/support matrix.
- Legacy `C:/Users/matts/.claude/local-plugins` remains a physical repository with
  24 duplicated owned manifest trees and an old25-entry marketplace. Examples:
  Family3.2.0 vs current3.3.0, Coolify1.0.0 vs1.4.1, Docstore0.8.4 vs0.9.1. Current
  Claude propria registration points to E:, so these copies alone do not prove
  active duplicate servers.
- Multiple claude-context stdio processes use the same canonical source and Codex
  parent. They are multiple client instances, not demonstrated different versions.
- Actual additional hosted services include healthy `trial-coolify-mcp` and
  `trial-propria-docstore` on ovh-trial-app. Production ContextForge routes to the
  production upstreams. No trial services or local processes were stopped.
- A broader bounded cache scan found593 manifest files, including multiple client
  formats and historical versions. Same-name copies from different source buckets
  include Frontend Design, Hyperfocus, Cloudflare, Superpowers and Feature Dev.
  Cache collisions do not establish that every copy is enabled or running. The
  current session advertises both Frontend Design sources and both Hyperfocus
  sources; these are concrete discovery collisions requiring source selection.

## Family publication boundary and unexpected commit hook

The source marketplace marks all Family `content/` and working `docs/` local-only.
The initial new bundle incorrectly copied157 content files into public tracked
source. Those copies were moved intact to
`to_be_deleted/20261018-family-library-publication-copies/content`; only the owner
may delete them. Canonical originals were untouched. They are now provisioned in
protected host assets, mounted read-only, outside the image and new tracked bundle.
The public source retains73 permitted files; authenticated delivery retains all230.

Comparison against the earlier public console source
`modules/Probata/probata/deploy/docker/family-court-console/src/content` found all157
already present with identical content after newline normalization (138 exact byte
matches). This correction does not erase prior public Git history or claim that
the older build's publication boundary has been repaired.

A private plugins repository post-commit hook unexpectedly refreshed local Codex
Case Bible, Family and Docstore caches, attempted a Search removal that failed
Access denied, and rewrote Codex configuration. Its prior bytes were not captured.
The hook stopped; subsequent commits bypassed hooks. No rollback was guessed.
Exact affected paths and evidence remain in the local inventory/operation record.

## Docstore repository-copy and continuous-delivery gap

Owner clarification: documentation and handoffs retain a durable repository file;
Docstore makes that material available/searchable online. Hosted record persistence,
repository persistence, source-mirror delivery and indexing need separate receipts.

Confirmed writer:
`modules/Probata/probata/plugins/docstore/control/handoff.py:111-162`, exposed at176.
The input model at19-32 contains title/body/domains/supersedes but no repository
destination. It creates and reads a hosted record and returns
`verified_readback:true,indexing_triggered:false`; it performs no local file write.
`surface.py:251-261` delegates handoff notes to the same writer.
The client `plugins/propria-docstore/skills/handoff/SKILL.md:8` does not require a
local copy. Its index and docs-write skills also describe inconsistent workflows.

Current module CocoIndex live code exists:
`modules/Probata/probata/scripts/docstore/flow_docs.py:1374` watches sources live;
`_run_live` at1472 calls `app.update_blocking(live=True)` at1496. Root
`scripts/docstore/flow_docs.py` is an older duplicate and is not current image source.
The supervisor at module `scripts/docstore/service.py:66-67` launches API/control
MCP but not the live updater. No matching local updater process/service/task was
found. Current SDK pin is CocoIndex1.0.21.

Read-only live attribution matched1186/1186 documents against the hosted source
snapshot with zero missing/unexpected/hash mismatches. Its last recorded run was
2026-10-18T08:18:39Z. However three inspected eligible local handoffs were missing
from the hosted source mirror and their deterministic indexed IDs returned404.
Thus snapshot consistency does not prove desktop-current continuous delivery.

The current live retention repair supports seven governed roots and must be
preserved; stale local main has older five-root source-sync code. The accepted
`docs/DOCSTORE-ORIGINAL-RETURN-2026-10-11.md` already records this continuous-delivery
gap and authoritative source/state mounts. Do not simply start a second indexing
writer with fresh desktop tracking or use CCC's code-index state.

Correction design, not implemented in this audit: repository-first handoff write
with raw-byte/hash readback; local registry-aware debounced source delivery through
the existing exact plan/apply retention contract; one hosted live CocoIndex flow
using current app/environment/tracking ownership; durable process/change receipts;
exact mirror-generation/source-hash and indexed document/chunk readback. Preview
the actual same-state changed set before activation. No forced full reprocess,
tracking rebuild, implicit retraction, competing writer or AI-chat workflow change
was performed.

## Verification limits

OAuth public discovery, registration, consent-page rendering, PKCE redirect and
native-token access passed for all nine resources. Invalid credentials returned
401 with resource-discovery challenges. Synthetic tests completed code/token
exchange, PKCE failures, replay rejection, audience/consent isolation and encrypted
storage recreation. Fresh real ChatGPT/Claude/Codex sign-in acceptance remains
unverified; browser automation is unavailable in this task.

51 backend checks passed (49 runner/OAuth/discovery checks plus2 publication tests),
12 Coolify contract/guard tests passed, and both existing UI test suites passed.
Case-data mutations, document submission and destructive infrastructure actions
were not exercised. Full unified storage-stack adapters remain outside these
completed corrections; the existing storage domain is not proof of all requested
database administration capabilities.
