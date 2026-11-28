# S01 — Workspace shell and compact overview

Status: implementation after owner “Begin”, 2026-11-05 14:26 EST.
Baseline: 1.0.0-rc.1; reviewed digest `c4fdec8d40f9ae5ce528da0752b0ce94f4a551ddafdde7847eea51b35c19609f`.

Restore the approved PNG's neutral surfaces, fine edges, proportions, type hierarchy and content-specific summaries. Apply twelve-domain composition, read-only compact cards, named open/return and distinct expanded work. This slice does not certify all new domain integrations.

Visual target: 182px rail,54px header,first row around y140 at1672px,14px gaps, varied proportions/shapes; additional rows scroll normally. Inter is bundled from rsms/inter with exact font/license provenance in web/public/fonts/inter/UPSTREAM.json.

Contracts: useContextSource/readContextSource for retained source/metadata/provenance; bounded readContextRecords for coherent source-pinned previews; PreviewSelection and existing Go/SBV read for raw messages; Dremio Sources uses current selection/membership APIs; UnitProcessProgress remains expanded-only. Proposed knowledge preview and unbound new summaries show their actual capability state, never fake results. No false /read link labeled Search.

Ownership: this chat owns page.tsx,workspace-state.ts,workspace-summary.tsx,workspace.css,workspace-tokens.css and font assets. Reader owner edits context-message-reader.tsx with public props unchanged. Sources, native ChatGPT, backend, placement and Docstore owners keep their files. Shared-main merge/push belongs to coordinator01a1a9be-ae35-7531-9c9c-2674d738437b.

Proof: required lint/build/smoke/Storybook; existing VPS/devbox browser only; compare exact reference and current source/deployed rendering at1672x941; test open/back/focus, source pins and narrow desktop. Existing live baseline at .local/workspace-ui-baseline-20261105 is empty-selection atdeployed5c2db1612. Empty-state capture does not certify populated summaries. Application mutation requests are blocked in read-only capture. No host browser, new database/container or invented source data.

## Implementation and verification record

The source now renders the approved twelve-card composition and semantic tokens. Card headings are full-width named Open buttons. Expanded modules retain their component state when returning to the overview; return restores the originating card's focus, window scroll and source parameters. Sources live subscriptions follow visibility. A later source-identity change still remounts readers; durable drafts across different source selections need a separate contract.

Sources inventory says **Working containers / Cataloged units**, without inferring acceptance or placement. Metadata and Provenance use the exact existing source selection. Human Messages and AI Context use their verified native source types. Knowledge Processing keeps Proposed / Completed separate; an absent generation is explicitly distinguished from retained output. No sample records, inferred totals or demonstration chart data were added.

The existing Sources, reader, chunk and processing components remain in expanded views. Expanded Metadata shows its actual fields immediately, retaining the existing editor and provenance disclosure. First-class Search is visibly unavailable pending its own integration. Timeline, Geo Data, Graph, Claims and Audio & Video summaries expose unknown states instead of fabricated counts. The current canonical Completed knowledge view still reports its existing ADR-0101 rewiring gap. These are remaining integration gates, not completed domain workflows.

Initial candidate `build-1958` used actual authenticated read APIs with substituted candidate static assets, not fixtures or production deployment. Its receipt is `.local/workspace-source-preview-20261105/build-1958/capture/source-preview-receipt.json`. All 161 transferred dist-file hashes matched. Sources / Metadata / Provenance / Knowledge open-and-return checks preserved exact pins, focus and nonzero scroll; 1672, 1440, 1280 and 960 pixel layouts had no horizontal overflow. No application writes were attempted. The exact live AI source was a draft registered before extraction, with no retained generation; it cannot prove populated retained-message or chunk behavior.

The follow-up QA changes fix skip-link grid reflow, long metric and lineage wrapping, accessible metadata-control boundaries, and immediate expanded metadata visibility. `build-qa2.log` records a successful fresh production build. The final visual comparison and interaction receipt are recorded in the project-root `design-qa.md`; source-preview and deployment results must remain distinct.

The normal smoke suite includes the six new URL/source-pin navigation cases. After the approved token contract replaced the retired literal-color assertion, the suite passed 261 tests with zero failures and eight expected environment-gated skips (269 total). Windows `core.autocrlf` had changed all 104 pinned Dremio originals' checkout bytes. Each canonical Git blob already matched its upstream hash. A donor-local `.gitattributes` protects only the 104 exact paths with `-text`; guarded restoration and backups retained all original hashes and produced no tracked donor content change. Evidence: `.local/workspace-source-preview-20261105/donor-eol-backup/`.

Sources freshness on reactivation/reconnect is owned by the Sources chat. Native AI reader URL parsing and `/read` mounting are owned by the native-adapter and reader chats. Those later changes require combined-candidate checks; this slice does not claim their completion. Shared-main release remains with the coordinator and sole release owner.

## Prepared local candidate

The final local source includes compact two-line identifiers with full values preserved, readable metadata labels, original filename fallbacks, visible fixed keyboard skip navigation, complete Sources target-input borders, and separate **Catalog version / Original version** labels. The brand uses the exact reference's native raster mark through an image viewport; `public/brand/README.md` records its provenance and full-image transfer cost. There is no invented vector replacement.

The shared token import now registers bundled Inter for direct `/read` entry as well as the workspace. Dependency commits: `9269c12ad` (tokens/router pointer) and `2e6d94548` (font/declaration). The separate S02 brief records exact native Context return/reopening behavior.

Final local checks: production build passed; full required smoke passed **271 / 279 tests, zero failures, eight environment-gated skips**; lint passed with zero errors and 41 warnings; Storybook build passed. Logs are in `.local/workspace-source-preview-20261105/` (`build-prepared-final.log`, `smoke-release-candidate.log`, `lint-release-candidate-final.log`, `storybook-release-candidate.log`). The lint configuration excludes only generated `.remember` agent metadata, whose temporary timestamp file had otherwise been mistaken for app TypeScript. No memory files were removed or modified.

The package verifier passed all 47 checks with the approved digest unchanged. The owner authorized subsequent scoped Workbench source, test and compiled-asset transfers to the existing VPS devbox at 15:35 EST on November 5. The earlier transfer hold is superseded; credentials, logs, dependencies and Git metadata remain outside that transfer scope. Existing QA2 artifacts are preserved.

The independently archived `f291dce68a25c4141166d9d524ef0d603828eb6f` source also passed the full smoke suite (271 passed, zero failures, eight environment-gated skips), lint (zero errors, 41 warnings), production build and Storybook build. Its receipts are in `.local/workspace-source-preview-20261105/exact-f291dce68/`. This is an intermediate combined-source check, not the final Sources candidate or deployment acceptance. The final candidate's VPS gates, visual comparison and native-reader results belong in `design-qa.md` with their exact revision and manifest.
