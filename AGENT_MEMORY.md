---
scope: E:/AI_Workspace/Projects/Propria
status: current
verified_at: 2026-10-11
authority:
  - AGENTS.md
  - docs/monorepo-migration-manifest.json
  - docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md
contains_secrets: false
---

# Propria Memory Router

For product scope and implemented features, read [the concise product reference](docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md).

For current Docstore routing and acceptance, read [the original OVH return handoff](docs/DOCSTORE-ORIGINAL-RETURN-2026-10-11.md). The five reconciliation documents remain dated records; current owner handoffs govern active lanes.

The [October 17 architecture reference reconciliation](docs/ARCHITECTURE-REFERENCE-RECONCILIATION-2026-10-17.md)
and [Probata canon](modules/Probata/probata/docs/PROJECT_CANON.md) record the current
storage, execution and context-processing boundaries. They reconcile existing
owner decisions; newer scoped owner instructions and acceptance receipts retain
their authority. This routing amendment does not certify runtime health.

Read root `AGENTS.md`, the current reconciliation handoff and the latest scoped owner
conversation before searching. Select the relevant module and descend through its
`AGENTS.md` / `AGENT_MEMORY.md`; exact-file context is loaded only for owned paths.

## Current routes — verified 2026-10-11

| Work | Module / source | Git boundary |
|---|---|---|
| Indicia Probata / Sources / Proffer / Workbench | `modules/Probata/probata/` | Propria root |
| Case Vault / Case Bible / Intake | `modules/Consignatio/` | Propria root |
| Advocatio legal workdesk | `modules/Legal-desktop/` | Propria root |
| Vestigia / former TraceIQ Rebuild | `modules/vestigia-geodata_processor/vestigia/` | Propria root |
| Mobile Family Court / shared toolkit | `modules/FL-MCP/`, Probata console and Advocatio contracts | Propria root |
| Active chat owners and status | `docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md` | Documentation snapshot |

Run `git rev-parse --show-toplevel` from the actual target before staging; linked worktrees
report their own checkout path while sharing the monorepo history. Use explicit paths and
preserve unrelated dirty work. External development-tool forks remain outside this repository.

The shared development tools `memsearch`, `claude-context` and `cocoindex-code`
remain separately owned under `E:/AI_Workspace/plugins/forks/`. The root routing
table includes the imported application forks and source-only build crew.

`docs/` junctions and `docs/docstore-source-registry.json` declare seven Docstore identities;
source path resolution is not indexing or Windows-delivery proof. Use supported hosted tools,
read related updates before writes and retain exact revision/hash readback. CCC, Docstore,
filesystem Intake, analytical stores and formal evidence retain distinct state and authority.

The [CCC / Intake / Docstore boundary contract](SYSTEM-BOUNDARIES.md) governs their
separate indexing, tracking, configuration and target ownership. Private
`docs/.docstore/` credentials and runtime state are not publishable source.

Context_Files remains stopped. Plans for Case Vault placement, native AI processing and
AI-to-legal adoption must be read with their own status and owner. Raw AI chats may use the
authorized direct Weaviate route; PostgreSQL remains canonical for selected application/fact
records and evidence where applicable. Searchability does not imply acceptance or promotion.

Historical path and pre-import instructions are preserved in Git and local originals at
`.reconciliation/documentation-20261011/`; they are not current execution directions.
See dated migration decisions rather than recreating a retired child repository.

Byline: Codex · GPT-6 · 2026-10-11.

Routing reconciliation: ChatGPT · GPT-6 Astra · 2026-10-17; preserves the current
owner handoffs and applies the published architecture-reference correction.
