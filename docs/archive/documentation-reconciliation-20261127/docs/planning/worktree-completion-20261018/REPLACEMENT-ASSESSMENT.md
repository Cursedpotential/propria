# Verified replacement and supersession assessment

Byline: Codex / GPT-6 / 2026-10-18. Evidence base: `origin/main` `7d9727a46b3ece1f3dbee31991f3942f636eb042` and saved local/origin refs. Every retained checkout remains registered.

## Proven code relationships

| Older work | Verified later location | Consequence and remaining work |
|---|---|---|
| 35 checkouts / 34 distinct tips, including classifier-evaluation, screenshot-app/search, original toolkit UI, toolkit working catalog, portable Docstore and iMessage Proffer routing | Stable patch matches on main. [PATCH-EQUIVALENCE.csv](PATCH-EQUIVALENCE.csv) supplies exact old/main commit pairs. | Reimplementation of those committed patches is unnecessary. Pending local changes and actual feature acceptance require their own checks. |
| Runner `2c9fc2930e730cdab8a39fe174b3e3e8c6e335b9` and domain selector `4f2c1c67edcb434db41011ec916a7ebfe6dad676` | Both are ancestors of `origin/codex/mcp-corrections-20261018`, captured at `b5634e2ce2ba67fc6802ab6c1e523fe1becb9fc0` | Continue correction/integration at PR20. Preserve the old selector checkout's 28 untracked files for receipt/helper review. Do not discard them because its commits are contained. |
| `codex/family-domain-20261018` | Its one outstanding patch is equivalent to a patch in the same MCP corrections branch | Treat the isolated Family change as integrated in the successor. Verify full tools/resources/prompts/private-assets behavior through the current connection. |
| `codex/placement-catalog-20261011` | Three of three outstanding patches equivalent to `codex/probata-placement-g01-g07-20261011` | Do not reimplement the catalog guards. Its pending `placement/admission.go`, `contracts.go` and `workflow.go` bytes also match R5 exactly. Missing tracked files still need checkout-state review. |
| `codex/placement-engine-20261011` and `codex/placement-sources-20261011` | Respectively four of four and two of two outstanding patches equivalent to the same R5 integration branch | Complete integration/live acceptance from R5; do not independently finish three obsolete source implementations. |
| Local Workbench unit workspace `7705a0b45262eb3501a7733de1c9c737bbe44e75` | Remote PR17 head `884ac314b47bb9330b3e876f7eab86f0773719ec` contains four more commits | The newer work adds original-unit/media integration and retained-source field/message-context comparison. Evaluate from the remote head before any new feature work. No local checkout was advanced here. |
| Six pending file versions in `workbench-sms-viewer-20261011` | Exact matches in current operator-repair and unit-workspace branches | Those files do not need another port. Remaining files in the 222-path dirty listing remain unresolved; matching six files does not supersede the whole checkout. |
| Old Super Index auto-cycle dependency files | `pyproject.toml` after CRLF normalization and exact `uv.lock` match current proffer-superindex runtime branch | Reuse those dependency versions. Other old automatic-cycle source edits remain unverified and must not be swept away. |

Focused proof is in private `targeted-replacement-checks.json`; per-file matches are in `successor-comparisons.json`. Containing branch tips and patch pair IDs are pinned in the registers. These establish code relationships, not preservation of every original behavioral intent after later edits.

## PR state that can otherwise mislead cleanup

- [PR15](https://github.com/Cursedpotential/propria/pull/15) is merged **into the operator integration branch**. Its merge commit `7eb2981bfb72b2f1341c56aad14a4d6052878769` is not an ancestor of current main, but is an ancestor of current PR17. “Merged” does not mean it is safe to assume main has that feature.
- [PR9](https://github.com/Cursedpotential/propria/pull/9) merged an earlier operator-repair revision. [PR13](https://github.com/Cursedpotential/propria/pull/13) is open for later work on the reused branch. Never retire it merely because a prior PR with the same branch name merged.
- [PR20](https://github.com/Cursedpotential/propria/pull/20) and [PR18](https://github.com/Cursedpotential/propria/pull/18) target the domain-selector branch, not main. Their unique sibling changes need a bounded union/parity check before the integrated correction becomes a main change.
- [PR17](https://github.com/Cursedpotential/propria/pull/17) targets the operator integration branch. [PR14](https://github.com/Cursedpotential/propria/pull/14) holds worker/runtime integration. Evaluate the backend/frontend/runtime dependency set together before calling a user workflow complete.

## Design and sequence supersession

The [October18 Workbench handoff](../workbench-rebuild-20261018/HANDOFF.md) explicitly says its local plan replaces old implementation sequencing. It preserves historical evidence and does not claim an application fix. The subsequent [10:55–11:00 EDT owner correction](../workbench-rebuild-20261018/GRAPH-ROUTING-AND-HINDSIGHT.md), incorporated while this audit was running, adds broad Neo4j graph retention/inspection before focused optional Surreal curation, cross-source selection and a final curation page, the quick Hindsight revisit mark, and core Timesketch timeline creation alongside AI R1. Current R4 uses the existing Timesketch fork and native viewers; R5 includes Neo4j projections/inspection and selected Surreal analysis. R2 bulk workspace, R3 attribution and R6 recovery/acceptance remain current. Earlier source hashes remain dated evidence, not frozen authority over that newer correction.

Older fixed UI layouts, normalized-AI-only extractors, and intake/review as-lived analysis-mode controls must be evaluated against those current requirements. This is a compatibility review, not blanket permission to delete old capabilities. Preserve reusable parsers/viewers, existing three selectable extraction tools, original assets and source locators. The quick Hindsight revisit annotation belongs in current Review; full as-lived analysis remains separately owned. Broad machine graph candidates are retained in the appropriate Neo4j lanes without a per-edge or Surreal-selection gate; selected Surreal inclusion has its own exact-version receipt.

The latest MCP owner conversation reports deployment/read checks for OAuth onboarding, Family forwarding, skill discovery and Coolify reads; those are owner-lane reported receipts, not live checks repeated here. Its Docstore finding remains open: the existing module CocoIndex watcher exists, but repository-to-hosted delivery/updater startup is incomplete. Thus old Docstore portable/auth/source-retention commits being present does not establish current continuous delivery.

## What is not yet established

1. The 67 unique-work checkouts not covered by main or a verified successor still need a requirement-level comparison. Each has an exact commit/path evidence record and a routed queue entry. Commit uniqueness alone proves neither necessity nor obsolescence.
2. Unmatched uncommitted files can contain useful fixes or only test/transport/receipt material. The 25 files larger than 8 MiB were not read for the byte comparison. Private and large files require explicit bounded handling in their existing lane.
3. Three registered inspection checkouts lack an index: `docstore-repair-review-20261011`, `restoration-capability-review-20261005`, and `tested-chunker-map-20261007`. Their bulk staged-deletion listings do not represent thousands of features to implement. Retain them while inspecting actual retained notes/files.
4. Current deployment acceptance is separate from source inclusion. Do not infer deployed schema, worker registration, index coverage or saved user-facing behavior from this Git audit.

All unresolved items remain registered and appear in [WORKTREE-REGISTER.csv](WORKTREE-REGISTER.csv). No row is marked semantically superseded solely because of its name, date, age, merged PR label or matching file subset.
