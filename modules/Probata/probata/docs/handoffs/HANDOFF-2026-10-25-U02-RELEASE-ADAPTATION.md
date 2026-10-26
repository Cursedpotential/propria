# U02 parent-release Sources adaptation — 2026-10-25

Byline: Codex · GPT-6 · U02 Sources/collections.

## Delivered scope

Source commit: 4e3468ece208b1b84b7ec476d64802da57c21334.
Parent base: 6a3af34842ef845760df9cf4034750b05173ebff.
New local branch: codex/wb-sources-release-adaptation-20261025.
Owned worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-sources-collections-20261025.
Parent release owner: chat 01a13a49-2627-7e40-809e-7d71d43177b6.

The tracked worktree and index were clean before switching. The parent's three Sources files were confirmed byte-identical to release 221ce45065f322cad6a756dd2c49a65e71d51dfd. No scope contradiction was found. This adaptation modifies only source-navigation.ts, source-rows-grid.tsx, sources-screen.tsx and five focused test/harness files under modules/Probata/probata/modules/workbench/web/.

The original branch codex/wb-sources-collections-20261025 remains at f289ab2b56e5c0f72ca16bd56bb0fa03c29a19b8, retaining source commit 6aefde2d47dd698d99f888f124cfa1f2aef08fae and the original handoff. Its final raw archive remains .local/u02/final-source-raw.tar, SHA-256 c4c0410c6751035a9d0bab6f816946044b142e3b051674568777b48be886db76. That is the previous main-based increment, not this release adaptation.

## Semantic reconciliation

The checked-source metadata/version retention, unresolved-selection processing guard, no-inspected-file fallback, off-page checkbox preservation, delayed scroll restoration, bounded continuation recovery and recovery feedback were adapted onto the parent's existing screen.

The parent retains its single selectedFolder contract. Its folder-submit and markUnit blocks are byte-identical to the base. No multi-folder helpers, placement ownership, R5 CatalogUnitPanel or associated backend changes were transplanted. The actual DocumentContextEntry component file, import and render are unchanged. PRESERVATION.json records exact hashes and block comparisons. No other module, runtime or backend was changed.

Folder/root browse no longer clears the departing route's saved checks before navigation, preserving the same Back-state behavior as the earlier increment. Explicit search reset still clears selected metadata and resets the recovery budget.

## Exact validation input

Final archive: .local/u02/adaptation/final-source-raw.tar.
SHA-256: e9ef93fa3baa8c576006b64c9dfecd6f5a894e870f83cce987d9eee0bcfbbf2e.
Git source: 4e3468ece208b1b84b7ec476d64802da57c21334.
All 351 archived web files were matched to their Git blob SHA-1 and file SHA-256, then verified on the VPS before and after checks. This smaller source set is the parent's release tree; no main-only files were added to fill it out.

Tests ran as UID 1000 in devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857 on ovh-files, under /home/kasm-user/wb-u02-release-adaptation-20261025. The new directory is separate from the original main-based validation directory. package.json and package-lock.json match the previous installation exactly; its node_modules was reused by symlink. Dependency inventory is retained.

| Check | Result | Receipt |
|---|---|---|
| node --test --test-concurrency=1 smoke/source*.test.mjs | 47 passed, 0 failed | focused.log |
| npm run lint | 0 errors, 24 warnings | lint.log |
| npm run build (tsc --noEmit then Vite) | Passed; bundle-size warning remains | build.log |
| Actual production SPA/router/Sources/Glide browser | 11 recorded cases passed | browser.log; browser/result.json |
| Raw committed source before and after checks | 351 exact files matched | source-before.json; source-after.json |
| Parent folder contract and document component preservation | Verified | PRESERVATION.json |

The full suite and Storybook were not repeated for this bounded adaptation. The previous main-based full-suite result is not claimed as a result for these assembled release bytes.

## Browser coverage and limits

The built application uses actual production components; only HTTP responses are synthetic fixtures bound to localhost. No component was replaced. The harness retains the earlier 600 duplicate-named paths, three-page row-450 restoration, failed page/retry, Activity navigation/Back, reload, real Glide marker click, accessible-list keyboard selection, clear selection, exact provider pins, mismatch refusal and missing/repeated/exhausted/endless continuation cases.

At both 390px and 1440px, it additionally opens the actual DocumentContextEntry with the keyboard, enters unsubmitted synthetic text and title, tabs between inputs, switches paste/file modes by arrow keys, closes the entry, and confirms checked Sources state and the unresolved Process block remain intact. After Back/reload it reopens the real entry and confirms unsubmitted prose is absent. It never clicks document submission or uploads a file.

The final receipt contains 219 fixture HTTP requests. Exactly two /api/proffer/start?mode=LIVE requests use the retained provider pins for the two checked files. The mismatch case makes no further starts. The other POSTs are read lookups: decoded/exists and intake/discovery/unit-lookup. Document uploads/submissions: zero. No live backend or real provider was connected.

Both document-entry screenshots were inspected. The existing mobile three-pane clipping and complete touch/tab/phone acceptance remain open. The tested keyboard interactions do not establish a full accessibility audit. Headless GPU/DBus diagnostics remain in the retained browser stderr; functional pass does not mean clean stderr.

## Handoff and publication

This is an unpushed local adaptation for the parent release owner. The parent worktree/index was not modified. No merge, deployment, canonical write, private-case operation, source upload, provider processing or new agent/chat occurred. Parent engine work may proceed independently; subsequent assembly must preserve these three UI files and validate the actual release produced.

Governed Docstore related-update retrieval again returned HTTP 403. A bounded capture/readback is attempted for note:u02_sources_release_adaptation_20261025; its actual outcome is in VERIFIED.json. Publication and indexed-body verification remain separate. No indexing job is implied by a revision capture.

Private receipts, screenshots and source manifest are retained under .local/u02/adaptation/receipts/. The committed verification receipt contains hashes and lengths rather than screenshot/body contents. Full U02 collections, donor adoption and deployed acceptance remain open. The writer is parked pending parent validation.
