# U05 retained SMS paging increment — 26 October 2026

Byline: Codex · GPT-6 · U05. Status: implemented and bounded fixture-tested; **full U05 and release acceptance remain INCOMPLETE**.

## Source and ownership

Assigned worktree: `E:/AI_Workspace/Projects/Propria/_worktrees/wb-sbv-messaging-20261026`; branch `codex/wb-sbv-messaging-20261026`. Exact base `fcfb477f202ff184284c9dc22017b8cfd22f507a`. Final product source `235306035c57c50987df09117a43e40faa66db56`; final test-only head `670080b614b26c6b0c66fbef40caf60e2ccd5b9e`. Only the browser harness changes between these last two commits. Source/test changes are preserved as incremental commits; this handoff/proof is a separate commit. Parent alone owns integration and release. No push, merge or deployment occurred.

Authority: complete current `docs/planning/workbench-rebuild-20261018/dispatch/U05-ACTIVATION-SCOPE-20261026.md`, COMMON-BRIEF, U05 brief and October 21/24 owner corrections. Parent source-map SHA256 independently matched `e1c8e31ea96fbb9f98e4a8d81c0a806fc27796c1edc744bacaa63fb3b9b875bb`. The implementation confirmed the named existing integrated reader, client, service and repository before editing. No unlisted product integration file was needed.

## Implemented behavior

- Existing ReadConversation consumes both issued keyset directions. TanStack retains three pages, with 40 rows requested per GET. Route/thread/source/anchor changes reset the reader; inactive message-window cache is released. Stable-ID overlap handling preserves separate records with identical text and timestamps. Results receives the same ordered retained window.
- The actual application scroll container retains the earlier/newer boundary position; initial exact-message links focus the requested article. Returning from Results restores focus. The original Results/source-return routes and source attribution remain in place.
- The Imported adapter consumes retained sent/received/unknown direction. A list index never supplies an ordinal. The bubble display allows an absent ordinal while the underlying Proffer record contract stays required. Valid retained zero/nonzero ordinals survive; missing/invalid values display unavailable.
- The read-only service resolves an anchor in the same matter, export and conversation, and checks message type. A bounded exclusive-older/inclusive-newer keyset window includes the exact row; dense traffic no longer displaces it via the former twelve-hour heuristic. Foreign/missing anchors fail explicitly. Reverse cursors support revisiting evicted pages.
- The existing HTTP client rejects malformed, miscorrelated, oversized or anchor-missing windows. It retains the caller AbortSignal and GET transport. The existing attribution surface preserves the real source/version/generation/ordinal tuple. No locator, media URL or preview handle was fabricated.

## Donor adaptation

D102 retained SBV, MIT, Copyright (c) 2025 lowcarbdev. Exact imported revision `0f133bac5bb441f9d5b2d02290dda66103926d71`, retained subtree `c3bb677f5e394fdd952b09131b0f7673c744d8d6` as supplied by the parent map. License Git blob independently verified `26856e82615a1a535f2c1c46f51b23ab1740ddf5`; license SHA256 `69c8fe3d704aced7d994a3cbd3c1e1e65d96e7db569833a95e4a16c2f8d31a51`.

Adapted MessageThread.jsx initial/older/newer fetch functions and retained-item scroll behavior, around lines 264/302/346, to the existing issued keysets and bounded TanStack pages. Offset URLs, the 100000 default, framework and custody/upload machinery were not adopted. The retained LICENSE/UPSTREAM and bubble notices remain, and the reader carries an explicit adaptation notice.

## Verification and exact limits

Authorized ovh-files devbox only; controlled synthetic data and HTTP responses. No Windows browser, private SMS or canonical writes. Source archive pins, commands, logs, dependency inventories and output inventories are retained privately under `/tmp/wb-u05-20261026-v4/proof` in `devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`. Earlier failed runs remain under the corresponding v1/v2/v3 directories. Sanitized aggregate/source pins are in `evidence/u05-retained-sms-20261026/VERIFICATION.json` beside this handoff.

| Check | Final result |
| --- | --- |
| Focused Imported API/service | 46 passed, 0 failed; **8 real-PostgreSQL cases skipped** |
| Lint | Exit 0, 24 warnings |
| TypeScript and Vite build | Passed through `npm run smoke` |
| Default smoke | 225 passed, 0 failed, 4 expected browser skips |
| Storybook | Exit 0; 54 retained output files |
| Reader render tests | 10 passed, 0 failed |
| Actual production UI, controlled HTTP | Passed at 390/1440, height 1000, mobile false |
| Browser transport | 122 GET, 0 mutations, 12 deliberate failure-case responses, 0 unexpected endpoints |
| Source/dependencies | 652 archived source files unchanged; 30,869 installed JS files unchanged; 3,477 Python dependency files unchanged around final API run |
| Compiled output | 129 dist files and 54 Storybook files inventoried; output manifest SHA256 `92a89da72a3b365df557290c689ca41a5a8fb66b0a84d2566c26ae65de417bb6` |
| Browser process readback | Zero owned browser processes remaining |

Browser assertions exercised both paging directions and eviction, at most 120 normal rendered rows, preserved scroll, exact focus, actual Tab traversal, duplicate-text/distinct-ID retention and stable-ID overlap, missing direction/ordinal, Results/original return, reload, canceled old-thread loads, empty/end states, explicit error/recovery and malformed/foreign-anchor rejection, citations and no horizontal overflow. UI components were the built production components; HTTP responses were synthetic. This is **not authenticated live API, real SQL, physical-phone or deployed acceptance**.

Failed checks are preserved: initial new copyright-byte encoding broke Vite and was corrected to valid UTF-8; four opt-in legacy browser smoke launchers failed ECONNRESET when unintentionally enabled, then required default smoke passed with expected skips; the separate old reader-render loader missed unselected aliases, corrected with fail-closed guards; a real scroll bug was caught and fixed; a reload harness race was fixed. Two screenshot attempts timed out; no further screenshot retry, pixel inspection or visual acceptance is claimed. The first Python inventory erroneously excluded its absolute .cache parent and contained zero files; that claim is superseded by a nonempty 3,477-file before/after inventory and the final 46-pass API rerun.

## Remaining gates and next parent action

1. Parent review and an explicitly assigned U05-owned isolated PostgreSQL schema/role/storage boundary. `test_imported_window_pg.py` is prepared, but not run: currently available synthetic DBs belong to other lanes and were preserved. It must not be enabled against the U11 target without that owner's explicit allocation. Real repository/service proof of dense anchors, foreign thread/export/matter membership and keyset ties is therefore still open. No DB/schema/service lifecycle occurred.
2. Restore screenshot capture/perform independent visual inspection, then parent-owned exact-source integration/deployment and authenticated browser/readback. Data disk was about 1.71 GB available before checks and 1.29 GB at final observation; no cleanup, resize or restart was attempted. Preserve all proof and task-owned temporary artifacts.
3. Full U05 iMessage, attachment opening, native source-byte locators, alternate timestamps and annotation/correction-reopen remain gated by genuine U04/U10/U11/native producer contracts. Imported attachment counts supply no descriptors. No original-preview POST, provider calls, held documents, Context_Files, evidence promotion or identity mutation was invoked.

Governed Docstore publication/readback is recorded in a separate publication receipt. Semantic indexing is unverified and no indexing run is claimed. This deliverable does not release writer ownership until the parent acknowledges review/parking; the worktree remains preserved.
