# Propria

Propria is the owner's integrated evidence, legal, investigation, vault, filesystem-recovery
and application platform. Imported application source shares one Git repository at
`E:/AI_Workspace/Projects/Propria`; module responsibilities and runtime stores remain distinct.

```text
Propria/
├── modules/          Probata, Consignatio/Intake, Advocatio, Vestigia and Family Court
├── design-contract/ shared surface contracts
├── docs/             cross-product decisions, handoffs and receipts
├── docs/blueprint/  Unified API architecture + feature blueprints
├── scripts/          shared source
├── plugins/          application integration source
└── AGENTS.md         current repository and agent contract (folder notes live in each folder's AGENTS.md)
```

**Architecture**: [Unified API Layer](docs/blueprint/architecture.md) — Single entry point (REST + GraphQL + MCP + WebSocket) for all surfaces. See [docs/blueprint/architecture.md](docs/blueprint/architecture.md) and [docs/blueprint/features.md](docs/blueprint/features.md).

**Owner Preference**: "My preference is a unified API. Across all the surfaces."

Read the [product and architecture reference](docs/PROPRIA-PRODUCT-AND-ARCHITECTURE.md) for what the app is and its implemented features.

The application histories were imported on 2026-09-26. The
[migration manifest](docs/monorepo-migration-manifest.json) records current routing;
the [import decision](docs/decisions/2026-09-26-monorepo-import.md) retains the dated
history. The [October 17 architecture reconciliation](docs/ARCHITECTURE-REFERENCE-RECONCILIATION-2026-10-17.md)
documents corrected storage and execution roles. Shared development-tool forks
`memsearch`, `claude-context` and `cocoindex-code` remain separately owned under
`E:/AI_Workspace/plugins/forks/`.

For active work, start with [AGENTS.md](AGENTS.md), the [current reconciliation handoff](docs/DOCUMENTATION-RECONCILIATION-2026-10-11.md) and its [write-ownership ledger](docs/DOCUMENTATION-RECONCILIATION-LEDGER-2026-10-11.md), then the selected module's guidance.

Current Docstore operation and acceptance are in [the original OVH return handoff](docs/DOCSTORE-ORIGINAL-RETURN-2026-10-11.md).

Original sources, private case content and runtime state remain outside published Git source. Formal evidence promotion remains an explicit owner action.

_Byline: Codex · GPT-6 · 2026-10-11; product reference and current owner contracts._

_Routing reconciliation: ChatGPT · GPT-6 Astra · 2026-10-17; current owner handoffs retained._
