# Workspace restoration design QA — 2026-11-05

**Final result: blocked**

This is a review of the S01 workspace shell, compact summaries, and read-only open/return navigation. The browser ran a **source preview, not a deployed release**. The current candidate has passed its recorded runtime/navigation assertions, but the visual findings below require correction and a fresh comparison. Full processing, Search, Geo, Media, retained-result, and evidence workflows are not established by this review.

## Findings

- **[P2] Keyboard skip link receives focus but remains invisible.** In the QA2 screenshot taken after an actual CDP Tab key, the first focused element is the “Skip to workspace” anchor and the shell no longer reflows, but the link is not visible. The focused rule in `workspace.css` sets fixed positioning without explicitly clearing the screen-reader-only clipping/dimensions. Reset `width`, `height`, `clip`, `clip-path`, `overflow`, `white-space`, and `margin` in that focused rule. Recheck computed visible geometry and an actual keyboard-focus screenshot; active-element identity alone is insufficient. Evidence: [keyboard focus](.local/workspace-source-preview-20261105/build-qa2/capture-retry/source-overview-keyboard-skip-focus-1672x941.png).

- **[P2] Generic source titles conceal available identity.** The selected source is `conversations.json`, visible in the persistent header, but Sources says “Selected package” and Context says “Source reader.” The approved reference gives its selected source a meaningful title. Use the available native title or locator basename, with a source-type fallback only when identity is unavailable. This also avoids suggesting that every selected item is a package. Evidence: [selected overview](.local/workspace-source-preview-20261105/build-qa2/capture-retry/source-overview-selected-1672x941.png).

- **[P2] Compact metadata exposes backend enums and expands the first row.** The provider version wraps across four lines; `registered_before_extraction` and `source_dates` remain machine-facing text. At 1672 pixels, the selected first row is 358 pixels high while the empty row is 310; the next row starts at Y=512 instead of approximately Y=464. Apply readable labels without changing native identifiers, constrain the compact identifier to two lines, and retain the complete value in the expanded view and accessible text. This is a density issue supported by the same real-source capture, not a demand to substitute the reference's phone content.

- **[P2] Brand asset fidelity is unresolved.** The reference has Propria's nested/double-cube mark; QA2 uses the generic Lucide Box outline. The approved foundations call for preserving the actual brand asset when available. Locate the existing authoritative asset and use it without redrawing; if it is unavailable, record that precise gap rather than passing the approximate mark as the approved asset. The outline icons used for ordinary controls are an approved Lucide adaptation and are not this finding.

No P0 or P1 failure was observed in the bounded S01 navigation journey. These P2 issues prevent a final visual pass. The complete workflow remains separately incomplete, as described below.

## Comparison target and state

- Visual truth: [approved-workspace.png](docs/design/workspace-system/assets/approved-workspace.png), SHA-256 `03c8f30f95204e5da105ad038305e9e7d68348a7d30b753ac536062f3a296241`.
- Candidate: [QA2 selected overview](.local/workspace-source-preview-20261105/build-qa2/capture-retry/source-overview-selected-1672x941.png), source identity `uncommitted-S01-qa2-on-6d3c258f3`.
- Source and candidate raster sizes: 1672 × 941. Browser CSS viewport: 1672 × 941; `deviceScaleFactor: 1`, dark theme. No device frame or browser chrome is included.
- **State mismatch declared before comparison:** the reference is a populated phone investigation with messages, imagery, chunks, timeline and graph data. The only bounded authorized catalog selection used for runtime proof is a registered, draft AI conversation with no retained processing generation. This review compares the shared shell, type hierarchy, cards, controls, palette, and layout rhythm. It does not compare fabricated phone data against the real draft or claim equivalent populated-reader coverage.
- The same combined image input contained the approved image and QA2 selected screenshot. Image tools stalled, so both were displayed by in-memory JPEG encoding at quality 65 with their original 1672 × 941 dimensions. No image file was edited. This transport compression is unsuitable for exact pixel/color or antialiasing judgments; original PNGs and computed CSS measurements remain the evidence for geometry and tokens.
- Additional QA2 screenshots were displayed together at quality 75 for direct examination of keyboard focus, expanded Metadata with its disclosure open, and returned-card focus/scroll. Text and controls were readable at native dimensions, so no cropped region was needed. The full-view comparison alone was not used to judge the Metadata disclosure or focus behavior.

## Required fidelity surfaces

| Surface | Assessment |
|---|---|
| Fonts and typography | The selected-source title, card headings, field rows, and captions have distinct weights and are left aligned. The approved package explicitly chooses Inter; the original PNG does not identify its font family. Inter versus the unknown source font is therefore an approved choice, not a claim of recovered font identity. No exact antialiasing comparison is claimed from JPEG transport. Raw enums, generic titles, and long-version wrapping remain actionable as listed above. |
| Spacing and layout rhythm | The shell returns to an approximately 182-pixel rail, 54-pixel top bar, X=204 main content, and Y=140 first cards. The previous live baseline began at Y=165. Card gaps are 14 pixels. Empty first-row height is 310 pixels; selected-source metadata expands it to 358, requiring compact handling. At 1440 the overview has three columns, 1280 two, and 960 one with a Navigation control. No captured horizontal overflow occurred. |
| Colors and tokens | Actual card fill is `rgb(17,19,21)` and border `rgb(35,39,43)`, matching approved semantic values `#111315` and `#23272B`. The old blue-gray gradient is removed. Blue icons and pill states, neutral charcoal, subdued dividers, and stronger true control boundaries follow the approved direction. The package deliberately specifies tokens rather than treating a single PNG pixel as the whole palette. |
| Image quality and assets | Actual-source thumbnails and populated phone charts are absent because this draft has no such content; no evidence-like image or result was invented. Lucide control icons are clear and consistent, with category pills separate from rectangular controls. The generic brand cube remains the asset-fidelity finding. Message bubbles, workflow circles, thumbnails, maps and populated charts cannot be accepted from this source state. |
| Copy and content | Sources and Knowledge Processing names, the distinct Context/Messages boundary, and new Geo/Media domains follow owner decisions. Proposed is explicitly unavailable; compact Completed correctly says no retained generation. There are no fake numeric results. Available source identity and human-readable metadata labels still need the fixes above. |

The approved twelve-card/domain revision intentionally changes the original nine-card placement and document height. Vertical scrolling to new domains is expected. Reintroducing the original phone metrics or removing the new cards to fit nine cards into one viewport would be incorrect.

## Browser evidence and limits

The existing Linux devbox `devbox-pd3xc78ahqkfswq12bpfqgy1-20261104T061320` ran Chrome 157.0.8103.38. No browser ran on the owner's host. CDP served only the built document/static assets while preserving authenticated live GET APIs at `https://workbench.tilapia-skilift.ts.net`. No API response was mocked, and non-read application requests were blocked. None were attempted. No deploy, restart, new container/database, source scan, processing, acceptance, placement, or case-data mutation was performed.

The already transferred QA2 bundle has 161 files. Its [manifest](.local/workspace-source-preview-20261105/build-qa2/dist-manifest.json) SHA-256 is `ee97bdb4e9030777ab6571ac29e520b5755f4dd14eb9254141090fa48bb2fde9`; all remote file hashes matched. Container path: `/home/kasm-user/work/workspace-source-preview-20261105/build-qa2/dist`. Only that bounded built-asset bundle was transferred, not the separately blocked source payload. Further transfers are on hold.

The embedded `use-sources-live.ts` in `assets/page-kFo__LJx.js.map` matches commit `a87fd00b0` after line-ending normalization. Embedded raw SHA-256: `182184912b4c6a4757b27c5c78d22ffaaf101bfdaee9d0829423339a889e23e0` (3487 bytes; 66 CRLFs). LF-normalized SHA-256: `15333f696c12f6b64431970f68f3eb9b0c0e6a330052a52d47e5a882c8124944` (3421 bytes), equal to the canonical Git source. This establishes bundle content, not an SSE freshness journey.

The [QA2 repeat receipt](.local/workspace-source-preview-20261105/build-qa2/capture-retry/source-preview-receipt.json) records:

- 15 captures, including 1672, 1440, 1280 and 960-pixel layouts, all without horizontal overflow.
- Sources, Metadata, Provenance and Knowledge Processing open to a focused heading and return to the originating button, with exact unit/occurrence/version pins preserved.
- Sources/Metadata/Provenance return to scroll Y=60; Knowledge returns to Y=300.
- Actual Tab focuses the skip anchor without shifting topbar/main/sidebar geometry. The subsequent visual inspection found it invisible, so this narrower automated assertion does not clear the visual finding.
- Compact Completed correctly reports no retained generation; expanded Proposed reports preview unavailable.
- Live `/api/unit-catalog`, `/api/context-reader/source`, `/api/studio/api/containers`, `/api/studio/api/packages`, `/api/studio/api/scan-roots`, `/api/studio/api/superindex`, and `/api/live` responses were successful.
- Zero blocked application requests, JavaScript runtime exceptions, authentication failures, interception failures, CDP event failures, or HTTP failures in the repeat.

The first [QA2 receipt](.local/workspace-source-preview-20261105/build-qa2/capture/source-preview-receipt.json) remains preserved with two interception and two fallback-CDP failures. The inherited catch omitted the underlying diagnostics; an identical-build repeat with diagnostics passed. The initial transient cause is unproven and is not described as an application defect or silently erased.

The selected record is unit `206f286e-73be-5f6b-ab8f-81635e1b0f7d`, occurrence `4a5d2fe5-96ca-568e-8582-2212686cb256`, version `fd09411a-1b08-5535-bce8-ef7b8a76fd01`, with `generation_id: null`, draft declaration and `registered_before_extraction` metadata state. It is not a populated retained-output proof.

Production remains separately identified by Coolify application `rz41wqhpjfh1rj796ixvjhfs`, deployment `ywztj3fx7jbola5mnnjhmtqg`, source commit `5c2db1612e5c564636ebda88bd2b66b779699821`. The preview is not deployed and is not final owner acceptance.

## Comparison and correction history

1. **Current production baseline:** [live overview](.local/workspace-ui-baseline-20261105/live-overview-1672x941.png) and [receipt](.local/workspace-ui-baseline-20261105/baseline-receipt.json). Nine old cards, centered placeholder treatments, blue-gray gradients, first row Y=165. A real selected-source baseline was also captured in `.local/workspace-source-preview-20261105/live-selected/`.
2. **Initial restoration, build-1958:** [selected overview](.local/workspace-source-preview-20261105/build-1958/capture/source-overview-selected-1672x941.png). Neutral tokens, Y=140 anchor, twelve domains, source-aware compact fields and navigation improved. Expanded Metadata initially hid useful fields behind an editor/disclosure. Knowledge Completed exposed an existing unbound panel truthfully. Independent review identified focused-skip grid movement and control/metric resilience concerns.
3. **QA2:** focused skip no longer moves the grid; expanded Metadata now immediately shows populated source fields while retaining the edit control and exact provenance disclosure. [Metadata evidence](.local/workspace-source-preview-20261105/build-qa2/capture-retry/source-expanded-metadata-disclosure-1672x941.png). All recorded runtime/navigation gates pass in the repeat, but actual screenshot inspection reveals the invisible focused skip link. Combined reference/candidate comparison also leaves generic titles, enum presentation, long identifier density, and brand fidelity actionable. Final result remains blocked pending fixes and a new same-state capture.

## Implementation checklist and remaining scope

- Make the keyboard skip link visibly available on focus and add a visibility assertion.
- Use available native source titles and readable metadata labels while retaining exact native IDs.
- Limit compact provider-version height, preserving the full expanded value; compare first-row rhythm again.
- Resolve the authoritative Propria brand asset.
- After authorized final preview transfer, capture the same real draft at 1672 × 941 and responsive widths, rerun the bounded navigation checks, and compare source/candidate images together again.
- Preserve the explicit unavailability of unwired modules. Expanded Knowledge Completed currently says it awaits canonical-unit-path rewiring (ADR-0101) and loads/saves nothing. This is an existing functional gap, not completed processing.
- Do not claim populated Messages/Context readers, actual chunk validation, full Search, uncataloged discovery, Geo/Media, catalog publication, retained derived-work readback, draft-edit recovery, full screen-reader/zoom coverage, or deployed acceptance from this S01 result.

## Local correction candidate awaiting authorized recapture

After QA2, the local source explicitly resets the focused skip link's clipping and dimensions, uses available source filenames and readable metadata labels, clamps compact identifiers to two lines while preserving full values, and displays the authentic brand region from the unchanged approved PNG. The brand is a native 30 × 32 pixel image viewport; no original vector was found and none was invented. Its unchanged full-reference asset is 1,758,389 bytes, a disclosed transfer cost until a standalone original is available.

The coordinator's independent QA2 inspection added two bounded findings: the Sources new-container-name input had no border width, and two different version identifiers shared the label “Source version.” The local source now gives only the Intake target name/select controls a complete accessible border rule. The catalog UUID is labeled **Catalog version**; the original provider pin is labeled **Original version**. Metadata/source-owner components were not overwritten.

S02 adds native Context selection/return/reopening through the native owner's parser, serializer and viewer. Explicit invalid native pins cannot fall through to a human or legacy reader. The overview shows one actionable selection error rather than repeating twelve alerts. Exact native unit/member/generation and conversation/branch/node/mode preservation have local navigation-test coverage; remote native-reader proof is pending.

These are source corrections, not post-fix visual evidence. New VPS transfers are held pending the coordinator's scoped approval question after another lane's larger source upload was rejected. The already transferred QA2 bundle remains available for read-only checks. No blocked payload was relayed or uploaded by this lane.

**Final result: blocked** — local corrections are prepared; final authorized recapture, visual comparison and native Context browser proof remain outstanding.
