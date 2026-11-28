# HANDOFF — Backend chat: SBV calls preview, A2A bridge self-heal (2026-11-25)

> _Byline: Claude Code · Opus 5.5 · 2026-11-25 13:50 EST (backend chat, session 874cc2e7)_
STATUS: PARTIAL (the two items Matt raised are done and he confirmed one live; items carried from the 11-24 pause handoff are not re-checked here)
BUILD_STATUS: PASS for the changed areas only: on the devbox, Container Studio kit 29 passed, Workbench API 49 passed, web `npm run build` ok, eslint 0 errors. The full suites were not run.

Previous handoff from this chat: `docs/handoffs/HANDOFF-2026-11-24-backend-brain-linktest-pause.md` (e9a945477). Its return list still stands unless another chat has closed an item. Not re-checked here: the forget_hmac rotation, the `brain-extract` route, run efc6de69 at "Review commit", and aliases into the Brain.

## DEAD (do not resurrect)
- Weaviate and Xplorer (Matt 2026-11-24; removal commits on main, e.g. 2f1fc2c42, ca58508bc, 351fb00b0, from other chats).
- Python SMS readers and the ghcr `sbv-forensic` pin (see the 11-24 handoffs).
- Our own per-chunk domain segmenter and per-message rows for AI chats (OWNER-RULES 11-24).

## PIVOTED
- **SMS Backup & Restore files in a package (sms and calls) preview through SBV**, read one page straight from B2. They are no longer a 100,000-byte raw text page read through the vault mount (7ff3d523f).
- **The copy-quality check runs inside the Platform API** (c668f631, by the copy-selection session). It no longer calls the API's own public front door.

## RULINGS (Matt, verbatim)
- 2026-11-25 00:01: "wont preciew" (calls-20251122002301.xml, pkg_009a9f4314b154e4675dd9a1).
- 00:02: "125 kb should take 90 seconds to fucking open." / "sghouldmt", meaning it should not.
- 00:04: "yea use sbv" (calls files preview through SBV).
- 00:18: "It's a good file, I could preview and read it. Corrupted is not zero filled". On the Approve failure for container matt_sms_boost.
- 01:59: "Shows calls". He confirmed the SBV preview live.
- 11-24 16:01: "Check the fucking bridge." 16:41: "Yes, add it" (self-heal trigger on the A2A directory).
- The standing rules from 11-24 apply: no patching, no hardcoding, one source; no worktrees or branches; dead means removed.

## UNCOMMITTED
- None of mine in the Propria repo.
- Two leftover, **unregistered** worktree folders hold nothing unique: `.claude/worktrees/brain-testtenant` and `.claude/worktrees/sbv-preview`. They are held open by a process; delete them once it is released.
- `docs/planning/intermediate-intelligence-20261113/manual-example-20261124/` is untracked and not mine.
- **propria-plugins repo** (`C:/Users/matts/.claude/local-plugins`): **791 uncommitted file deletions belonging to someone else**, mostly `plugins/case-bible/` and `plugins/codebase/`. They are in the working tree as they were, plus a backup `stash@{0}` named "autostash". My `git pull --rebase --autostash` set them aside; I put them back with the deletions kept. Their owner has to commit or drop them.

## BLOCKED ON OWNER
- **Text preview cut-off:** the generic text preview still cuts every file at a hard-coded `TEXT_PAGE = 100_000` bytes (`ContainerStudio/src/propria_containerkit/preview.py:25`). Matt's 00:01 message was cut off ("…out how many bytes to cut it off a"). Ask him whether small files show whole, or the size is worked out from the file. Under the no-hardcoding rule it should become one setting either way.
- **Bad copies:** should they also move into one B2 folder, or stay hidden in the catalog only? This question came from the copy-quality session.

## Verified-live state

| Thing | State |
|---|---|
| Platform API | SOURCE_COMMIT 7ff3d523f deployed 05:25Z. Later builds (c668f631) contain it (`git merge-base --is-ancestor` confirmed). |
| SBV preview for calls | Package tree entry: `role: sms_backup_xml`, `source_ref: b2://salem-data/archive/vault/v1/calls-20251122002301.xml`. `GET /api/proffer/source-preview/locate` → 200 in about 3 s. Served chunk `proposal-detail-*.js` has the branch. **Matt confirmed "Shows calls".** |
| Package tree speed | 0.13 s after c668f631 (6 s on Matt's first open). |
| proffer-worker | Deployed from c46d0cf1e (copy-quality registry passed to Python step children). The copy-quality session read back `/app/registry/copy_quality.yaml` present. Matt's re-approve of matt_sms_boost: **not confirmed**. |
| A2A directory | Task `a2abridge-directory`: logon trigger plus a time trigger every 15 min with no end; MultipleInstances IgnoreNew. Restarted 11-24 ~16:03; 9+ agents registered. |

## Findings / work done

1. **Why the calls preview took ~90 s** (API log, 05:00:17 → 05:01:05Z on Matt's first open):
   - the tree took 6 s, mostly the copy-quality lookup;
   - ~~the preview took about 36 s for a cold first read of the file through the vault mount;~~ _Correction 2026-11-25 15:35 EST: the 36 s was inferred from gaps between log lines, never measured. Measured on ovh-app: a cold 281 KB read through the mount takes 0.59 s, listing the 1,302-entry v1 folder 0.03–0.86 s. The raw-text preview endpoint for this file answered in 7.5 s on its first call, then 0.9 s and 0.3 s;_
   - every copy-quality lookup cost 2.7–3.6 s, because `WorkbenchSearchClient().quality` (`ContainerStudio api.py:470`) called `https://workbench.tilapia-skilift.ts.net`, the API's own front door;
   - the text came back cut at 100,000 bytes, page 1 of 2.
2. **SBV preview (7ff3d523f).**
   - `preview.py` `unit_tree`: whole members carry `role` and `source_ref`.
   - `app/types/source_roots.py` `locate_source_ref`: the inverse of `SourceRoot.source_ref`, longest prefix wins. The live roots are `b2-vault` (`consignatio/casevault/`) and `b2-salem-data` (whole bucket).
   - `app/runtime/source_message_preview.py` `GET /source-preview/locate`: one HEAD, returning root_id, key, source_ref, byte_length, etag and provider_version_id. It is declared before `/{page_id}`, whose pattern also matches "locate".
   - `web/src/components/studio/package-view.tsx`: `role === "sms_backup_xml"` → the existing `SourceMessagePreview`. `lib/source-message-preview-client.ts` gained `locateSourcePreview`.
   - Tests: `ContainerStudio/tests/test_tree_member_source.py` and `workbench/api/tests/test_locate_source_ref.py`.
   - The engine path underneath it is `sbvsummary.FirstPage`, through the `sourcepreview` workflow. One probe returned call rows, e.g. `kind call · incoming · +18108695919`, with 8 KB scanned.
3. **The Approve 503 for matt_sms_boost.** The missing `copy_quality.yaml` came from the Go step runner passing children a fixed env list. Fixed by the copy-quality session in c46d0cf1e (worker). The file is clean: 50 checked, 0 excluded. The labels are scrambled, zero_filled, empty, scrambled_suspect and verified_good; "corrupted" is not one of them.
4. **A2A bridge.** The directory on 127.0.0.1:7777 had been down since 11-22 20:36 (exit 0xC000013A, a forced stop). The task only started it at logon. I restarted it and added the 15-minute trigger; it is documented in propria-plugins `tools/a2a-wake-watcher/README.md` (bb1a695). Still open:
   - this chat's agent (`agent-pid28404`, :4434) was not in the listing;
   - two agents share the name `agent-pid3108`: `:8971` (Propria) and `:4181` (the Codex app folder).

## UNRESOLVED
- `TEXT_PAGE` hard-coded cut: see BLOCKED ON OWNER.
- ~~The ~90 s first open of non-SBV files: the cold vault-mount read (about 36 s) is not addressed; only SBV files skip it. **Not investigated:** why a cold mount read of 127 KB takes 36 s (rclone cache or VFS settings on the API host).~~ _Correction 2026-11-25 15:35 EST: measured, the mount is fast (see Findings 1). The first raw-text preview call took 7.5 s, later calls under 1 s. The ~90 s is not reproduced; the likely cause, slow copy-quality calls queued in front of it, was fixed in c668f631. Not confirmed until Matt opens a non-SBV file and it loads quickly._
- The worker still runs the older copy-quality lookup code until its next deploy, as the copy-quality session reported.
- The A2A duplicate name, and this agent missing from the directory.
- The matt_sms_boost re-approve result is unknown.

## Next steps (in order)
1. Ask Matt the `TEXT_PAGE` question; then make it one setting.
2. Find why cold mount reads on the Platform API host take about 36 s for 127 KB.
3. Confirm with Matt that the matt_sms_boost approve went through.
4. Delete the two unregistered worktree folders once nothing holds them.
5. Find the owner of the 791 uncommitted deletions in propria-plugins.
