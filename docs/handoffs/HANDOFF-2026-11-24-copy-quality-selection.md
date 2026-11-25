# HANDOFF — copy quality used where copies are chosen; bad copies out of Container Studio and default search (2026-11-24)

> _Byline: Claude Code · Opus 5.5 · 2026-11-24 (side session of the copy-quality session `local_504476bb-d319-4136-83d1-b7c54285cb30`)_
STATUS: COMPLETE
BUILD_STATUS: PASS (devbox, 2026-11-24 ~16:30 EST; the only failures also fail on main, listed below)

## DEAD

- Nothing retired in this session. Do not reuse: `REFUSE_QUALITY` (kit) and `BAD_QUALITY` (`server/studio/source_index.py`, `search_catalog.py`) were **removed**; the `known_bad_copy` finding was **removed** (it listed bad files, which the 16:05 ruling forbids).

## PIVOTED

- **Empty files.** First default (agent choice, kept by the parent session ~07:53): empty files placeable, only scrambled + zero_filled refused. **Replaced** by Matt's 16:05 ruling: empty is excluded like scrambled and zero_filled. Code, comments and `modules/Consignatio/docs/LOG.md` updated.
- **Intact twin.** First version never substituted a twin (different bytes). **Replaced** after the 16:05 ruling ("One good copy"): rescan and placement now use the intact twin (`good_copy_sha1`) when it is indexed / under a root, with its own basis label.
- **Twin rows in the copies answer.** First version put twin rows first inside `items`; moved to a separate `intact_twin {sha1, items}` so an older client can never resolve a member to the twin's bytes.

## RULINGS (owner, verbatim; source `docs/OWNER-RULES.md`)

- 2026-11-24 16:05 (commit e521a5c52): "I need. One good fucking copy. Isolate the fucking rest. And fucking keep it out of the fucking search. The main search. I would like to be able to quickly search for them, but when in fucking Container Studio it should not fucking pull those up. And why in the fuck would I want? A damaged file or a zero filled file or an empty file."
- 2026-11-24 08:27–08:31: "Don't fucking patch. Fix the fucking code. Don't hard code. Modularize. Use variables." → the bad set lives in one registry file.
- 2026-11-23 (proposal `docs/planning/copy-quality-20261123/PROPOSAL.md`, "Yes, as proposed"): copy_quality columns and the §4 selection sites.
- Parked with Matt, **not decided**: whether "isolate" also means moving the bad copies on B2.

## UNCOMMITTED

- None. Everything is on `origin/main` (last: 218121f40 plus the merge that carries this file). Worktree `.claude/worktrees/copyq-exclude` (branch `claude/copyq-exclude`, merged, never pushed as a branch) still exists; remove it once this session ends (`git worktree remove .claude/worktrees/copyq-exclude` from the main checkout, then `git branch -d claude/copyq-exclude`).

> **Correction 2026-11-25 (Claude Code · Opus 5.5):** the UNCOMMITTED and BLOCKED lines below are out of date. The
> `copyq-exclude` worktree is gone. The Platform API and proffer-worker were deployed on Matt's "Deploy it" (16:41,
> main d02c67d1; `modules/Consignatio/docs/LOG.md`). Container Studio's other listings were filtered on 2026-11-24
> night (b4cebafc0, deployed), and the quality lookup runs in-process with a memo since 2026-11-25 (LOG.md, same
> dates).

## BLOCKED ON OWNER

- **Deploy.** Nothing deployed (work order: deploys go to Matt first). Needs Platform API **and** proffer-worker rebuilds (both Dockerfiles changed: they ship `registry/copy_quality.yaml` and set `COPY_QUALITY_REGISTRY_FILE`).
- **Step-4 collisions** (bad copies inside dependent sets; counts below) — reported, not decided.
- **"Isolate" = move on B2?** — parked with Matt.

## Verified-live state (do not re-derive)

| Thing | State |
|---|---|
| Unity `casevault.index.files` | Delta **v6** at `s3://salem-data/propria/unity/files`, carries `copy_quality`, `quality_basis`, `good_copy_sha1`. Quality is uniform within every content group (0 sha1s with mixed quality). |
| One source of the bad set | `modules/Probata/probata/registry/copy_quality.yaml`: `excluded: [scrambled, zero_filled, empty]`, `flagged: [scrambled_suspect]`. Only reader: `propria_containerkit.quality.copy_quality_policy()` (env `COPY_QUALITY_REGISTRY_FILE`, else the checkout's file; missing/bad file raises). Non-editable install proven: raises without the env, reads with it. |
| Commits on main | aa611f45d, 088aeae3c, e7790a59a, 897ea5b77 (log), 46d82ec8c (empty-as-agent-choice wording), 9c780bae0 + 218121f40 (16:05 ruling work). |
| Devbox tests (round 3) | Container Studio 459 passed; Probata studio (`test_studio_source_quality`, `_steps`, `_placement_move`) 65 passed; Workbench API 1101 passed, 2 failed **identically on main e521a5c52**: `test_structure::test_file_size_limits` (`app/config/settings.py` 304 lines, not ours) and `test_analysis_timeline::test_events_page_binds_window_and_keeps_types_time_and_anchors`. Web `tsc --noEmit` + `vite build` pass. |
| Live checks vs v6 | In-process on the devbox, **pre-deploy**, cold Delta path and cache path. Search `converted.plist`: default 5 rows none bad, `quality=bad` 5 zero-filled, `all` 10. Real 47-file B2 folder (`server-staging/ovh-files/cleanup-20261111/.../noDROP/receipts/`, 13 empty): both scan paths list 34, candidate store (embedded SurrealKV) lists 34, none empty. Placement: empty key refused ("is empty"), zero-filled key refused, scrambled `ccc742ed…` placed as twin `723f18ec…` (`intact_twin_of_excluded_source`). |
| Devbox lanes | copyq, copyq2, copyq3 removed (3.3 + 3.8 + 4.1 GB). Credentials copied there were deleted with them. |

## Findings / work done

1. **Search** (`modules/Probata/probata/modules/workbench/api/app/service/`): `search_cache.py` caches the three quality columns, `quality_clause` filters names before the limit; `search_catalog.py` `QUALITY_VIEWS = good|bad|all`, `keeps()`, `excluded_qualities()` (from the registry); `search_copies.py` (split out for the 300-line rule) — copies hide excluded unless `include_bad`, `omitted_bad` (a floor), `intact_twin {sha1, items}`; `POST /v1/search/quality {bucket, keys}`; `search_core.search(..., quality="good")`, vector rows carry `copy_quality` and are filtered after their limit; `search_scopes` / `search_vector_paths` cold paths read the quality columns. Route `quality` param on `/v1/search` and `/api/intake/discovery/search`; response echoes `quality`.
2. **Web** (`workbench/web/src`): Search screen radio switch Good copies / Bad copies only / Everything (`?quality=`); inspector shows the intact twin first, labelled, and the hidden count; the reader's size lookup asks `include_bad` so a bad file still opens from search.
3. **Container Studio kit** (`modules/Consignatio/ContainerStudio/src/propria_containerkit/`): `quality.py` (policy loader, `filter_storage`, `QualityFilteredStorage`, `mark_members` marks only); `/api/scans` hides excluded files before detection and answers counts (`excluded_bad_copies`), a failed lookup → 502, scan not run; `VaultListing.rows` and `_names` drop excluded files/hits (covers reassembly, Takeout parts, SMS backups); `locations.refind_in_unity` never picks an excluded copy and resolves to the intact twin under a root (`unity_intact_twin`); `rescan_candidates(quality=...)` drops excluded members or swaps in the twin, counts `excluded_bad_copies` / `replaced_by_intact_twin`, failed lookup → `skipped_quality_lookup_failed`; `reassembly.quality_rank` ranks by quality (verified_good first), no folder names. `catalog.WorkbenchSearchClient.copies_answer()` and `.quality()`.
4. **Placement** (`modules/Probata/probata/server/studio/source_index.py`): `_match` refuses an excluded source (409) unless the intact twin is indexed with a version — then returns the twin row with `resolution_basis = intact_twin_of_excluded_source`, `replaced_key`, `replaced_sha1`, `replaced_quality`. Policy read once per batch.
5. **Dedup plan** (`modules/Consignatio/casebible/tools/b2_dedup_plan_20261113.py`): sets carry `content_quality`, `bad_content`, `good_copy_sha1`, `twin_key`; excluded set from the registry; `DEDUP_OUT` override. v6: 61 b2 duplicate sets, 0 with bad content.
6. **Step-4 collisions with "packages stay whole"** (v6, b2): 5,161 folders hold excluded files beside good ones (8,469 excluded, 25,955 good). Facebook thread folders 309 scrambled in 147 threads; Takeout trees 2,851 empty / 2,984 scrambled / 6,482 zero-filled in 86 / 70 / 31 folders; other 10,787 empty / 989 scrambled / 1,225 zero-filled; SMS `attachments/` beside a backup: 0. No good copy at all: every empty (13,638 b2) and zero-filled (7,707 b2) row; scrambled without a twin: 3,979 (all providers).

## UNRESOLVED (mandatory)

- **Saved candidates / adopted packages in the live Container Studio store not counted** — behind the Workbench login at `/api/studio`; not worked around. They keep bad members until rescanned, and the rescan skips adopted containers and unchanged providers. APPROACH next: count from inside the Platform API (join `cs_occurrence` keys to v6 quality).
- **Rescan's good-path re-find not live-tested** — the devbox has no vault mount; covered by unit tests on a real embedded store only.
- **Vector search rows** are filtered after their limit, so a `good` view can return fewer than `limit` vector rows.
- **`omitted_bad`** counts only among the rows read (≤ limit), so it is a floor.
- **Engram readback** of the earlier record (`conv_viArcbgL_XvKMO8c08ABe`) showed Engram's own path masking, so it is not byte-for-byte.
- `URGENT-TODO.md` item "Copy-quality flag in Unity's file index" was in another session's uncommitted edit of that file in the shared checkout earlier; not touched here.

## Pending owner decisions

- **Bad copies inside dependent sets** — WHAT: decide what a package/container does when one of its dependent files is excluded. WHY: today the file is dropped from the scan, so the set is incomplete (5,161 folders affected). Options: (a) keep dropping, flag the set as incomplete; (b) keep the bad file as a non-processable placeholder member; (c) block the set until a good copy exists. SHORTCOMINGS: (a) silently partial sets unless flagged; (b) contradicts "never shows"; (c) blocks 5,161 folders. No recommendation recorded by Matt.
- **Isolate = move on B2?** — parked with Matt.
- **Deploy** — Platform API + proffer-worker rebuild.

## Next steps (work in order)

1. Matt approves and deploys Platform API and proffer-worker (both read `COPY_QUALITY_REGISTRY_FILE`; verify `/v1/search?q=converted.plist` hides the 5 zero-filled rows and `&quality=bad` returns them).
2. Count saved candidates / adopted packages with excluded members from inside the Platform API; rescan non-adopted candidates.
3. Get Matt's answer on dependent sets and on moving bad copies on B2.
4. Remove the `copyq-exclude` worktree and branch.

## Owner working-style contract

- Structured replies: bullets, labeled blocks, white space, answer-first.
- Confirm before design/destructive changes; never hard-delete (quarantine); byline every artifact; verify before claiming done.
- Live testing only; builds/tests on the devbox; explicit-path staging; deploys go to Matt first.
