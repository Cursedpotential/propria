# U18 donor continuation

Byline: Codex · GPT-6 · 2026-10-21.

## Ownership reservation before edits

Continue in `wb-review-ui-components-20261020`, branch
`codex/wb-review-ui-components-20261020`, from verified clean commit
`06d06a32641624c42b8129e14c67c0f932c69eca`.

Reserved: `web/src/platform-ui/donors/{origin-ui,shadcn,shadcnio}/**`,
`web/src/platform-ui/review-workspace-controls.tsx`,
`web/src/platform-ui/review-workspace-controls.stories.tsx`,
`web/src/platform-ui/review-workspace-controls.md`, existing
`web/smoke/review-controls.browser.mjs`, this handoff and
`docs/handoffs/u18-donor-continuation/**`.

The owner requests actual compatible donor extraction and working components.
The pasted request establishes the existing SBV fork as the communications-reader
basis, with linked Timesketch investigation. U18 supplies shared components around
that reader; it does not create a replacement reader or edit U04/U05 business screens.
Current batch policy admits U18 in the five-chat batch; no new agents/chats are started.

## Source and design reconciliation

The retained SBV adapter `components/sbv/attachment-preview.tsx` already handles
media, missing bytes and metadata fallbacks. Keep it as the content renderer.
Existing `useIsMobile`, Radix primitives, `react-resizable-panels`, Button,
Dialog, Separator, Input and tokens supply the surrounding contracts.

Use actual Origin UI popover/clipboard/resizing code from the MIT-licensed
`apps/origin` subtree of COSS, plus shadcn button-group/empty and shadcn.io's
scrolling-dialog composition. No framework/package/theme migration is needed.
The COSS monorepo root license is AGPL; the copied Origin subtree's explicit MIT
license, pinned path and bytes are retained. MynaUI's public repository resolved
to a stub with no usable licensed component source, so no unlicensed code is copied.

Intent: exact source references, review actions and readable source/account
comparison, with phone tabs rather than cramped side-by-side panes. Reuse the
existing warm-paper/graphite theme, focus accent, 4px spacing rhythm and 16px/24px
reading text. Parent-owned source identity, marks, draft state and save outcomes
remain caller inputs.

## Implemented and actually used

Six source implementations from three further donor sources are now vendored,
adapted and imported by working controls:

| Donor | Copied implementation | Actual use |
|---|---|---|
| Origin UI retained in COSS | `use-copy.ts` | Exact source-reference copy with success/denial recovery |
| Origin UI retained in COSS | `popover.tsx` | Source support popup with keyboard return |
| Origin UI retained in COSS | `resizable.tsx` | Keyboard/pointer-resizable desktop account comparison |
| shadcn/ui | `button-group.tsx` | Joined reference and selected-item actions |
| shadcn/ui | `empty.tsx` | No-second-account explanation and source-chooser action |
| shadcn.io | `dialog-sticky-footer.tsx` → `inspection-dialog.tsx` | Long content inspection with visible footer and existing SBV attachment renderer |

The donor APIs/composition remain recognizable. Imports, generated style-pack
markers and library attributes were adapted to current local contracts. The copy
hook adds cancellation/timer cleanup and explicit errors. Mobile comparison reuses
the existing mobile hook and previously forked ReUI tabs instead of duplicating
panes or introducing another reader. Original bytes, licenses, SHA-256 values and
pinpoint upstream paths are retained under each donor's `upstream/`, `LICENSE.md`
and `UPSTREAM.json`; `.gitattributes` protects the original bytes across platforms.

`review-workspace-controls.tsx` supplies only the Probata-facing source-reference,
selection-scope and comparison adapters. The source inspection dialog and Empty
slots are reusable directly. The sibling `.md` has import and composition examples.
The two Storybook stories exercise all six copied implementations. The retained
SBV attachment adapter is imported rather than replaced, and receives a controlled
missing-byte fixture that issues no retained-media request.

## Verification and evidence

Actual host: ovh-files, devbox
`devbox-pd3xc78ahqkfswq12bpfqgy1-145003736857`, isolated directory
`/home/kasm-user/wb-u18-continuation-20261021`. Chrome ran as non-root `kasm-user`
with its sandbox. No desktop browser or new infrastructure was launched.

- Lint: PASS, zero errors and the same 25 existing warnings; none in this increment.
- TypeScript/Vite build: PASS, existing large-chunk warning retained.
- Existing serial smoke suite: 211 PASS, zero failures, four opt-in product-browser
  tests skipped. The existing build followed by the suite is the smoke script's
  two steps, executed once each after the fixture type correction.
- Storybook build: PASS, including the actual copied components.
- Expanded browser journey: PASS at 390px/1440px, retaining the original U18 checks.
- Exact source locator read back from the real VPS-browser clipboard. A separate
  explicit permission-denied fixture checks that a failed copy removes success
  feedback and exposes manual-copy recovery.
- Selection action callbacks enabled only after selection; context scope stays
  explicit, with no save claim. Source-open callback was also exercised.
- Desktop divider changed panel size through an actual arrow-key event.
  Phone comparison used one readable account tab at a time, at least 340px wide.
- Parent draft/selection survived popup/inspector close and a phone → desktop →
  phone transition. Child-local editor state across remount is not promised.
- Inspector body scrolled while its footer remained within the viewport, and
  Escape returned to its trigger. Existing SBV missing-attachment state was present.
- Donor Empty recovery action invoked the fixture's source chooser callback.
- axe WCAG A/AA checks on both new ready compositions: zero violations and zero
  incomplete checks. This is bounded automated component coverage, not a complete
  product accessibility audit.
- Actual phone, desktop and scrolling-inspector screenshots were visually inspected.
- Final tested source hashes independently matched this worktree for the six
  donor files, adapters, stories and browser harness.

Final gate summary: `u18-donor-continuation/VERIFICATION.json`.
Rendered proof: `u18-donor-continuation/u18-continuation-final-receipts/browser.json`.
All logs/screenshots are synthetic. `attempt-1/` retains the first TypeScript
failure (`live` instead of the existing `LIVE` enum); the correction is in the
fixture. Storybook/runtime success did not bypass that failed compilation gate.
Profiles and the isolated devbox directory are retained for owner cleanup.

## Other donor findings and current boundaries

- MynaUI: exact public repository/revision has only an issue/config stub, with
  no component source or reuse license. No unlicensed preview code was copied.
- Cult UI at `7f031dc812f7bda10213bab62752dd6d080297ff`: inspected copy-button,
  expandable and floating-panel sources require `motion/react` (and the expandable
  also requires `react-use-measure`). The inspected collab toolbar adds avatars and
  theme-specific decoration, rather than an unmet single-owner review function.
  These are concrete compatibility/fit findings, not substitutes hand-built here.
- Shadcnblocks/Kibo at `3d63cdb15b79d972e3dc38a10997987672f9b263`: inspected
  comparison requires `motion/react` and is an image slider; snippet duplicates
  the now-working source copy; dialog-stack is a different interaction without a
  demonstrated need. No unrelated component is installed solely to increase counts.
- morluto resolved to an account containing several agent/development-tool repos;
  the supplied reference still does not identify a particular review UI donor.
  Psst.js/Oculus II remain without a verified primary-source/reuse contract.
- Remaining decorative/3D references retain their explicit out-of-first-review
  disposition. The new donor disposition file preserves all 56 assignments.

## Integration and next ownership

Component implementation, copied-source provenance and controlled runtime proof
are complete for the six implementations above. Product integration, persistent
case-work commands, full source/episode relationships, real media resolution,
large-source paging, deployment, indexing and owner acceptance are not claimed.

U04/U05 can pass the established SBV/native readers and source-opening callbacks
into these components. U10 supplies attributed mark/case-work commands, exact
membership, revisions and per-item outcomes. The specimen's question/chronology
actions are explicitly unsaved callbacks. This task edits no other chat's files,
product router, framework configuration, dependency lockfile or global tokens.

The current local handoff/batch correction and pasted owner direction were read
before edits. The hosted related-update query did not complete within the bounded
attempt; no raw database bypass or Docstore source/index write was attempted.
No push, merge, deployment, real-case write, paid processing, deletion, host action
or new agent/chat was performed.
