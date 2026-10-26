# U02 Sources navigation increment — 2026-10-25

Byline: Codex · GPT-6 · U02 Sources/collections.

## Status and ownership

Implemented and committed: 6aefde2d47dd698d99f888f124cfa1f2aef08fae, based on origin/main 57965da2bd6da460b42f011add7a1bd315f9e530. Branch: codex/wb-sources-collections-20261025. Worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-sources-collections-20261025. Writer is parked after this bounded increment pending parent validation.

Parent release owner: chat 01a13a49-2627-7e40-809e-7d71d43177b6. No shared dispatch files, parent checkout, or other worktrees were changed. No push, merge, deployment, real provider processing, canonical case mutation, or owner acceptance occurred. Full U02 collections/donor workflow remains incomplete.

Authority: the current Workbench HANDOFF-CURRENT.md, dispatch/U02 brief and COMMON-BRIEF, BATCH-CONTROL.json, OWNER-CORRECTIONS-20261021.md, OWNER-CORRECTIONS-20261024.md, EARLY-GRAPH-RELEASE-20261024.md and MODULE-FIRST routing read for this assignment. This receipt does not supersede those owner decisions.

## Reproduction and repaired behavior

The unchanged main build reproduced the defect: two saved checked references with only the first listing page loaded produced “Ready: 1 file(s)” and enabled Process. Restoring scroll row 450 also overwrote the intended position before that row was loaded. Baseline browser receipt and screenshot are retained privately.

The repair preserves checked object metadata and available provider-version pins separately from the currently loaded grid rows. Changed listing metadata and later inspection do not silently replace a retained checked pin. Grid and accessible-list changes preserve checks outside the visible page. Process is disabled and guarded while any checked reference lacks retained or loaded metadata; it cannot fall back to the inspected file when checks exist.

Navigation retains the scroll reference and row until the target becomes available. It fetches continuation pages to recover missing state with a five-request automatic budget and explicit pending/error/stalled/exhausted/paused feedback. Missing or repeated continuation tokens and endless empty pages terminate automatic recovery. Retry and clear-selection remain available. Loaded, selected and unresolved counts are separate; absent provider totals remain unknown rather than inferred from loaded rows.

The existing processing path passes retained provider pins and refuses mismatching version responses. This does not manufacture a registered source-version UUID. Arbitrary intake objects still cannot be attached to U10 manifest/all-matching APIs by pretending their paths, ETags or byte lengths are registered source-version identities.

## Changed source and checks

The source commit changes only Sources navigation/grid/screen and focused smoke fixtures:
- src/components/sources/source-navigation.ts
- src/components/sources/source-rows-grid.tsx
- src/components/sources/sources-screen.tsx
- smoke/source-navigation.test.mjs
- smoke/source-pages.test.mjs
- smoke/sources-screen.contract.test.mjs
- smoke/source-folder-selection.test.mjs
- smoke/source-perspective.contract.test.mjs
- smoke/source-navigation.browser.mjs

All paths above are relative to modules/Probata/probata/modules/workbench/web/. Existing G01–G07 placement and R5 CatalogUnitPanel remain in this main-based source. No backend or generated registry was added.

Checks ran on ovh-files, inside devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857 as UID 1000, under /home/kasm-user/wb-u02-20261025. Node v22.23.3, npm 10.9.9; dependency inventory is retained. No Windows browser or heavy test run was used.

| Check | Result | Evidence |
|---|---|---|
| Focused source smoke tests | 59 passed, 0 failed | focused-r9.log |
| Final full smoke suite | 297 passed, 1 failed, 8 skipped; 306 total | final-smoke.log |
| Untouched main reader control | 6 passed, same 1 failure | baseline-reader.log |
| Final lint | 0 errors, 25 existing warnings | final-lint.log |
| Final TypeScript/Vite build | Passed; existing bundle-size warning | final-build.log |
| Final Storybook build | Passed | final-storybook.log |
| Final production-component browser harness | All 9 recorded cases passed, 213 fixture HTTP requests | final-browser.log; final-browser/result.json |
| Exact committed source readback before and after checks | All 474 web source files matched | final-source-readback.json; final-source-after.json |

The sole full-suite failure is decoded-reader.contract.test.mjs:29, “category entry and explicit package links preserve the native human resource viewer”: MODULE_NOT_FOUND for @/components/packages/ai-context-package-workspace. The untouched 57965da baseline reproduces that same failure. It was not repaired in this Sources-owned increment. The full suite is therefore not claimed green.

## Browser evidence and practical limits

The harness loads the built production SPA, real router, SourcesScreen and Glide grid. Only the HTTP boundary uses isolated synthetic responses. It exercises duplicate filenames across 600 distinct source paths, three-page restoration to row 450, failed-page retry, Activity navigation plus browser Back, reload, actual grid marker clicks, accessible-list keyboard toggles, clearing selection, and missing/repeated/exhausted/endless continuation cases. Viewports: 390 and 1440 pixels.

Exactly two synthetic processing starts were observed, for folder-10 and folder-450 with their retained provider versionId values. The mismatched-pin case caused no additional starts. Other POSTs were fixture read lookups (/api/proffer/decoded/exists and /api/intake/discovery/unit-lookup). No real backend was connected.

Browser stderr contains headless-container GPU/DBus initialization diagnostics, retained in result.json; successful functional assertions do not assert a clean browser stderr. Screenshots were inspected: new selection/recovery feedback is readable, but the existing three-pane mobile layout remains cramped. This increment is not acceptance of the whole mobile Sources experience or of a deployed application.

The export was made with core.autocrlf=false and core.eol=lf. Every archive member was compared to its exact Git blob, then SHA-256 verified on the VPS before and after checks. Archive SHA-256: c4c0410c6751035a9d0bab6f816946044b142e3b051674568777b48be886db76. Source commit: 6aefde2d47dd698d99f888f124cfa1f2aef08fae. The 474-file source manifest and receipts remain in the worktree's private .local/u02/final-receipts/ directory. Screenshots and browser bodies are not committed or published.

## Parent integration requirements

A dry git apply --check of only the three product source files against private copies of release 221ce45065f322cad6a756dd2c49a65e71d51dfd failed in source-navigation.ts and sources-screen.tsx. It did not touch the parent checkout. .local/u02/RELEASE-PATCH-CHECK.json records the exact errors. Do not claim this is a clean cherry-pick onto that release.

The older release has U04 DocumentContextEntry wiring that must survive. Main has selectedFolders helpers, placement/upload-landing changes and catalog UI absent from that release. Integrate the bounded checked-source, recovery and restoration changes deliberately, adapting selectedFolders references to the release's folder contract where necessary; do not replace the entire screen with this branch's screen. Preserve U04 DocumentContextEntry import/render and all independently owned changes. Do not transplant R5 catalog UI alone where its exact backend GET is absent.

The parent must validate the actual assembled release bytes and browser journeys after conflict resolution. This branch's tests are proof of this source commit only. Deployment and live acceptance remain parent-owned.

## Remaining U02 work

Durable logical collections independent of folders/persons/completion, registered source-version adapters, and actual compatible donor adoption remain open. No donor code was copied by this increment. Xplorer's desktop/Tauri seams and donor provenance/license must be reconciled before adoption; an imported monorepo checkpoint is not upstream provenance. Do not count a pattern reference as donor integration or module completion.

## Publication and receipt state

Governed Docstore related-update retrieval previously returned HTTP 403. The final docstore_revision_state attempt returned “Native Docstore unavailable: HTTPStatusError.” Publication is attempted through docstore_capture_revision and independently read back; the accompanying verification receipt records the actual outcome. Source registration/indexing is separate and is not established by revision capture. No indexing job was triggered by this increment.

The receipt manifest records SHA-256 and lengths for final logs/readbacks and private screenshots without publishing their contents. No user-memory files were edited.
