# U02 standalone Sources navigation candidate — 2026-10-25

Byline: Codex · GPT-6 · U02 Sources/collections.

## Candidate and authority

Source commit: 336ecdd7033a85678a451a6f4a827bb568f56026.
Base: 97040bc3a5577dfb96b8fa7f080cab50eeba40c0, identified by the parent as the currently deployed Workbench source. This task verified its Git content, not the managed application's current deployment.
Branch: codex/wb-sources-nav-live-increment-20261025.
Worktree: E:/AI_Workspace/Projects/Propria/_worktrees/wb-sources-collections-20261025.
Release owner: parent chat 01a13a49-2627-7e40-809e-7d71d43177b6.

The parent authorized this independently useful navigation increment without waiting for the full narrative/dual-worker release. Tracked files and index were clean before creating the branch from the exact base. The Sources/frontend/API siblings were inspected before editing. No prerequisite contradiction or new API shape was found.

The baseline navigation/grid/paging helpers match the earlier adaptation baseline. Its Sources screen predates only the DocumentContextEntry addition; the relevant API difference was apiFetch becoming exported for later document clients. Existing provider/version and listing contracts already support this repair.

## Minimal implementation

Only three production files change, under modules/Probata/probata/modules/workbench/web/src/components/sources/:
- source-navigation.ts: retain checked object metadata and available provider pins; validate saved state; merge visible checks without losing off-page checks; bounded recovery state.
- source-rows-grid.tsx: delay scroll restoration until the intended row/ref is present; retain off-page checks; preserve actual Glide and accessible-list controls.
- sources-screen.tsx: retain checked targets independently of loaded rows; block Process on unresolved checked references; prevent inspected-file fallback; preserve pins; recover continuation pages with a five-request automatic budget and explicit failure/paused/exhausted states.

Five focused test/harness files accompany these changes. The actual existing single-folder submit and markUnit blocks are unchanged. All 337 other frontend files in the candidate archive are byte-identical to base, including API clients, shared DTOs, router, Read/Results components, metadata panel and existing reader controls. PRESERVATION.json records every unchanged hash.

DocumentContextEntry is absent from 970 and remains absent here. No document/narrative feature or runtime, placement, R5 catalog, multi-folder backend, framework or unrelated module was imported. The preserved narrative-release adaptation still contains its DocumentContextEntry unchanged.

## Exact validation input and results

Final archive: .local/u02/live-increment/final-source-raw.tar.
SHA-256: 1a49019e3580dc4a019ca0d64c584a9f6632fe63c79812b52cdbe9fe1b5b1ea1.
All 345 web files were matched to raw Git blobs and SHA-256, then verified before and after VPS checks. The manifest includes the exact source commit and archive digest.

Checks ran as UID 1000 in devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857 on ovh-files, under /home/kasm-user/wb-u02-live-increment-20261025. Previous validation directories were preserved. package.json/package-lock.json remain identical; installed dependencies were reused by a local symlink and their inventory retained.

| Check | Result | Receipt |
|---|---|---|
| Sources focused tests plus imported Results/native-reader controls | 53 passed, 0 failed | focused.log |
| Lint | 0 errors, 24 warnings | lint.log |
| TypeScript/Vite production build | Passed; bundle-size warning remains | build.log |
| Production SPA/Sources/Glide navigation browser | 9 cases passed, 213 HTTP fixture requests | browser.log; browser/result.json |
| Existing production SMS Read/Results browser control | Both 390px and 1440px journeys passed; 28 GETs, no writes | read-results.log; read-results/browser.json |
| Exact source readback | 345 files matched before and after | source-before.json; source-after.json |

The 53 tests comprise 47 Sources tests plus 6 imported Results/native-reader tests. The command was node --test --test-concurrency=1 smoke/source*.test.mjs smoke/imported-message-results.contract.test.mjs smoke/native-reader-admission.test.mjs. The full suite and Storybook were not repeated; prior-source results are not asserted for this candidate.

The navigation browser uses the real built SPA, router, SourcesScreen and Glide. Synthetic HTTP on localhost is the sole fixture boundary. It checks 600 duplicate-named paths, three-page row-450 restoration, failed-page retry, Activity/Back, reload, real grid marker clicks and accessible keyboard toggles, clear selection, exact checked provider pins, mismatch refusal and missing/repeated/exhausted/endless continuation behavior at 390px and 1440px. Exactly two synthetic starts carry the two checked provider pins; the mismatch case produces no further starts. Remaining POSTs are read lookups only. No real provider or application backend is connected.

The existing imported-message-results.browser.mjs ran unchanged against the same built candidate. It navigates Conversation to Results, pages older messages, selects by keyboard, reopens Results with retained source/version/generation/ordinal references, follows “Open original conversation at this message,” and confirms the original Conversation view at the exact source/thread/message. Both widths passed, using 28 API GETs and zero writes.

## Known route and acceptance limits

The existing raw and decoded Messages “Back to Sources” links in src/app/read/page.tsx:36 and :47 encode root, basename file and mode, without directory prefix or provider-version pin. That code is unchanged. The link alone therefore does not encode an exact duplicate-name directory/version return. This is separate from the Results-to-original-conversation route, whose exact identifiers were verified. No cross-module return-link fix was attempted.

Inspected screenshots show readable selection/recovery feedback and the retained imported Results view. Sources still has the existing cramped/clipped three-pane mobile layout. Full phone/touch/tab/accessibility acceptance remains open. The nine navigation cases are not full-module or live acceptance. Headless GPU/DBus diagnostics are retained separately from passing functional assertions.

## Preservation and parent release handoff

Original main-based branch remains codex/wb-sources-collections-20261025 at f289ab2b56e5c0f72ca16bd56bb0fa03c29a19b8, source 6aefde2d47dd698d99f888f124cfa1f2aef08fae. Its archive .local/u02/final-source-raw.tar still hashes c4c0410c6751035a9d0bab6f816946044b142e3b051674568777b48be886db76.

Narrative-release adaptation remains codex/wb-sources-release-adaptation-20261025 at 36b4fbb9e63a26a50cbc6085b6256ad06ff66e32, source 4e3468ece208b1b84b7ec476d64802da57c21334, base 6a3af34842ef845760df9cf4034750b05173ebff. Its archive .local/u02/adaptation/final-source-raw.tar still hashes e9ef93fa3baa8c576006b64c9dfecd6f5a894e870f83cce987d9eee0bcfbbf2e. Both prior branch heads and archive hashes were reread after this candidate's validation.

No parent worktree/index, managed app or backend was changed. No push, merge, deployment, source upload, real provider processing, canonical/private-case write, new agent or new chat occurred. Parent controls the independent review and standalone UI release. This candidate has no dependency on the later narrative feature. Any subsequent assembly must retain the tested bytes or independently verify the resulting source.

Private logs, source manifest, screenshots and preservation proof are under .local/u02/live-increment/receipts/. The committed receipt contains hashes/lengths, not private browser-body or screenshot contents.

Governed Docstore related-update retrieval returned HTTP 403. Capture/readback for note:u02_sources_nav_live_increment_20261025 is recorded in VERIFIED.json. Revision publication, indexing and indexed-body readback remain separate states; no indexing job was triggered. This writer is parked pending parent validation. Whole U02 collections/donor work and deployed acceptance remain open.
