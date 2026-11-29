
## Files with no normative content

These files are artifacts or receipts that carry no requirement.

- docs/planning/unity-duckdb-surreal-buildkit-20261104/examples/native-export/conversations.json, note.txt, unrelated-invoice.txt; examples/run-status.json
- docs/planning/unity-duckdb-surreal-buildkit-20261104/scaffold/backend/preview_existing_detector.py, pyproject.toml, src/propria_catalog_ingest/*.py; scaffold/frontend/client.ts, contracts.ts; scaffold/temporal/workflow.go; scripts/validate_kit.py. All are scaffold code. Most were not opened; the reader classified them from SOURCE-MAP.md, scaffold/MAP.md and VERIFICATION.md.
- docs/planning/pivot-surrealfs-20261028/CORRECTION-SOURCE-TEST-MANIFEST.json (machine output)
- docs/planning/probata-remediation-01a1293c-20261011/SOURCE-EVIDENCE.json (machine output; first 1.5 KB only)
- docs/planning/retired-tokens-20261110/codemod.mjs (executed codemod; not opened)
- docs/planning/2026-11-12-docs-move-map.csv (621 classification rows; kind and proposed path only, no decisions)
- docs/planning/vip-exposure-inventory-20261021.json (bulk inventory; first 1.2 KB only); vip-exposure-proposal-20261021.json (machine twin of the .md)
- docs/planning/2026-11-04-mcp-catalog-cleanup-proposal.html (a stale visual subset of the .md; it lacks the 09:19-09:30 decisions; nothing extra)
- docs/canon/ (empty)

## Not read / could not judge

- **Not opened:**
  - docs/monorepo-migration-manifest.json and docs/monorepo-coolify-cutover-2026-09-26.json. The brief lists `MONOREPO-*` in uppercase, so these lowercase files were treated as outside the slice. Projects/AGENTS.md calls `monorepo-migration-manifest.json` "the authoritative transition state", so another slice or the parent should cover it.
  - docs/docstore-source-registry.json (not in the slice pattern).
- **Loose dated planning files outside the listed patterns:** brain-consolidation-plan-20261114.md, json-first-durability-20261114.md and reconciliation-map-20261114.md. None was read; the parent should confirm which slice owns them.
- **Partly read:**
  - probata-remediation-01a1293c-20261011/CODE-REFERENCES.md (53 KB): lines 1-80 plus a keyword grep. It is an index of code-evidence pins E01-E127; only two notes were extracted.
  - The two remediation and pivot evidence JSONs.
- **Could not judge:**
  - ST-332 (DOCUMENTATION-RECONCILIATION-2026-10-11.md:67): "Context_Files ... Direct owner stop remains in force." The lead could not establish what Context_Files is today, or whether the stop still stands.
- **Canonical coverage limits:**
  - The lead did not read these canonical files end to end: donors/adoption-contract.md, donors/capability-reconciliation.md, docs/DONORS.md, the Probata docs INDEX, specifications/intermediate-work-products.md, work-product-capabilities.md, contracts/analysis-schema.md and contracts/intermediate-work-products.md. They were searched by keyword over a concatenated copy (scratchpad canon-all.txt).
  - An UNMAPPED-CURRENT item whose concept lives only in those files could therefore be a false negative. The most exposed rows are ST-171, ST-178 to ST-180, ST-190 and ST-147, which touch behavior_definition and work-product contracts.
  - docs/design/workspace-system/ (README, APPROVAL) was not read. ST-226 and ST-340 may be MAPPED there.
- **Attribution limits:**
  - Rows marked "owner (per doc)" rely on the old document's own attribution. Only the quotes noted "Quote checked" were verified at the source line.
  - The lead read OWNER-RULES.md in full.
  - The 60-day history is self-described assistant paraphrase.
- **Agent-only rows** were statused in row-range groups, not one by one. The ranges point into st-sub-A to st-sub-D.

## Inbound links (affects "safe to archive")

- PRP-002 §8 links docs/blueprint/views.md as the current logical diagram set. It also names blueprint/architecture.md, structure.md and features.md as November 14 snapshots.
- Both 2026-11-27 ADRs route readers to docs/OWNER-RULES.md: Holdings ADR §10 and the documentation ADR's "Existing source routing" section. The documentation ADR also links docs/blueprint/index.md as the current specification index.
- These paths must not be moved without updating those links, whatever their mapping status.
