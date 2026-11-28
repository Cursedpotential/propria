# Unit Workspace chunk-reader connection — 30 October 2026

Owner request: wire the retained chunk reader into Unit Workspace, use the real selected source and hosted data, deploy, and verify the actual workflow. Byline: Codex.

## Scope and release

The UI connection is implemented on the prior deployed Workbench parent `6818b9dc3a626cdc4af57bd1ee6b984d7373c36f`. Release tip: `5b104242fccf9b6c8297ef6f00b4aeee706ccecc` (feature commit `05e66e2a15e6f4041294f3b75cc1ebffe7ac7b18` plus one strict-comparison lint correction). Existing branch: `codex/workspace-dashboard-20261029`; existing Coolify app: `xjbuo6drbwjfby75lalk8bk7` on ovh-app. No new worktree, application stack, database, schema, source processing, evidence action or host lifecycle operation.

Exactly five product files differ from the prior deployed parent:

- `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/page.tsx`: existing query provider, exact package URL selection, expanded chunk reader and real source picker.
- `.../unit-workspace/source-picker.tsx`: existing authenticated, cursor-paged source/attempt catalog; recorded processing dates/status and chunk availability remain explicit. Original-file catalog remains at Sources.
- `.../unit-workspace/chunk-data.ts`: source-contract dispatch to the existing human package or Proffer content reader; complete chunk fields, generation and locators preserved in the retained card DTO; no backend/store fallback.
- `.../unit-workspace/chunk-reader.tsx`: retained `ChunkResults`, bounded paging, reload, exact source/version/revision checks, version-pinned selection and ordinary Read/source links. Dev mode does not silently query Live.
- `.../read/page.tsx`: exact native package link back to Workspace chunks. Release applies only that link to the deployed parent; unrelated main-only reader changes are excluded.

Shared checkout/index and unrelated dirty work were preserved. Release commits used private temporary Git indexes, without changing shared main or its index. Local release preparations are under `.local/workspace-chunks-20261030/`; successful VPS build uses `/tmp/workspace-chunks-build/` in the existing devbox. Earlier copies under the mounted desktop were slow/partially contended; retained scratch material was not deleted. All their command sessions subsequently finished.

## Real hosted observations and acceptance limit

The requested **populated fresh-hosted-chunk workflow is not established by this release**. Live authenticated reads, with the existing machine OAuth credential and no substituted responses, found:

1. `/api/proffer/proposal-resources?mode=LIVE&limit=100` returned 200 with 18 rows and another cursor. All 18 returned rows reported no available chunk preview. This is one page, not a claim that every historical operation was exhaustively searched.
2. A selected real returned handle `SqHs_4QCazq3SddFJHd_c4kTVzPSocie` returned 200 from its existing `/api/proffer/previews/{handle}/content` reader. Package and attempt both identify source version `01a144fb-11b6-791d-bf8d-29b4ccfce6c9`; chunks are empty and `chunk_generation` is null. Historical records are not represented as freshly processed rebuild output.
3. The live SuperIndex container has no `PROPRIA_CONTEXT_SURREAL_URL`, database or user binding. Its retained context runtime source is not present in that deployed image. The expected hosted namespace `intake` lists only `workspaces` and `workspaces_fixture_20261028`. `intake/workspaces` has the SurrealFS `file` table, not the retained `context_source/context_generation/context_record` schema. This is scoped configuration/schema inspection, not a claim that every other hosted namespace is empty.
4. Public Workbench `/api/context/categories` returns 404; its deployed package reader is a narrower native-human inspection version. The new picker therefore uses the existing working source-resource catalog. It does not pretend the undeployed category/fresh-source API exists.

Connecting fresh context processing, publishing actual derivative chunks to the agreed hosted schema, and reading the same payload through SurrealFS remain work for the owning context/storage lane. This release does not silently choose a new database or migrate historical output. Rendering real retained records or a no-generation state is a reader-wiring check, not fresh-data acceptance.

## Verification

- Exact release TypeScript/Vite production build passed in the existing VPS devbox using its release source and lockfile installation. Shared main build separately encountered the already documented absent installed `regl-scatterplot` module; no unrelated dependency/source edits were made.
- ESLint passed for all five changed files. Full-tree ESLint found one pre-existing `eqeqeq` error at `src/lib/source-message-preview-client.ts:74`, plus 27 warnings on the deployed parent; it is not reported as passing. A new count-comparison lint error was corrected before the successful final release build.
- Existing `smoke/source-navigation.test.mjs`: 9 passed, zero failed. Three newer smoke filenames initially selected from main were absent from the deployed parent; they were not counted as executed checks.
- Whitespace/diff checks passed; final release changes exactly five allowlisted files (142 additions, 6 removals).
- Exact release Storybook production build passed on the VPS. It establishes component compilation only.
- Existing Coolify commit pin was still the prior SHA. First queued deployment `fwqiqvykzd0ho8v0dxjzhacy` fetched that old pin and was cancelled successfully. Only `git_commit_sha` was updated to the tested release through Coolify and read back; replacement deployment is `kfkrj6q040hdevygceygbb21`.

Browser runs only in the existing VPS devbox with the existing origin-scoped machine OAuth flow; it never intercepts or fabricates source/API responses.

## Deployed result and readback

Deployment `kfkrj6q040hdevygceygbb21` finished. Existing app readback reports `running:healthy`, branch `codex/workspace-dashboard-20261029`, pinned SHA `5b104242fccf9b6c8297ef6f00b4aeee706ccecc`. Running replacement container `workbench-xjbuo6drbwjfby75lalk8bk7-20261030T125329` independently reported healthy. Coolify logs show the exact tested SHA fetched and the production frontend build passing. No authentication settings or data-store settings were changed.

Actual normal-origin browser journey passed with no substituted API/component responses:

1. `/workspace` → expand RAGFlow Chunks → actual source list (18 returned rows) → click actual selected source/version.
2. Authenticated content GET 200; displayed version equals source-list pin; real null generation/zero chunks shown without fabricated rows.
3. Reload chunks keeps selected source; cold bookmark reopens that exact selection.
4. Back returns to all nine Workspace cards without clearing source selection.
5. Desktop and 390px mobile have no horizontal document overflow; screenshots retained and desktop visually inspected.
6. A bookmark with a mismatched source version rejects the response and renders no chunk cards.
7. A Dev bookmark shows the unsupported mode explicitly and does not silently query Live.

Readback artifacts: `.local/workspace-chunks-20261030/browser-result.json`, `desktop.png`, `mobile.png`. Browser receipt SHA-256: `f25ac25d5ee547c708e31c0f9154d4b5f9bdfb17d9ab8c1527977e20565a7f75`. Its `pass` is true and **`freshHostedChunksVerified` is false**. Browser exited successfully; profiles/scratch material were preserved. Earlier attempt 1 timed out during deployment/startup and attempt 2 exposed a harness selector-quoting bug; failed receipts remain on the VPS, and attempt 3 is the successful run. No product change was made to disguise those failures.

Delivery states: **implemented and deployed reader connection; real selected-source/no-generation browser path verified; populated chunk rendering, fresh hosted Surreal/SurrealFS payload readback and owner acceptance remain unverified.** Documentation publication/indexing was not performed by this release lane. This is not a claim that the complete requested fresh-data workflow has been delivered.

## Rollback

If necessary, set this existing app's `git_commit_sha` back to `6818b9dc3a626cdc4af57bd1ee6b984d7373c36f` through Coolify, read back the pin, and deploy the same app. No data/schema migration needs reversal. Do not reset the shared checkout or delete concurrent work.
