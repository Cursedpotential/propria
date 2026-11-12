# Docs retired, rest of repo (2026-11-12)

_Byline: Claude Code · Sonnet · 2026-11-12_

Scope: coverage rows with `all_in_owner_statements_md = yes`, outside `modules/Probata/probata/`, `to_be_deleted/`, `modules/family-court/` and the live Geo Data card docs. Approved by Matt 2026-11-12 15:51.

## Counts

- Coverage rows in scope: 306.
- Excluded without reading (kept by rule): 177 rows. These are AGENTS, README, INDEX, LOG and TODO files, dated receipts and handoffs, ADRs and decision records, generated references (`docs/agents`, `docs/codebase`), saved transcripts, `SKILL.md` runtime skills (`modules/tool-runner/family-library`, Vestigia skill), `original-context` eval outputs, a memsearch journal, `docs/DONORS.md`, `SYSTEM-BOUNDARIES.md`, `SURFACE-DESIGN-CONTRACT.md` and `scripts/`.
- Candidate docs examined (path-referrer check, retired-technology scan, owner-statement spot-check): 129.
- Retired: 10 (9 under the Docstore roots, 1 outside).
- Kept after examination: 119.
- Bytes removed from the live tree (moved to `to_be_deleted/`): 93,290.

## Retired (moved with `git mv`)

| Doc | Why |
|---|---|
| docs/2026-10-02-Propria-current-state.md | October 2 status snapshot built on Weaviate-first routing, Authentik and the Dev/Live gates; replaced by root AGENTS.md and OWNER-RULES.md |
| docs/WORKSPACE-ROUTER-RECONCILIATION-2026-09-13.md | one-time router reconciliation; the routing now lives in the AGENTS.md files |
| docs/planning/workbench-rebuild-20261018/dispatch/U02-H06-UNIT-WORKSPACE-SCOPE-20261028.md | scope brief for the retired "unit" workspace, from a stopped lane |
| docs/planning/unity-duckdb-surreal-buildkit-20261104/SOURCES-PORTAL-DESIGN-RESEARCH-2026-11-05.md | marked retired design guidance by its own header; owner rejected the design |
| docs/planning/unity-duckdb-surreal-buildkit-20261104/SOURCES-DESIGN-RECONCILIATION-2026-11-05.md | historical comparison of a rejected prototype (own header says so) |
| docs/planning/unity-duckdb-surreal-buildkit-20261104/SOURCES-UI-IMPLEMENTATION-2026-11-05.md | task list for the rejected Sources UI; referenced only by the two docs above |
| modules/Consignatio/Intake/docs/SEARCH-SURFACE-DIRECTIVE-2026-09-14.md | Weaviate-era search layout; the search ruling of 2026-10-31 and 2026-11-09 replaced it (quote kept in OWNER-STATEMENTS.md) |
| modules/Consignatio/Intake/docs/PROPOSAL-2026-09-21-SMART-SUGGESTIONS-AGENT.md | proposal, nothing built, only a LOG mention |
| modules/Consignatio/casebible/casebible-coordination/specs/RESTART-0002-bitemporal-graph-rag-ARCH-DRAFT.md | draft for the Postgres/pg_duckdb graph-RAG design that Surreal replaced; only the dated LOG mentions it |
| modules/Consignatio/docs/CODEX-REVIEW-PACKET-2026-09-18-chat-index.md | review packet already marked scope-inverted and superseded by its own correction; Superindex-era |

Bytes: 20,014 + 6,556 + 6,681 + 18,042 + 11,055 + 6,054 + 4,711 + 3,344 + 7,435 + 9,398 = 93,290 (approximate, from file sizes before the move).

Destinations: root `to_be_deleted/docs-retired-20261112/docs/...` and `modules/Consignatio/to_be_deleted/docs-retired-20261112/...`. Retract-list lines added: 9 (`docs/receipts/2026-11-12-docstore-retract-list.txt`); the casebible-coordination draft is not under a Docstore root.

## Statements added to OWNER-STATEMENTS.md

Section "Added 2026-11-12 during doc retirement (rest of repo)": 10 statements the extractor missed, from the Sources UI reconciliation (2026-11-05, four), the October 28 unified buildkit brief, the Intake search directive (2026-09-14), the chat-index packet (2026-09-18, three) and the Vestigia plan (2026-07-25 and 2026-10-02). Commits e6217f0ec and 807ac0c09.

## Kept (reasons by group)

- Referenced from a kept index, code, config or an active doc, or its sibling set is still live: ContainerStudio docs, Intake ARCHITECTURE, DEVELOPMENT, SPACEDRIVE-GATE, XPLORER-FIRST and UNIFIED-WORKBENCH-PLAN, SURFACE-DESIGN-ADOPTION-REGISTER (linked from SURFACE-DESIGN-CONTRACT), DEVBOX-ON-OVH-FILES, retired-tokens MAPPING, docstore-git-sync DESIGN, SMS-DEVICE-GROUPING-PROPOSAL, si-reconciliation (referenced by the container plan and `si_reconcile_*.sql`), worktree-completion EXECUTION-PLAN, vestigia continuation plan (open choices V-7 and V-8 used by the ADR index), VALIDATION_REPORT, wiki plugin pages, LEVEL-2-ARCHITECTURE.
- Still-needed content: 2026-11-09-mcp-one-url-authentik-only (its URL shape and tool-runner removal carry over into the Keycloak plan), the whole unity-conversion-20261109 set (current plans), MEMBERSHIP-API-CONTRACT and MEMBERSHIP-SOURCES-FINDINGS, workbench-rebuild dispatch, evidence and REBUILD-PLAN (about 30 referrers), probata-remediation G14 to G19, donor audits (SurrealFS, Synapse), custody-analysis SHARED-CONTRACT, OPENDATALOADER-SPIKE, reference notes, infrastructure inventories, policy plans of 2026-09-16, Legal-desktop planning and reviews.
- Casebible coordination ledgers (BOARD, TASKS, APPROVALS, AUTONOMY, status/*, other specs, STATUS-2026-09-12): linked from the folder README and the tool inventory, or cross-referenced as records.
- Deferred for Matt: nothing was retired on a "looks old" basis alone.

## Notes

- `docs/planning/2026-11-04-mcp-catalog-cleanup-proposal.md` was left because its `.html` twin is a separate file outside this pass.
- Dangling mentions remain only in dated records, in the LOG and in `docs/reference/shadcn-block-libraries-2026-09-14.md` (references the retired search directive by name; reference doc left alone).
