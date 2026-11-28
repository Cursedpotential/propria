# Worktree completion and replacement plan — 2026-10-18

Byline: Codex / GPT-6 / 2026-10-18. Owner: chat `01a14f41-1902-7521-8aeb-a3b3762604e2`.

The owner's 10:49 EDT direction is to **keep unfinished worktrees registered**, determine whether their work has been superseded or replaced, and plan completion. The explicit follow-up choice was: “Keep unfinished worktrees registered; remove only verified merged work.” This pass changes documentation only. It does not execute the implementation queues, resume Context_Files, or make additional cleanup changes.

## What is verified

The audit covers every one of the **185 currently registered checkouts**: the primary checkout and 184 linked worktrees. It also covers **249 branch references**, comprising 187 local branches and 62 origin branches, excluding symbolic origin/HEAD. The fetch and comparison base is `origin/main` at `7d9727a46b3ece1f3dbee31991f3942f636eb042`. All 185 status/HEAD checks completed without an audit error.

| Committed work at the recorded worktree tip | Checkouts | Meaning |
|---|---:|---|
| Actual ancestor of current origin/main | 60 | Its committed history is included in main. Pending local changes remain separate. |
| All non-merge patches match main under other commit IDs | 35 | Do not redo those committed patches. Stable patch equivalence is not live product acceptance. |
| Other patches remain outside main | 90 | Includes the primary checkout, newer release/PR work, and work needing a requirements comparison. This is not a count of 90 required new implementations. |

The 35 patch-equivalent checkouts represent 34 distinct tips. Across those and the partially integrated histories, **114 old commits were independently matched to exact main commits by stable patch ID**. The pairs are in [PATCH-EQUIVALENCE.csv](PATCH-EQUIVALENCE.csv).

Additional targeted comparisons prove that nine commits across three placement branches are equivalent to the R5 integration branch, and the Family-domain commit is equivalent to the newer MCP corrections branch. Ancestry separately proves fourteen other checkouts are contained in later branches. Their committed work can be taken from the recorded successors; their pending files still require review.

| Completion disposition | Checkouts |
|---|---:|
| Committed work already in main; clean | 15 |
| Committed work already in main; local changes require review | 77 |
| Committed work covered by a newer branch; clean | 13 |
| Committed work covered by a newer branch; local changes require review | 5 |
| Unique work associated with a current open PR | 4 |
| Other unique work needing a current-requirement comparison | 67 |
| Inspection checkouts with no Git index | 3 |
| Primary shared main checkout requiring reconciliation | 1 |

These are exclusive planning dispositions, not feature-completion verdicts. The index-less inspection checkouts also have committed tips included in main. All **133 dirty checkouts** retain their current files and registration. Of the pending file versions, 186 match main exactly or after CRLF normalization, and another 14 match inspected successor branches. Unmatched paths can be source, receipts, temporary transports or private material; no automatic publication or disposal is implied.

## Use the registers

- [WORKTREE-REGISTER.csv](WORKTREE-REGISTER.csv): one row per checkout, with exact path/branch/HEAD, lane, priority, committed evidence, pending-file counts, successor refs and pinned tips, PR state/base, deployment reference, next action, completion check, and private evidence locator.
- [BRANCH-REGISTER.csv](BRANCH-REGISTER.csv): every local/origin branch reference, counterpart tip, local/remote mismatch, PR/deployment protection, associated worktree IDs, and next action. Fifty-two reference rows have no branch-named checkout; they are not silently omitted. Twenty-four reference rows, representing twelve local/remote branch pairs, have different tips.
- [COMPLETION-QUEUE.csv](COMPLETION-QUEUE.csv): fourteen routed lanes with worktree IDs, current owner route, next action and concrete acceptance. Owner routes identify an existing chat/product responsibility; they are not new assignments or messages.
- [REPLACEMENT-ASSESSMENT.md](REPLACEMENT-ASSESSMENT.md): verified replacements, current sequencing decisions, and explicit unknowns.
- [EXECUTION-PLAN.md](EXECUTION-PLAN.md): dependency order and the procedure for completing only missing behavior.

The private source evidence is retained at `E:/AI_Workspace/Projects/Propria/to_be_deleted/git-cleanup-20261018-0944/`. `completion-audit.json` contains per-file status and comparisons, `completion-heads.json`/`extra-heads.json` contain commit evidence, `completion-branches.json` covers branch-only tips, `successor-comparisons.json` records exact pending-file matches, and `targeted-replacement-checks.json` records the focused checks. These private artifacts can contain local filenames and recovery configuration; they are not copied into public documentation.

## Current authority and supersession

The [October18 Workbench handoff](../workbench-rebuild-20261018/HANDOFF.md), independently read back as governed `document:sxgh7n03jvs2wwe2oa17`, replaces the older Workbench implementation sequence while preserving prior evidence. Its 09:48 EDT owner clarification requires an initial original-file hash for all sources, distinct from full custody after analysis and explicit approval. Do not propagate the older October8 no-hashing wording as an absolute current requirement. AI bodies remain outside PostgreSQL human-message normalization and always remain context. During final verification the Workbench owner updated the local plan with the [10:55–11:00 EDT graph/timeline correction](../workbench-rebuild-20261018/GRAPH-ROUTING-AND-HINDSIGHT.md): broad Neo4j extraction/inspection, optional focused Surreal curation through persistent selection and a final cross-source page, a quick Hindsight revisit mark, and core Timesketch timeline creation alongside AI R1. That newer scoped correction governs the earlier handoff's narrower graph description. Its concurrent source-version change is explicitly recorded in the refreshed evidence manifest.

The [October17 architecture reconciliation](../../ARCHITECTURE-REFERENCE-RECONCILIATION-2026-10-17.md) supplies current architecture, while newer scoped owner decisions prevail. Go/Temporal tool execution, n8n bounded integrations, Weaviate, PostgreSQL, Neo4j and governed Surreal analysis retain their distinct roles. Current Workbench inspection must not acquire the later as-lived analysis controls merely because older branches contain them.

The [October11 reconciliation](../../DOCUMENTATION-RECONCILIATION-2026-10-11.md) and [ownership ledger](../../DOCUMENTATION-RECONCILIATION-LEDGER-2026-10-11.md) route older source-placement, Case Vault, legal and analysis work. Their dates matter. Current owner conversations were also read for Workbench, MCP integration, remediation and Jev evaluation. G20-G23 approved planning changes and G24's ongoing catalog-reader investigation belong to [the remediation lane](../probata-remediation-01a1293c-20261011/); this audit does not decide its unresolved bindings.

The existing Context_Files owner stop remains in force. Inspecting and planning its retained code does not resume execution. Paid evaluation, original-source movement, live case mutation and evidence admission retain their separate scopes.

## Limits and delivery state

Git ancestry, patch equivalence, exact file matches and PR metadata were verified. Product tests, deployments, actual user journeys and durable application readbacks were not rerun in this planning pass. Content-based replacement of the 67 unresolved unique-work checkouts remains a planned lane review, not a verified supersession claim. Closed PRs and commit inclusion alone do not establish that a feature works today.

No branch, worktree registration, application file, index, service or deployment was modified by this audit. `git fetch origin` refreshed remote observations. Planning files are saved locally in the repository and remain uncommitted/unpushed. Governed Docstore capture and its exact readback are recorded in `DELIVERY-RECEIPT.json` if successful; capture does not prove indexing or automated source delivery.
