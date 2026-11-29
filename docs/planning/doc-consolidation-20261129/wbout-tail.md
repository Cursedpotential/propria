
## Archive readiness per directory

| Directory | Unmapped / conflict left | Safe to archive? |
|---|---|---|
| planning/workbench-rebuild-20261018/ | WB-003, 005, 006, 007, 010, 013, 028, 029, 056, 150, 153, 155, 222 (+ merged duplicates) | **No.** Also linked from the UI audit (DONOR-ADOPTION.csv). |
| planning/workbench-review-20261122/ | WB-304, the same conflict as WB-597 | Yes, once WB-597 is recorded. Nothing else is unmapped. |
| planning/sources-screen-20261120/ | WB-324, 329, 332 | **No** |
| design/workspace-system/ | WB-364, 365, 371 | **No.** It is an active, linked design artifact. |
| planning/context-card-20261113/ | WB-503, 505; conflict WB-504 | **No** |
| planning/intake-to-view-20261031/ | WB-524, 527, 528, 529, 530, 539, 544; conflicts WB-536, 540 | **No** |
| planning/container-studio-20261101/ | WB-566 | **No** (one item) |
| planning/container-studio-20261104/ | WB-587, 589, 595, 596; conflict WB-597 | **No** |
| planning/copy-quality-20261123/ | WB-642 (two open questions to the owner) | Yes, once WB-642 is logged in Stele TASK-24. |
| planning/vector-viewer-donors-20261123/ | none | Content is fully mapped, but two canonical files link the path. Repoint them first. |
| planning/worktree-completion-20261018/ | conflict WB-663 (Context_Files stop) | Yes, once the owner says whether the Context_Files stop still applies. |

## Files with no normative content

- planning/workbench-rebuild-20261018/: `.gitattributes`; `MANIFEST.json`; `VALIDATION.json`; `AI-CONSOLIDATION-RECEIPT.json`; `DOCSTORE-RECEIPT.json`; `GRAPH-ROUTING-HINDSIGHT-RECEIPT.json`; `REVIEW-MARKS-RECEIPT.json`; `PORTABLE-MASTER-RECEIPT.json`; `LOCAL-COPY-RECEIPT.json`; `SOURCE-READBACK.json`; `schema/VALIDATION.json`; `evidence/ARCHIVED-RUN-OUTPUT.md`; `dispatch/ARCHIVED-RUN-OUTPUT.md`; `revisions/ARCHIVED-RUN-OUTPUT.md`; `evidence/releases/20261024-97040bc3a/*.log` (artifact); `schema/examples/**` (synthetic fixtures); `schema/validate_template.py` (tool); the status-only dispatch checkpoints (SUPERVISION-CHECKPOINT-20261021-0849, -0851, 20261026T1703Z)
- planning/workbench-review-20261122/survey-live/** (machine page captures)
- planning/sources-screen-20261120/screenshots/** (artifact)
- design/workspace-system/: `assets/approved-workspace.png` (the reference image itself; linked as canonical, keep it); `validation-report.json`; `verify-package.py`; `.remember/**` (agent tool state; it should not be in docs at all)
- planning/worktree-completion-20261018/: `BRANCH-REGISTER.csv`, `WORKTREE-REGISTER.csv`, `PATCH-EQUIVALENCE.csv`, `DELIVERY-RECEIPT.json`, `DELIVERY-RECEIPT-GENERATION-1.json`, `EVIDENCE-MANIFEST.json`, `EVIDENCE-MANIFEST-REFRESH-1105.json` (machine registers)
- planning/container-studio-20261104/SMS-DEVICE-GROUPING-PROPOSAL-2026-11-05.md lines 61-274 (per-file data assignments)

## Not read / could not judge

- `workbench-rebuild-20261018/revisions/**` (about 45 files): earlier snapshots of MANIFEST/ACCEPTANCE/COMPLAINT-RESOLUTION/DONOR-ADOPTION/VALIDATION. They were not read, on the assumption that the current files supersede them. That assumption was not verified row by row.
- `workbench-rebuild-20261018/references/graph-vocabulary.json` (JSON twin of the .md) and `schema/portable-master.schema.json`. The extractor parsed the latter's content via DOCSTORE-SCHEMA.md.
- `references/graph-vocabulary.md:225-1093`: the 37 family bodies were grouped as one item (WB-150), not enumerated edge by edge. An edge-level crosswalk is the remaining work there.
- `evidence/evidence-gallery.html`, evidence screenshots and click-sequence CSVs.
- Files cited by the dispatch documents but absent from the directory: BATCH-CONTROL.json, SUPERVISION-STATE.json, UNIFIED-TOOLSET-20261028.json, U02-H06-UNIT-WORKSPACE-SCOPE-20261028.md, U11-ISOLATED-U05-SQL-HELPER-PREPARATION-SCOPE-20261026.md, U11-ACTIVATION-20261025.json. Rules that exist only there are not captured.
- External documents quoted inside the slice but not opened: OWNER-RULES.md, OWNER-ANSWERS-20261116.md, CHUNKS.md, ADR-0060/0062/0101, docs/AS-LIVED-HINDSIGHT-USE-CASE.md, `05-graph-adviser-rev.md`, Graph_Semantics.md. Several UNMAPPED judgments (WB-150, WB-049, WB-324) depend on what these say.
- Outside the canonical list but possibly already carrying some UNMAPPED items: `docs/agents-md-restructure/propria-workflow.md` / `propria-environment.md` (WB-028, WB-329), `modules/Probata/probata/docs/CONVENTIONS.md` (WB-529), and the Workbench module AGENTS. I did not check them. If they carry an item, it becomes MAPPED there.
- Owner-attribution caveat: most owner items in workbench-rebuild come from Codex-written documents ("owner (attributed)"). Only `OWNER-CORRECTION-20261029-FRESH-ACTIVE-CATALOG.md:6-7` and a few quoted fragments are raw owner text. Verify the exact wording in Engram or the transcripts before promoting.
