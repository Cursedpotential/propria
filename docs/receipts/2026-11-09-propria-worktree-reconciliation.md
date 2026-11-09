# Propria worktree reconciliation — inventory and plan (2026-11-09)

> _Byline: Claude Code · Opus 5.5 · 2026-11-09 — read-only inventory; nothing moved, merged or removed._

Status: **executed 2026-11-09 13:07–13:30 EST on Matt's yes ("Yes, run it"; chat-rag onto main: "YES").** What ran is under "Executed" at the end. Two trees stay: `platform-worker` and the memsearch-fork tree (see there).

## Method

- Base: `origin/main` = `85e346c89` (fetched 2026-11-09 ~10:15 EST).
- Registered worktrees: `git worktree list --porcelain`, then per tree branch, HEAD, ahead/behind `origin/main`, `merge-base --is-ancestor`, `git cherry` (patch-equivalent commits), `git status --porcelain`.
- Unregistered folders and loose files in `_worktrees/`: every file (and every member of every `.tar`/`.tgz`) hashed as a Git blob and looked up in the Propria object store. Classes: in `origin/main`'s current tree, in `origin/main` history, anywhere in the object store, or **absent**. Files that differ only by CRLF line endings were re-hashed with LF and counted as present (Windows checkouts). Dependency/cache dirs (`node_modules`, `.venv`, `__pycache__`, `dist`, `build`, `.cache`, `target`) were sized, not hashed. Folder names played no part in the verdict. The CRLF re-hash covered every folder and tar with absent files except `.remember/`, `_transfer/` (members checked separately), `toolkit-inventory-fixtures/` (3 zips) and `wb-u10-private-20261021/` (binary/receipt files), where line endings cannot change the result.
- Only write to the repo during the inventory: `git fetch _worktrees/docstore-cloud-repair-20261104 main` brought `dbfaa0f22`'s objects into the Propria object store via `FETCH_HEAD` for the merge check (no ref created).
- Foreign-repo folders were compared against their own repos (CNF → `E:/AI_Workspace/plugins` `main`; memsearch → `plugins/forks/memsearch` `main`).
- Who is using a tree: Claude session logs since 2026-11-05 (DuckDB), Codex rollouts since 2026-11-02 (DuckDB), and the live session list.
  - Every tree name hit Claude session `720f2507` at 15:13 UTC today: that is the parent session writing this brief, not work in a tree.
  - The Codex hits up to 2026-11-07 02:38 UTC are `external-import-turn-*` rows (an imported transcript), not live Codex work. The last live Codex touch of any tree was 2026-11-05 19:42 UTC.
  - Only one session was running at inventory time ("CLI/MCP access to superindex"), in the main checkout, not in a worktree.
  - **`_worktrees/platform-worker` was used today**: its HEAD is from 09:34 EST and Claude session `ed082ba3` touched it at 09:50 EST while the platform-worker image build was still being verified.

## Counts and sizes

| Group | Items | Approx. size | Content not in Git |
|---|---|---|---|
| A. Unmerged commits to merge after yes | 2 commits in 3 trees | — | 26 files |
| B. Registered trees with nothing of their own, remove after yes | 3 now; platform-worker after its deploy session confirms; chat-ingest and `Propria-wt` after C1; `wt_lock` after C8 | ~540 MB per checkout (two measured) | untracked files already on `main` by hash |
| C. Needs Matt's decision (design, foreign repo, credentials, unique run output) | 8 items | ~85 MB | listed per row |
| D. Orphan copies whose source content is all in Git → `to_be_deleted/` | 11 rows | ~2.1 GB | no source files beyond earlier drafts; the rest is build/test output |
| E. Empty folders | 10 | 0 | 0 |

## A. Unmerged work (merge to `main` after yes)

| Item | Where | Content | Merge check | Proposed action |
|---|---|---|---|---|
| `dbfaa0f22` fix(docstore): preserve complete sync manifests across cloud gateway limits (2026-11-04) | `_worktrees/docstore-cloud-repair-20261104` — a **full nested clone** of `propria` (own `.git`), branch `main`, 1 ahead of its stale origin | 8 files, +346/−13: `scripts/docstore/source_sync.py`, `plugins/docstore/control/release_tools.py`, `tool-runner/{domains.py,docstore-operations.json}` + 4 test files. None of these blobs is in the Propria object store; none of the 4 source files changed on `main` since its parent. | `git merge-tree origin/main dbfaa0f22`: **clean** | Cherry-pick onto `main`, run the tool-runner and docstore tests, push. Then move the clone to `to_be_deleted/` (its other 31 non-Git files are gitignored `.remember` logs). |
| `074bc03a9` Consignatio: chat-rag-surreal, AI chats into a SurrealDB multi-model RAG store (LangChain) (2026-11-04) | `Propria-wt/chat-rag-surreal-langchain` (branch `chat-rag-surreal-langchain`, outside `_worktrees`), and again as the second parent of merge `aba47cc8f` on `codex/chat-ingest-coolify-20261104` | New module `modules/Consignatio/chat-rag-surreal/` (18 files, 1,104 lines) + 7 lines in `Consignatio/docs/LOG.md`. Nothing like it on `main` under any path. | `merge-tree`: one conflict, `Consignatio/docs/LOG.md` only (keep both entries) | **Needs Matt** (see C1): it is a new module, so merging is a design decision, not a reconciliation. One merge settles both trees. |

## B. Registered worktrees fully merged (remove after yes)

| Tree | Branch / HEAD | vs `origin/main` | Dirty | Last touched | Proposed action |
|---|---|---|---|---|---|
| `_worktrees/docs-tailnet-20261105` | detached `fc811b99a` | 0 ahead / 83 behind, merged | clean | 2026-11-05 | `git worktree remove` |
| `_worktrees/native-docstore-oauth-20261105` | detached `5b9a008ac` | 0 / 78, merged | clean | 2026-11-05 | `git worktree remove` |
| `_worktrees/pivot-surrealfs-runtime-20261028` | `codex/pivot-surrealfs-runtime-20261028` `6eaea34e2` | 0 / 619, merged | 2 untracked: `docs/handoffs/HANDOFF-2026-10-28-H04-OWNER-STOP.md`, `filestash_verify_local.py` — **both on `main` byte-identical** | 2026-11-05 | `git worktree remove --force` (untracked files already on `main`), delete branch |
| `_worktrees/platform-worker` | `ops/platform-worker` `3cbb93725` | 0 / 2, merged | clean | **today 09:50 EST** | Remove **only after Matt confirms the platform-worker deploy session is finished.** |
| `_worktrees/chat-ingest-coolify-20261104` | `codex/chat-ingest-coolify-20261104` `aba47cc8f` | 2 ahead (the chat-rag commit + a merge) / 128 behind | 1 untracked dir `docs/planning/unity-duckdb-surreal-buildkit-20261104/`: 35 files identical to `main`, 4 are older versions in `main` history, `TASKS.md` and `VERIFICATION.md` are older drafts (`main` has the completed versions) | 2026-11-05 | Remove after the C1 decision; its only unique content is `074bc03a9`. |

## C. Needs Matt

| # | Item | What is unfinished / unknown | Options |
|---|---|---|---|
| C1 | chat-rag-surreal module (`074bc03a9`, above) | A whole new LangChain + SurrealDB RAG module for AI chats, never on `main`. | (a) merge to `main` as is, (b) keep the branch, retire both checkouts, (c) drop it. In every case `Propria-wt/` is a duplicate of `chat-ingest` and is retired (not `worktree move`d), so nothing stays outside `_worktrees/`. |
| C2 | "folding" Workbench patch — `_worktrees/messenger-narrow-folding.tar` (+ `-folding-test.tar`), 2026-10-12 | 4 files never committed anywhere: `components/entities/finding-group.tsx`, `entities-panel.tsx` edit, `conversations/extractions-view.tsx` edit, `smoke/finding-groups.contract.test.mjs`. `finding-group.tsx` has never existed on `main`. | (a) re-apply onto current Workbench, (b) archive with the other tars. |
| C3 | `_worktrees/memsearch-index-health-20261007` — a **memsearch fork** worktree (branch `fix/shared-index-health-20261007`, merged into fork `main`) | 3 uncommitted deletions of `maintenance-runner.py` (files still on fork `main`); 1 file absent from the fork. Not a Propria tree; memsearch is the other session's lane. | Hand to the memsearch session; move the worktree under `E:/AI_Workspace/plugins/_worktrees` or remove it there. |
| C4 | `_worktrees/cnf-owner-fork`, `_worktrees/cnf-background-20261004` — CNF folders whose `.git` points to `plugins/plugins/claude-never-forgets/.git/worktrees/…`, which no longer exists | Orphans, not worktrees. `cnf-owner-fork` holds 10 small files whose bytes are absent from the plugins repo (`README.md`, `UPSTREAM.md`, `.claude-plugin/plugin.json`, `commands/cnf-consolidate.md`, `hooks/{session_start,stop_cleanup,storage,tool_rejected,user_prompt}.py`, `skills/cnf-recall/SKILL.md`) — possibly the fork Matt wanted kept. `cnf-background` is 556 test-run artefacts already under its own `to_be_deleted/`. | (a) copy `cnf-owner-fork`'s files into the plugins repo, (b) quarantine both. |
| C5 | Credential-shaped files (contents not read or printed) | `_worktrees/wb-u10-private-20261021/admin.dsn`; `_worktrees/toolkit-catalog-registration-20261004/to_be_deleted/catalog-config-tests/dsn-*/test-{0,1,2}.env` (9 files). Never commit. | Quarantine with the folder; Matt decides whether the DSN needs rotation. |
| C6 | `_worktrees/wb-u10-private-20261021` other files | `check-source.py`, `expected-source.json`, `ui-final.tar`, `verification-receipts.tar` (U10 proof bundle, 2026-10-21; absent from Git). | Quarantine as a receipt bundle, or move to `docs/receipts/` (no DSN). |
| C8 | `<Temp>/claude/6a0976a1591d546d/72ab8295-…/scratchpad/wt_lock` — registered worktree inside session `72ab8295`'s scratchpad (CS session), detached `51d6ec2ff`, 0 ahead / 17 behind, merged, last used 2026-11-06 | Its untracked, not-ignored `modules/Probata/probata/.local/` holds 6,146 files (8 MB, U01/U03/U09 run output, newest 2026-11-05). 5,769 of them exist byte-identical in the main checkout's own `.local/`; **377 files under `u03-archive/` and `u03-profiles/` exist nowhere else.** | Copy `.local/` into `to_be_deleted/2026-11-09-worktrees/wt_lock-local/` (or merge the 377 into main's `.local/`), then `git worktree remove --force`. |
| C7 | `_worktrees/.cache/native-*` (2026-11-05 candidate builds) | 418 files absent from Git: build candidates (`candidate*.tar.gz`, `source.tar`, `BASE_COMMIT`, `CANDIDATE_SHA256`) and a Go build cache (`wiki-inventory-go-build`). No source. | Quarantine (default) or delete as cache. |

## D. Orphan copies — all source content is in Git (→ `to_be_deleted/` after yes)

| Folder / files | Size | Hash result (after CRLF normalisation) | Note |
|---|---|---|---|
| `cp-3c-20261105/` | ~465 MB | 18,986 files, **0 absent** | full repo copy, session `72ab8295` |
| `superindex-messages-lane/` | ~451 MB | 14,615 files, **0 absent** | full repo copy, 2026-10-26 |
| `baseline-originmain/` | 6 MB | 606 files, 0 absent | |
| `probata-pytest-collection/` | ~557 MB (373 MB `.venv` etc.) | 7,760 files; 42 absent = pytest HTML/JSON reports, `egg-info`, a `uv.lock`, an audit `jsonl` | 2026-09-26 |
| `d03-temp/` | 315 MB | 313 MB is a `uv-cache`; rest = gitleaks JSON reports, 3 backups of a doc now at `modules/Consignatio/Intake/docs/receipts/D03-OCR-LITERAL-2026-09-23.md` | gitleaks reports may quote secrets — never commit |
| `d03-gitleaks-8.30.0/` | 31 MB | gitleaks binary + zip | tool download |
| `_transfer/` | 0.1 MB | 3 patch tarballs + commit message; patch 3 landed as `d7062f666`, patches 1–2 are earlier drafts of it | |
| 25 `.tar` files at `_worktrees/` root | ~230 MB | 0 absent, except C2 and the drafts below | `single-case-workbench-*-pass1/2/3` differ in bytes but all members are in Git |
| draft tars `package-canonical-web*.tar`, `package-operation-status.tar`, `messenger-narrow-status.tar`, `-bff-metadata-test.tar`, `wb-u10-delta1/2.tar` | <1 MB | absent members are earlier drafts of files that are on `main` today (`package-retry.tsx`, `context-package-review.ts`, `use-conversation-actions.ts`, `bulk-review-panel.tsx`, `test_bulk_review.py`, …) | |
| loose scripts/logs at `_worktrees/` root (`cs_*.py/.sh/.ps1/.out`, `placement-check.sh`, `smoke.log`, `todo_block.md`, `COMPACT-SUMMARY-2026-09-26.md`, `.claude-md-*.md`, `.consignatio-claudemd-*.md`, `probata-openlist-consignatio-2026-09-26.patch`, `.remember/`, `toolkit-inventory-fixtures/`) | <1 MB | 39 small files absent from Git (one-off scripts and their output, 2026-09-26 to 2026-11-04); 8 others (`finish_cutover.sh`, `fold_modules.sh`, `wt-audit-*.md`, …) are on `main` | Quarantine, not delete. |
| `cnf-background-20261004/` | 1.5 MB | test-run artefacts | see C4 |

## E. Empty folders (checked with `ls -A`)

`catalog-port-5433`, `cp-baseline-20261105`, `cs-review-ro`, `docstore-mcp2-fix`, `push-agents-docs-20261030`, `push-ci-20261030`, `push-others-20261030`, `setup-scripts-push`, `superindex-log-20261026`, `wb-u01-source-units-20261024` → `rmdir` after yes.

## Execution order once approved

1. Cherry-pick `dbfaa0f22` onto `main`, test, push (explicit paths only).
2. Apply Matt's C1 decision for chat-rag-surreal (merge resolving `LOG.md` by keeping both entries, or leave it on its branch).
3. Before each removal, run `git -C <tree> status --porcelain --ignored` and list what would go: `git worktree remove` deletes gitignored files (`.env`, `.remember/`, caches) without asking. Anything not reproducible is copied to quarantine first. Then `git worktree remove` the group B trees (platform-worker last, after its deploy session confirms), then `git worktree remove` `Propria-wt/chat-rag-surreal-langchain` and `chat-ingest`, then `git worktree prune`.
4. Move group C/D items to `E:/AI_Workspace/Projects/Propria/to_be_deleted/2026-11-09-worktrees/` (same relative names). Nothing is hard-deleted; only Matt deletes from quarantine. (Owner rule: archives go to B2 rather than staying on a server; this is the desktop repo, so Matt chooses whether the quarantine goes to B2 after review.)
5. Local branches stay after their trees go (`codex/chat-ingest-coolify-20261104`, `codex/pivot-surrealfs-runtime-20261028`, `ops/platform-worker`, `chat-rag-surreal-langchain`) until Matt says to delete them.
6. Done when `git worktree list` equals the folders under `_worktrees/` plus `main`, and `_worktrees/` holds only live worktrees.

## Executed (2026-11-09, Claude Code · Opus 5.5)

- **On `main`:** `094b00663` (cherry-pick of `dbfaa0f22`, docstore sync manifests) and `22b864e76` (merge of `074bc03a9`, chat-rag-surreal; `LOG.md` keeps both entries). Pushed; the main checkout was fast-forwarded to `22b864e76`.
  - Tests on this desktop: tool-runner `test_domains.py test_operation_routes.py` 43 OK. The 5 new `test_source_sync_receipts.py` tests pass once file writes use LF; they fail on Windows only because `Path.write_text` writes CRLF. `plugins/docstore/control/tests/test_source_root_tools.py` fails on `main` before and after the pick for environment reasons (`governance` / `httpx2` not importable in either the Probata venv or the plugin's own `uv` env); the 3 new tests fail the same way. Not proven green; needs a Linux run.
  - chat-rag-surreal: all 12 Python files compile. Not built or deployed.
- **Worktrees removed:** `docs-tailnet-20261105`, `native-docstore-oauth-20261105`, `pivot-surrealfs-runtime-20261028`, `chat-ingest-coolify-20261104`, `Propria-wt/chat-rag-surreal-langchain` (and the empty `Propria-wt/` folder), plus the temporary `cherry-dbfaa0f22-20261109`. `git worktree prune` run. Local branches kept.
  - Before removal, ignored and untracked files were listed: `chat-rag-surreal/.env` and `.cache/` were copied to quarantine (byte-checked); the 105 MB `.venv` and `.ruff_cache` dirs were dropped as rebuildable; `chat-ingest`'s buildkit drafts were copied to quarantine.
- **`wt_lock` (C8): done**, by the Muse-audit session (`local_ad65c530`) on Matt's approval of the merge route (13:12 EST). Its 377 unique U03 run-output files were copied into the main checkout's `modules/Probata/probata/.local/` at the same paths with no collisions (6,262 → 6,639 files; a hash check shows all 6,146 source files exist in main). The one ignored file unique to `wt_lock`, `data/content_store/audit/tool-executions.jsonl` (3 KB), was copied to main as `data/content_store/audit/tool-executions.wt_lock.jsonl` (hash matches). Then `git worktree remove --force`. The files are run output, not code.
- **Quarantined:** 92 items moved (same-volume rename) from `_worktrees/` to `to_be_deleted/2026-11-09-worktrees/` (gitignored): every group C and D folder, tar and loose file, including the `docstore-cloud-repair` clone, `cnf-owner-fork`, `cnf-background`, `wb-u10-private` and `toolkit-catalog-registration` (credential-shaped files inside, not opened). Nothing hard-deleted.
- **Empty folders removed:** the 10 in group E.
- **Still in `_worktrees/`:**
  - `platform-worker`: removed with `git worktree remove` at 13:37 EST on Matt's yes (branch `ops/platform-worker` merged, kept). The empty folder stays because a running process still holds it (`rmdir`: device busy); remove it once that process ends. **Loss:** the removal also deleted two gitignored items that had been listed but not yet copied: `.cnf/` (that worktree's CNF memory store, built from session `ed082ba3`'s events) and `docs/COMPACT-SUMMARY-2026-11-09.md`. The summary's text was recovered from session `ed082ba3`'s transcript (compaction 2026-11-09T15:46:12Z) into `to_be_deleted/2026-11-09-worktrees/platform-worker/docs/COMPACT-SUMMARY-2026-11-09.recovered-from-transcript.md`; it is the same summary, not a byte copy. The `.cnf/` store is not recoverable; its source transcript remains.
  - `memsearch-index-health-20261007`: a memsearch-fork worktree (3 uncommitted deletions); handed to the memsearch session. Not a Propria tree.
- `git worktree list` now shows only `main`; `_worktrees/` holds the memsearch-fork tree and the empty, still-locked `platform-worker` folder.
