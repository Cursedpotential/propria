# Extract-and-map, slice 1 (Workbench / UI): old docs vs the canonical set

Prepared 2026-11-29. Read-only against `E:\AI_Workspace\Projects\Propria` (branch main, clean at start). ID prefix **WB**.

## How this was produced

- **NESTED DELEGATION: worked (4 subagents).** Four Sonnet subagents did the bulk reading and returned verbatim normative-item lists (`wb-items-A.md` … `wb-items-D.md` in this scratchpad). The fourth was refused at first by the concurrent-agent limit and was relaunched after the others finished.
- I read the whole canonical set named in the brief and did all mapping judgments myself. That set is: root AGENTS, 00_START_HERE, PRP-001…005, standards/engineering, donors/adoption-contract + capability-reconciliation, DONORS, decisions/README, DEAD-PIVOTED, Probata AGENTS/INDEX/specifications/contracts, Consignatio + Intake AGENTS, Studio adoption-and-placement contract, and the UI audit README.
- One gap: I read only the decisions README, not the full bodies of the two 2026-11-27 ADRs. Their content is summarized in PRP-001…003 and decisions/README.
- Rows often group several related lines from one or more files. Where the same item appears in several old files, there is one primary row and the others point to it ("Merged with WB-nnn").

## Totals (245 rows)

| Status | Rows | Distinct items after merging duplicates |
|---|---|---|
| MAPPED | 117 | — |
| SUPERSEDED | 63 | — |
| DEAD | 8 | — |
| UNMAPPED-CURRENT | 51 | 33 |
| CONFLICT | 6 | 4 |

## Canonical files that link into this slice (do not archive without repointing)

- PRP-002 §4 links `docs/design/workspace-system/APPROVAL.md#current-scope-after-the-november-28-ui-review` (the approved visual reference and dark tokens). `tokens.css` says the app's `workspace-tokens.css` "must stay identical". Treat `docs/design/workspace-system/` as an active design artifact, not an archive candidate.
- adoption-contract §7 and `donors/source-integration-audit.md:8` link `docs/planning/vector-viewer-donors-20261123/INVENTORY.md` as the source of the owner's vector-viewer picks.
- The UI audit README links `docs/planning/workbench-rebuild-20261018/DONOR-ADOPTION.csv` and `docs/design/workspace-system/README.md`.
- analysis-schema.md links executable `.surql` files under `docs/planning/intermediate-intelligence-20261113/`. That is outside this slice, but noted.

