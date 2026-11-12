# Workspace restoration design QA — 2026-11-05

> _Byline: Claude Code · Sonnet · 2026-11-12 (moved from the repo root; content by the 2026-11-05 workspace restoration session)_

**Final result: blocked**

The **S01 workspace shell and compact-card visual review passes for the bounded states below**. The **S02 native Context journey passes its behavioral checks but remains visually blocked** by two reader-host presentation defects. These are source-preview results, not deployment or final owner acceptance. Full processing, Search, Geo, Media, retained-result publication and evidence workflows are outside this acceptance.

## Open findings

- **[P1] Standalone /read mode labels are unreadable.** In the actual dark native reader, inactive Original and Readable buttons render as pale rectangles with pale labels. Twin remains readable. Apply approved dark control tokens and verify normal, selected and keyboard-focused states. Evidence: [standalone reader controls](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/native-read-header-controls-1672.png). This route also retains the earlier Probata shell; the owner is moving the native entry into the approved workspace shell while preserving its complete source tuple and origin return.
- **[P2] Expanded native Context lacks panel inset and control rhythm.** Its Back to Sources link, heading, conversation selector, mode group, download link and branch row begin flush against the panel edge at X≈205. Conversation/branch controls retain utility-style presentation and rows are crowded. Add a scoped panel inset and spacing/token adapter, preserving the viewer, pins and source values. Evidence: [embedded Context controls](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/native-context-header-controls-1672.png).

The native and workspace owners are preparing bounded corrections. Their next combined revision requires a fresh native-route check and visual inspection of both entry paths. The 77 passing assertions below do not clear either visual finding.

## Comparison target and state

- Visual truth: [approved-workspace.png](assets/approved-workspace.png), SHA-256 `03c8f30f95204e5da105ad038305e9e7d68348a7d30b753ac536062f3a296241`.
- Reviewed candidate: commit `b2054686295603350c27b694140a69ef1e892ed8`, [selected overview](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-overview-selected-1672x941.png).
- Reference/candidate: 1672 × 941 pixels, browser device scale factor 1, dark theme, no device frame/browser chrome.
- **State mismatch declared before comparison:** the reference is a populated phone investigation. S01 uses the bounded catalog AI-conversation selection, whose context reports `generation_id: null`, draft declaration and `registered_before_extraction`. S02 separately opens an already retained native generation of the same source. The catalog state must not be generalized to “this source has no processed data.” No phone images, messages, metrics, charts or evidence were fabricated.
- Approved PNG and final selected candidate were displayed in one combined image input at native dimensions using in-memory JPEG75 transport after image-loading tools stalled. Original PNG files were unchanged. Compression precludes exact antialiasing/pixel-color claims; computed CSS and original PNGs support geometry/token statements.
- Focused skip, expanded Metadata/disclosure, Sources controls and both native headers were separately inspected at native dimensions. Final 1440/1280/960 screenshots were individually inspected. Native screenshots clip the unchanged header/control area before conversation bodies. No DOM masking, redaction or source alteration occurred.

## Required fidelity surfaces

| Surface | Assessment |
|---|---|
| Fonts and typography | S01 passes: filenames, headings, values and captions have distinct weights and remain left aligned. Inter is an approved design choice; the PNG never established its font family. “AI conversation,” “Registered before extraction” and “Source dates” are readable. Original version is limited to two 18-pixel lines, with full values available. S02 mode contrast remains open. |
| Spacing and layout rhythm | S01 passes: approximately 182-pixel rail, 54-pixel top bar, main X=204, cards Y=140, 14-pixel gaps, first-row widths 561.1875/420.90625/420.90625 at 1672. The selected row remains 358 pixels and second row Y=512, versus reference roughly 310/Y=462. Sources content is now tallest. The approved component specification makes 310 a **minimum** and permits content growth; this truthful state difference is acceptable. The identifier clamp did not make the whole row 310 pixels. Final 1440/1280/960 have three/two/one columns, readable content and no horizontal overflow. At 960 the rail becomes a Navigation control. Native panel inset remains open. |
| Colors and tokens | S01 passes: card fill `rgb(17,19,21)` (`#111315`) and border `rgb(35,39,43)` (`#23272B`) match approved tokens. Neutral charcoal replaces the blue-gray gradient. Blue accents, quiet card borders, distinct pills and visible true-control edges preserve the hierarchy. Standalone native modes need the scoped correction. |
| Image quality and assets | S01 passes for available assets: unchanged approved PNG supplies the authentic mark through a 30 × 32 viewport at image X=21/Y=9; served SHA matches the approved image. No invented vector/generic mark is passed off as original. Ordinary Lucide controls are an approved adaptation. The full PNG costs 1,758,389 bytes until an authoritative standalone asset exists. Populated bubbles, thumbnails, maps, graphs and workflow circles are not accepted from this source state. |
| Copy and content | S01 passes: Sources and Knowledge Processing have approved names; Context stays distinct from human Messages. Catalog version and Original version are distinct. Missing summaries and unavailable processing remain explicit; no counts are invented. Twelve domains and Context-created-works/reference semantics are intentional owner changes. S02 retains actual titles, IDs, locators and source version. Conversation bodies are omitted from receipts. |

The twelve-card revision intentionally increases document height compared with the nine-card PNG. Vertical scrolling and truthful unavailable states are accepted adaptations; neither waives the native defects.

## Closed S01 findings

| Prior finding | Observed correction |
|---|---|
| Focused skip invisible | Actual Tab gives a visible blue-outlined link at X=8/Y=8, about 148 × 38 pixels; clipping reset, opacity 1, unobscured, no shell shift. [Capture](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-overview-keyboard-skip-focus-1672x941.png). |
| Generic source titles | Sources and Context show actual available `conversations.json`. [Capture](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-overview-selected-1672x941.png). |
| Raw compact enums/long version | Readable labels and two-line clamp; exact values retained in expanded summary/disclosure. [Capture](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-expanded-metadata-disclosure-1672x941.png). |
| Approximate brand | Authentic approved-image region rendered at 30 × 32; identity verified. |
| Sources input lacks border | All four borders 1-pixel solid `rgb(105,117,128)`, visibly distinct. [Capture](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-expanded-package-1672x941.png). |
| Ambiguous version labels | Catalog UUID is Catalog version; preserved provider pin is Original version. |

## Runtime, identity and authorization

The [b205 receipt](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/final-preview-receipt.json), captured from `2026-11-05T21:04:50.524Z`, reports **77/77 assertions passed**, 25 captures, 231 HTTP 200 responses, and zero blocked application requests, runtime exceptions, auth failures, interception failures or CDP event failures. Passing requires actual focus/scroll restoration, pin preservation, no overflow and no browser errors, not merely completed screenshots.

Existing Linux devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-20261104T061320` ran Chrome 157.0.8103.38. No host browser ran. This lane owned Chrome PID 66964, CDP 35989 and its unique profile, then closed only that process. CDP served compiled document/static bytes while authenticated live GET APIs remained at `https://workbench.tilapia-skilift.ts.net`. No API fixture/new proxy was used.

Candidate dist already existed at `/home/kasm-user/workbench-audit/sources-membership-build-20261105-7c1c5cb3c6be53d1/web/dist`. This lane uploaded its bounded helper and wrote evidence under `/home/kasm-user/work/workspace-final-b20546862-20261105`. No deploy, restart, new container/database, broad scan, processing, acceptance, placement or case-data write occurred.

The [dist manifest](../../../.local/workspace-source-preview-20261105/final-b20546862/dist-manifest.json) contains **164 files, 12,989,379 bytes**, SHA-256 `0e0baf622f38b965e9f358b323c6be22ca27be3e6ae3618eb02750c384b5a787`. Every size/hash and absence of extras/symlinks was verified before launch. [Source verification](../../../.local/workspace-source-preview-20261105/final-b20546862/source-commit-verification.json) compares 649 snapshot files to exact Git b205: 208 byte-exact, 440 LF-normalized equivalents, one retained untracked noncompiled `COMPACT-SUMMARY-2026-10-02.md`, zero semantic failures. All 309 compiled source-map `src` contents match the snapshot. Source-manifest SHA-256: `7c1c5cb3c6be53d1fb42d25625aaa3313d9036e11310c1c4b081a281f6b41a73`. Earlier apparent `context-original-preview.tsx` divergence was mixed CRLF/LF; normalized source matched Git.

**There is no current transfer-approval hold.** The owner approved scoped VPS verification at 15:35 EST (“Approve this scoped VPS verification”), covering subsequent source/test/compiled assets on this devbox, excluding environment files, logs, dependencies and Git internals. This superseded the earlier hold. No rejected source payload was relayed by this lane. Current waits concern the two code corrections and their combined build identity.

Observed Coolify deployment history for app `rz41wqhpjfh1rj796ixvjhfs` separately lists deploy `ywztj3fx7jbola5mnnjhmtqg`, commit `5c2db1612e5c564636ebda88bd2b66b779699821`, finished 15:44:57Z. That historical SHA does not establish later in-container/source-mounted file identity. This source preview is not deployed.

## S01 interaction proof

- Sources, Metadata, Provenance and Knowledge Processing open to a focused heading. Back to all cards restores the origin button/scroll and exact unit/occurrence/catalog-version pins.
- Proposed/Completed accurately report unavailable preview and the existing unbound Completed panel, which awaits ADR-0101 canonical-unit-path wiring and loads/saves no completed results.
- All widths have zero document horizontal overflow, corroborated by inspected [1440](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-overview-final-1440x941.png), [1280](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-overview-final-1280x941.png), and [960](../../../.local/workspace-source-preview-20261105/final-b20546862/capture/source-overview-final-960x941.png) captures.
- Catalog unit `206f286e-73be-5f6b-ab8f-81635e1b0f7d`, occurrence `4a5d2fe5-96ca-568e-8582-2212686cb256`, catalog version `fd09411a-1b08-5535-bce8-ef7b8a76fd01`. Its context has no generation selected, distinct from the retained generation below.

## S02 exact-native proof

Native tuple: same unit, member `conversations`, generation `7699a2fe1b80a8a31572146581f35108c0aefd45801e3e71c7888a8bc9eca58e`, conversation `0`, explicitly present empty branch (**All mapping nodes**), node `8f7950eb-3a04-4950-a9bd-e986a4d04a1a`, initial mode `side-by-side`, origin `/workspace?view=units&source_mode=catalog`.

- /read selects the exact article with `aria-current="location"`. The UI exact-original GET was observed before helper comparison GETs, so helper traffic cannot falsely satisfy UI behavior.
- Original/Readable/Twin switch to `original`/`ingested`/`side-by-side`, preserving the complete tuple. Expected panes appear; reload preserves Twin and exact turn.
- Back to all cards → Open Context preserves the tuple; Back to Sources returns to the exact origin path/query.
- Malformed native conversation/generation with valid residual legacy coordinates each show one visible actionable error, no native/legacy reader and no fallback native/context GET. No dispatch occurs.
- Exact pointer `/0/mapping/8f7950eb-3a04-4950-a9bd-e986a4d04a1a/message` and legacy retained conversation return HTTP200 and provider version `4_z114e88e7f165bde198f00913_f106ef4758d9f9ac2_d20260916_m025821_c004_v0402012_t0026_u01789527501264`. In-memory comparison verifies original/projected message, ordered parts, and Readable role/ordered-part equality; this turn has one part. Receipt retains booleans/counts/IDs, not bodies.

**Normalized-backend gate is post-deploy.** Comparison uses the existing retained conversation endpoint without `view=ingested`; response keys are `generation_id, conversation, native_json_pointer, source_uri, source_version_id`. Live handling may ignore `view=ingested`. Legacy compatibility and exact-original equality do not prove the independent normalized endpoint is deployed. `independentNormalizedEndpointTested` is false. No multi-child fork coverage is claimed. Header clips do not establish full body visual acceptance.

## History and next verification

1. [Live baseline](../../../.local/workspace-ui-baseline-20261105/live-overview-1672x941.png): nine old cards, centered placeholders, blue-gray gradient, first row Y=165.
2. Build-1958 restored neutral tokens, Y=140, twelve domains and navigation; Metadata disclosure and focus/layout issues remained.
3. QA2 improved Metadata/navigation, but actual screenshots revealed the invisible skip, generic titles, raw compact labels/long IDs and brand mismatch. First QA2 receipt preserves two interception/two fallback-CDP failures; identical-build diagnostic repeat passed. Cause remains unproven. Both receipts remain. [Pre-b205 report](../../../.local/workspace-source-preview-20261105/final-b20546862/design-qa-before-b205.md).
4. b205 closes all prior S01 findings and passes 77 behavioral gates. Exact native source-mode/return proof passes against the existing backend, but reader contrast/spacing remain open.
5. Next combined revision: verify identity, capture direct native entry and expanded Context in the approved shell; inspect normal/selected/focused mode contrast, 20-pixel inset and un-clipped controls. Rerun the native journey because /read routing changes; retain an overview/control screenshot to check S01 stability. No broader workflow/normalized-backend claim follows.

Full Search/uncataloged discovery, populated human Messages, actual chunk validation, derived-work catalog publication, Geo/Media, draft-edit recovery, full screen-reader/zoom coverage, normalized-backend deployment and owner acceptance remain separate.

**Final result: blocked** — S01 passes for reviewed overview/control states; S02 behavior passes, with reader visual corrections and recapture required.

## Revision 1.0.1 rebuild (Claude Code · Fable 5.1, 2026-11-05 16:58 EST)

The owner rejected the b205/203eb visual result (16:30 EST). The overview was rebuilt to the reference composition (see `docs/design/workspace-system/08-decisions-and-sources.md`, Revision 1.0.1). Local checks: `tsc`, ESLint on `unit-workspace`, 60 workspace contract tests, full `npm run smoke` 274 passed / 0 failed / 8 skipped. Measured in the in-app browser at 1672 × 941 against the live Workbench API (Vite proxy): card rows at y 138–448 / 460–716 / 728–934 (reference 140–450 / 462–718 / 730–936); columns 575 / 430 / 415 px (reference 575 / 430 / 413); right edge 1651 (reference 1652). No card body overflows its row. Expanded Sources (`view=units`) and the native Context return path are unchanged. Not deployed; owner visual acceptance pending.
