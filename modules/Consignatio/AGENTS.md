**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Consignatio — source management

Read the [root guide](../../AGENTS.md) and [shared specification index](../../docs/specifications/00_START_HERE.md) for relevant PRP-002/003/004 requirements. Read the [source-management specification](docs/specifications/source-management.md) for Holdings, Studio, retained Intake and downstream ownership.

- [Cell Studio guide](ContainerStudio/AGENTS.md) — candidate detection, preview, membership, adoption, placement.
- [Intake guide](Intake/AGENTS.md) — retained reader, processing, native source and workspace interfaces.
- [Ownership reconciliation plan](docs/planning/ownership-reconciliation.md) — only when resolving module boundaries or retiring obsolete references.

Never split an original file; keep dependent members together. Detectors only detect. Keep distinct source occurrences, original paths/versions and provenance. No automatic extraction, placement, deletion or formal evidence promotion. Use existing Holdings discovery and shared Platform operations. No separate organizer/catalog, retired service or duplicate workflow.

Follow scoped engineering standards: VPS builds/tests, server-side processing/transfers, explicit paths, one writer per path, no reset/clean/stash or broad staging. Do not place private corpus or credentials in Git. Record verified receipts and actual errors; demo UI is not execution proof. Read only relevant local contracts, schema and code. Archives and dated handoffs are not ordinary active guidance.
