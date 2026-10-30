# U02 / H06 browser harness preparation and exact loader adoption

Byline: Codex · GPT-6 · 2026-10-28. Existing U02 `01a17216-be5c-7a62-aacf-f476e0cf3ed3`; parent `01a13a49-2627-7e40-809e-7d71d43177b6`.

## Current state

**Prepared source only. No harness execution, Node invocation, test, build, browser, SSH, network, push or deployment was performed in this allocation.** Local text/Git inspection, explicit source edits, hashes and commits only. The new harness has not even received a Node syntax check; that is a parent-run gate, not an implied PASS.

Same worktree `E:/AI_Workspace/Projects/Propria/_worktrees/wb-unit-workspace-20261028`, branch `codex/wb-unit-workspace-20261028`, clean starting head `324a8de3f260b551ee8c42376a287db927e2036b`. Previous source/proofs/handoffs are preserved; no history rewrite or wholesale cherry-pick.

The parent reported matching VPS results for exact `324a8de`: lint, app build, 33 focused contracts and Storybook all exit 0, with all four H06 stories included. Parent reported full smoke 221 PASS / 1 FAIL / 4 expected browser SKIP, 226 total, with the single inherited decoded-reader alias-loader failure. These results are parent-reported here, not independently rerun. They do not validate the two later test-source commits below.

Parent source review of `ec1b82ebd` subsequently identified one concrete gap: original content always succeeds, so query-state failures do not exercise actual original-reader retry controls. A separate source-only follow-up is assigned to add text/media original-response failure/recovery while preserving this snapshot. That repair and exact parent review are pending at this receipt; `ec1b82ebd` is not ready for browser execution acceptance.

## Separate commits and manifest

| Change | Commit | Repository-relative path | Git blob | SHA-256 of Git bytes |
|---|---|---|---|---|
| Exact reviewed U19 loader correction | `7b385c875915ec315b9d182360561ef28d3a855d` | `modules/Probata/probata/modules/workbench/web/smoke/decoded-reader.contract.test.mjs` | `2939ff785f0b049bbb9d1c33092c8e385ec37a5b` | `242d11a4c3f1bb69f87f707e73d4b2d41ce97cda049b273c852452aca24bd311` |
| New H06 browser harness, 42234 bytes | `ec1b82ebd0352e7a4ba61239d2e00aa250d5a578` | `modules/Probata/probata/modules/workbench/web/smoke/source-workspace.browser.mjs` | `ae3ff214aa08baf7f02e7b4f33eee229cf8a0efb` | `1b7b924edad34bbafa3b13d62e052859a77d0a36d82239c72b8d4e5c9f1ecf05` |

The first file was copied from exactly `fcfb477f202ff184284c9dc22017b8cfd22f507a`, as explicitly allocated by the parent. I read its entire 9-add/1-remove delta, then verified the copied raw blob and SHA-256 match the supplied donor. Its fail-closed unselected sibling guards and negative package-selection assertion are unchanged. No donor proof/history/other file was copied. Browser work remained unstaged while this correction was committed separately.

The harness raw working-copy Git object matched its committed blob, and its LF bytes produced the recorded SHA-256/length. Git whitespace checks passed. No JavaScript import, parse, syntax check, test or execution was used for these observations.

## Confirmed existing interfaces and adaptation sources

- Existing `smoke/source-navigation.browser.mjs` and `smoke/activity-ledger.browser.mjs`: real built app, loopback synthetic HTTP, CDP pipe keyboard commands, bounded DOM waits and screenshots.
- Parent's private `.local/wb-supervision-20261026/u19-release/browser-lifecycle-activity-v3.mjs`, independently read SHA-256 `a83eb57e43238f9efdfbbe08980df0ff7719ad861bef2edf5ff25a46c2c9bcef`: exact returned-child/profile binding, bounded TERM/KILL/wait and finally cleanup before receipt persistence. Its old run/profile is not reused.
- Actual `source-navigation.ts` and Sources row-selection callback: tab-local mode/root/prefix/file scope, selected object/provider pin, checked historical versions, query/filter and grid position. Row reselection clears restored selection, permitting a new actual inspection response.
- Actual `previewProfferSource` and `getProfferSourceText`: inspection scope validation; original text Range, ETag, length and X-Source-Version-Id checks. The fixture responds to those exact contracts.
- Actual `listProfferProposalResources`: requires `scope: context_review_resources` and matching `matter_mode`. The older navigation harness's simplified resource response is not reused as valid history data.
- Actual `SourceMetadataPanel`, `SourceWorkspaceOverview`, `SourceWorkspaceSession`, source media/text/PDF branches and rendered accessible row controls are exercised through built Sources. No component, hook, query client or React provider is replaced in the browser harness. Query/navigation setup uses the existing route and sessionStorage contract; synthetic content is supplied only at HTTP endpoints.

## Prepared coverage

At 390 and 1440 CSS pixels, the harness prepares these actual-app assertions:

1. Original, metadata and workflow card expansion with trusted CDP Enter, Tab, Shift-Tab and Escape. Focus is verified before activation and Escape; modal containment is checked through forward/backward tabbing and attempted background focus. Expanded dialog bounds/overflow are measured and screenshots retained.
2. Compact selected source/provider key, tab-local navigation metadata, workspace and ancestor scroll offsets survive return. The full reader is the same DOM node after close/reopen, retaining its nested scroll and src. Text must actually have a nonzero scroll position. Source change and provider-version change reset the old workspace/reader.
3. Parser controls remain the real production workflow panel. Source/version reset uses actual accessible row selection, not a React prop injection. The new provider version deliberately represents identical bytes and ETag; a checked earlier provider version must remain pinned to v1 after the inspected version becomes v2.
4. Inspection, provenance, history and manifest failures are independent real HTTP responses. Successful retry of one must leave other failures visible. A missing manifest returns 404 and remains an unavailable read, never a manufactured successful empty decode.
5. Text, SVG image, PDF iframe, PCM WAV audio, and browser-encoded VP8 WebM video original branches. Images must decode; audio/video must expose real metadata and retain a seek position. Video encoder absence is recorded as unsupported coverage instead of a false reader PASS.
6. Exposed original/download links are fetched from the existing tab and checked for exact local origin, native key, provider version, ETag, length, bytes/SHA-256 and attachment disposition. The text reader separately exercises the actual Range validation. Every generated original is retained under the private attempt directory.

## Bounded lifecycle and output contract

- Linux-only, fixed `/opt/google/chrome/chrome`, one new private root `/home/kasm-user/.private/wb-u02-h06-20261028/attempt-XXXXXX/chrome-XXXXXX`. No old profile, production URL, credential or environment-selected external destination is used.
- One loopback server serving explicit fixture endpoints and reviewed `dist` assets. Unknown writes are rejected/recorded. Only the existing decoded-exists and unit-lookup read-only POST shapes are admitted. No Process/write control is activated. Fetch interception guards same-origin HTTP on attached page/frame targets; unexpected external requests make the run fail. Browser background networking is disabled and DNS is limited to loopback.
- 10-second CDP commands, bounded condition waits, a 420-second whole-journey deadline, bounded HTTP requests and finite closure/receipt waits. The harness is H06-specific; it does not install or replace a generic supervisor.
- `finally` marks the run stopping and rejects pending CDP commands, then closes/waits **only its returned bound child**. It never signals enumerated unrelated processes. Read-only `/proc` identity/profile checks record previously observed descendants and remaining matching identities; absence must be proven for a passing receipt. PID start ticks distinguish reuse. Profiles/artifacts are retained.
- Cleanup precedes result/cleanup receipt writes, so an artifact persistence failure cannot suppress child closure. Spawn/setup failures after child creation also enter the same finally path. A failed or incomplete cleanup proof fails the run; it is not silently accepted.
- Private outputs: `result.json`, `cleanup.json`, expanded screenshots and synthetic original files. Receipts include harness and dist-index hashes, source transport observations, fixture hashes, assertions, limitations, errors and cleanup evidence. No output is published or deleted automatically.

## Explicit acceptance limits

- This is synthetic transport acceptance of production frontend components, not production backend or source corpus acceptance.
- PDF URL/HTTP/iframe DOM retention is prepared; internal browser PDF plugin rendering and scroll still require direct observation. Trusted Escape is targeted at the host dialog, not claimed inside the PDF plugin.
- Image decoding and audio/video metadata/seek retention do not establish full playback controls, audio fidelity or every codec. Missing WebM encoder support is retained as an explicit coverage gap.
- Original/download bytes are verified with fetch in the same tab. New-tab behavior and OS download UI are not covered.
- Raw/decoded human-message readers, the decoded manifest's path-only identity, all five fixture families and cross-module source-return remain separate gates.
- Genuine route departure/Back/reload remains the existing source-navigation journey; this harness focuses on compact/full return and row reselection. Existing compact Sources phone clipping is not silently accepted by checking expanded modal geometry.

## Parent next actions after review and a fresh execution grant

Review the exact new harness and cleanup source first, retaining previous failed logs. Read back the two blob pins above and match the existing built app/source/dependency receipts. The application/Storybook source itself is unchanged after the already reported matching build; do not infer a need to repeat an unrelated full build.

Justified next checks, to be executed by the parent on its authorized runner only:

```text
node --check smoke/source-workspace.browser.mjs
node --test --test-concurrency=1 smoke/decoded-reader.contract.test.mjs
node smoke/source-workspace.browser.mjs
```

Any further regression or full-suite rerun should follow concrete new findings and the parent's gate requirements. The above commands were not run here. Source readiness, parent review, matching test success, browser acceptance, publication/indexing and deployment remain separate states.
