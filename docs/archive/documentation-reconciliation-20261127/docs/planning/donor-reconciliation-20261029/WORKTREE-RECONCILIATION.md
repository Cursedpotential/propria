# Existing-work reconciliation

Byline: Codex, 29 October 2026. Read-only source and Git inspection; no integration, deployment or database changes by this audit.

## Inventory coverage

`WORKTREES.json` records all 17 currently registered checkouts, their branch/HEAD, complete dirty-path listings, commits reachable from that HEAD but not main, and paths differing from main. These counts are not the amount of useful missing code: older branches can differ by thousands of paths because main advanced. Never merge or copy such a branch wholesale based on the counts.

`UNREGISTERED-DIRECTORIES.json` records 18 additional retained directories under `_worktrees` and `.claude/worktrees`. Some are caches, transfers or older development-tool work; three retain Git pointers. Their presence is not deletion authorization. Project relevance and unique source still need classification.

## Verified implementation baseline

Main is `410a3915fd613751ee7a7113b8b015a9e81d66d8` at the audit checkpoint. Git ancestry confirms all three owner-supplied implementation checkpoints are already in main:

| Commit | Existing implementation | Reconciliation consequence |
|---|---|---|
| `a41de3f3a` | Fresh SurrealDB context persistence and API | Extend and wire existing code; do not rewrite the store |
| `aba98beab` | Native-source imports and original reopening | Continue its parser/source contracts |
| `3c1e8e01e` | Pinned original byte-range streaming | Reuse exact-version streaming in viewers |

Prior test counts are historical receipts; this audit did not rerun them and does not equate them to deployment.

## Retained implementations requiring reconciliation

| Worktree / commit | Actual retained work | Next reconciliation action |
|---|---|---|
| `wb-sbv-messaging-20261026` / `68e829f6d4c7a7c5c533d0120eeb7662586bcf12` | Brain helpers, Taro exact-generation reader, existing graph-inspector adapter, full donor licenses and focused tests | Compare with recovered main files; keep existing semantics and identify missing API/UI binding |
| Same branch / `4203a5fd1`, `64326b4f6` | Selected original-version reading and SBV bubble presentation | Preserve the stronger reader behavior when composing new workspace routes |
| `wb-unit-workspace-20261028` / `e8f31f132` | Source-selected workspace composition, upload preparation, saved-package reopen, SurrealFS service caller, SBV preview | Comparison remains unfinished; free Ultra task was stopped after exceeding its read budget. Reuse exact retained files, not a rewritten workspace |
| `pivot-surrealfs-runtime-20261028` / `76ae74eaa` | SurrealFS runtime, dependency/config changes, API mount and preparation registration, selected-source binding | Compare complete dependency lock and wiring, not only the four recovered modules |
| `pivot-h04-takeover-20261027` / `e66f83600` | Accepted placement reader, original-pointer projection, revision-bound member reopening | Reconcile ancestry with newer runtime branch; avoid duplicate recovery |
| `propria-surrealfs-unit-projection-20261027` / `25fcda7c5` | Two dirty files: placement bridge and tests | Source bridge is byte-equivalent to the recovered main copy in `git diff --no-index`; no second implementation needed. Retain original dirty work and inspect remaining test/history differences |
| `intake-probata-integration-20261026` / `ee88374fd` | Merged workflow-contract/native metadata continuation | Identify missing native endpoint functionality independently from old verification machinery |
| `wb-workflow-contracts-continuation-20261023` / `dd18a59e8` | Native metadata endpoints plus retained verification artifacts | Preserve useful endpoints; do not restart old harness work merely because it exists |

GitHub and local Git independently confirm `68e829f6d`. Its existence is established; its production deployment is not.

## Preserve the existing graph design

The source-defined graph vocabulary and coverage ledger already exist under `docs/planning/workbench-rebuild-20261018`. The coverage CSV has 37 family rows. Existing disputed relationships are source-linked assertions; donor adaptations must retain those semantics and original locators.

`GRAPH-ROUTING-AND-HINDSIGHT.md` still contains the older Neo4j/Weaviate storage routing. Preserve the vocabulary, provenance, selection and uncertainty requirements while reconciling that routing with the owner's later instruction to use hosted SurrealDB. Do not silently restore old stores or invent a replacement ontology.

## Free-agent execution

Existing path verified: Cursed-WS → Remote Desktop Commander → `devbox-nim.ps1` → `ovh-files-ts` → existing Kasm. Codex 0.160.0 and OpenCode 1.18.34 are installed. No new environment, worktree or container was created.

Initial read-only launcher sessions failed because Kasm could not initialize the shell isolation. They ended; their logs are retained. The existing `-AllowShell` launcher option was then used with explicit report-only/no-write task instructions.

- Ultra free, unit workspace comparison: retry session `01a18ad7-46c8-7591-aded-2f410eb154a5`; actual file-read command events observed.
- Super free, placement/catalog comparison: retry session recorded in `free-placement-retry.events.jsonl`; actual file-read command events observed.

Task prompts, launcher scripts, event logs, stderr and completion codes are in this directory. A started session is not a finished report. No new coding result is claimed from these analysis tasks.

30 October status correction: Super completed but its missing-file assertions were disproved by exact-path reads; Ultra was stopped after 33 commands without a final report. Neither is an active coding worker. `FREE-AGENT-REVIEW.md` qualifies the retained raw outputs. The newer backend commits remain source work, not a verified live package-to-unit deployment.
