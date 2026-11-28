# Triage: `Projects/propria-plugins-superindex-20261026` and its two sibling worktrees (read-only, 2026-11-12)

_Byline: Claude Code · Sonnet · 2026-11-12_

Nothing was moved or deleted. Matt decides.

## What it is

- `E:/AI_Workspace/Projects/propria-plugins-superindex-20261026` is **its own full clone** (own `.git` directory, 147 MB with `.test-venv`) of `github.com/Cursedpotential/propria-plugins`. It is not a worktree of `E:/AI_Workspace/plugins`.
- The two siblings are **linked worktrees of this clone** (their `.git` files point into `propria-plugins-superindex-20261026/.git/worktrees/...`):
  - `superindex-deferred-embed-verify-20261027`: detached at `5d3e7ba`.
  - `superindex-search-only-20261027`: branch `fix/superindex-search-only-20261027` at `a50e56b`.
- The main folder is on `fix/superindex-cycle-readback-20261027` at `d503fb5`.

### Why the name

- The reflog has 5 entries: `clone` on 2026-10-26 (from `209509c`, then `main`), then `feat/superindex-independent-20261026` (`0fbfd10`, "own standalone file-search backend in private plugins"), then `fix/superindex-cycle-readback-20261027` (`d503fb5`).
- It was cloned on 2026-10-26 as an isolated workspace for the Superindex-as-standalone-plugin work, which is why it is named after the Superindex.
- It holds "a lot more than superindex" only because it is a full clone of the marketplace: 32 plugin folders, `tools/`, `docs/`, `.claude-plugin/` (with 8 `marketplace.json.bak*` files), `to_be_deleted/`.
- It is a stale snapshot, 37+ commits behind `origin/main`.

## Is anything here not on `origin/main`?

After `git fetch` (`origin/main` = `2918e2f`):

| Branch / ref | Commits not on origin/main |
|---|---|
| `fix/superindex-cycle-readback-20261027` (`d503fb5`) | 0 |
| `fix/superindex-search-only-20261027` (`a50e56b`) | 0 |
| `feat/superindex-independent-20261026` (`0fbfd10`) | 0 |
| detached `5d3e7ba` | 0 (ancestor of origin/main) |
| local `main` | 0 |

- Stashes: none in any of the three.
- Tracked-file differences against origin/main (410 files) are all "origin/main moved on": `plugins/think` (191), `superindex` (108; main later slimmed it from 193 to 120 files), `propria-docstore` (44), `case-bible` (28), and so on. Nothing is local-only.
- `plugins/` vs `E:/AI_Workspace/plugins/plugins`: this clone has `superindex/`, which also exists on origin/main; the canonical checkout additionally has `_stale/` and `scout.html`. No plugin exists only here.
- Working-tree deletions, identical in all three folders and in the canonical checkout: `plugins/claude-never-forgets/UPSTREAM.md` and `plugins/propria-docstore/SOURCE-INTEGRATION-2026-10-07-PORTABLE-SYNC.md`. Both exist on origin/main, so this is working-tree noise, not content to preserve.

## Untracked files (the only things not in git)

Main folder: 11 files plus a tarball. None exists by name in `E:/AI_Workspace/plugins`, in the Propria repo (`git ls-files`), or on origin/main.

| File | What it is |
|---|---|
| `apply_cycle_readback_patch_20261027.py` | One-off patcher for `plugins/superindex/service/src/casebible_index/api.py` (`/index/cycles`). Its effect is committed as `d503fb5` (`api.py` is clean). Obsolete. |
| `ops_build_canary_20261027.sh` | Remote script: unpacks the canary tarball on the VPS and builds a canary Superindex. |
| `ops_catalog_counts_20261027.sh` | Read-only psql counts against the `casebible-pg` container. |
| `ops_diagnostics_20261027.sh` | Disk, docker and `/data` diagnostics on the VPS. |
| `ops_image_function_test_20261027.sh` | OCR/image test inside the `superindex-worker` container. |
| `ops_image_index_quality_20261027.sh` | Queries the Superindex API (100.91.190.107:8082) for image index quality. |
| `ops_index_counts_20261027.sh` | Superindex index counts through its API. |
| `ops_prefix_shapes_20261027.sh` | Prints `INTAKE_IMAGES_ALLOWED_PREFIXES_JSON` from the worker. |
| `ops_readonly_20261027.sh` | Host, mount, docker and storage survey. |
| `ops_receipt_diagnosis_20261027.sh` | Cycle-receipt audit inside the Superindex API container (the `d503fb5` bug). |
| `ops_runtime_test_20261027.sh` | OCR and runtime synthetic tests in the worker. |
| `superindex-canary-20261027.tar.gz` (628 KB, 220 entries) | Tar of the `plugins/superindex` tree shipped to the VPS for the canary build. Rebuildable from commits `d503fb5` / `a50e56b` (not byte-compared). |

That is 10 `ops_*.sh` scripts (the 11th file is the patcher). All are one-off scripts from the 2026-10-27 Superindex work against the old Superindex deployment, which is retired.

Sibling `superindex-search-only-20261027`: 8 untracked scratch files (`boundary_patch_tmp.py`, `boundary_prune_tmp.py`, `boundary_prune_rest_tmp.py`, `fix_heif_test_tmp.py`, `fix_indexer_tests_tmp.py`, `fix_runtime_policy_tmp.py`, `fix_test_indexer_lint_tmp.py`, `remove_atomic_dup_tmp.py`; 0.7 to 10 KB each). Throwaway patch helpers whose results are in commit `a50e56b`. No copies elsewhere.

Sibling `superindex-deferred-embed-verify-20261027`: no untracked files.

Ignored (regenerable): `.test-venv/` (108 MB), `__pycache__`, `.pytest_cache`, `.ruff_cache`, and `plugins/superindex/service/output/` in the main folder (not inspected).

## What would be lost if all three folders were removed

- **Git content: nothing.** Every commit and branch tip is on `origin/main`; no stashes.
- **Exactly these untracked files:** 11 files plus the tarball in the main folder, and 8 `*_tmp.py` in `superindex-search-only-20261027` (20 files, about 650 KB). All are one-off Superindex-era scripts whose effect is committed or whose target is retired.
- Plus regenerable caches and the venv, and the un-inspected `plugins/superindex/service/output/`.

## Removal order constraint

The siblings are linked worktrees of the main folder. Removing the main folder first would orphan them, so remove the siblings first.

## Recommended plan (not executed)

1. Move the 20 untracked files plus the tarball to `E:/AI_Workspace/plugins/to_be_deleted/superindex-20261027/` (about 650 KB). Check `plugins/superindex/service/output/` first.
2. `git worktree remove --force` the two siblings (`--force` because of the deletions and untracked files), then `git worktree prune`.
3. Move the main folder `propria-plugins-superindex-20261026` into quarantine or delete it, per Matt. It is a full clone with nothing unique once step 1 is done.
4. Keep `E:/AI_Workspace/plugins` as the only plugin checkout. It has its own uncommitted changes (`propria-mcp-hub/scripts/hosted_split.py`, `propria-mcp-hub/tests/test_hosted_split.py`, `surrealdb/skills/surrealdb-deployments/SKILL.md`, and deletions under `to_be_deleted/2026-09-28-docstore-alias-commands/`). Outside this triage, but not to be lost.

Matt decides; nothing was executed.

## Not checked

- B2 copies (out of scope).
- Byte-for-byte equality of the tarball with a git tree.
- Contents of `plugins/superindex/service/output/`.
