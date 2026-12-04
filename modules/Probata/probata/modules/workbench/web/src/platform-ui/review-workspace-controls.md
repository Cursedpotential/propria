# Donor workspace controls for existing readers

Byline: Codex · GPT-6 · 2026-10-21.

This continuation adds six actual copied implementations: Origin UI's clipboard
hook, popover and resizable panels; shadcn's button group and empty-state family;
and the shadcn.io scrolling-dialog example. The files are used by the runnable
`Platform/Review workspace donors` stories. Each donor directory retains its
original bytes, MIT notice, pinned revision, file hashes and adaptation record.

The existing SBV fork and `components/sbv/attachment-preview.tsx` remain reader
and media foundations. Timesketch remains a linked investigation surface. These
shared controls do not introduce another communications renderer or infer links
between source accounts.

## Imports and responsibility

```tsx
import {
  ReviewComparison,
  ReviewSelectionActions,
  ReviewSourceReference,
} from "@/platform-ui/review-workspace-controls";
import { InspectionDialog } from "@/platform-ui/donors/shadcnio/inspection-dialog";
import { Empty, EmptyHeader, EmptyTitle, EmptyDescription, EmptyContent } from "@/platform-ui/donors/shadcn/empty";
```

| Component                | Supported behavior                                                                         | Caller responsibility                                                             |
| ------------------------ | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------- |
| `ReviewSourceReference`  | Collision-aware popup, selectable exact text, copy success/error, optional open action     | Supply the real exact-version locator and existing router callback                |
| `ReviewSelectionActions` | Joined action controls, exact known count or explicitly unavailable count, wrapping region | Exact selected membership, per-action enabled rationale, handlers and persistence |
| `ReviewComparison`       | Keyboard/pointer-resizable desktop panels; one readable active account tab on phone        | Actual SBV/native reader nodes, labels, active phone side, drafts and selection   |
| `InspectionDialog`       | Scrollable long content with visible footer actions, modal keyboard/focus behavior         | Existing attachment/viewer content and source-opening action                      |
| Donor `Empty` slots      | Bounded explanation and recovery action                                                    | Distinguish no selection/no result from query failure or incomplete coverage      |

## Reader composition

```tsx
<ReviewComparison
  left={{ label: firstAccount.label, content: firstAccount.reader }}
  right={{ label: secondAccount.label, content: secondAccount.reader }}
  activeSide={activeSide}
  onActiveSideChange={setActiveSide}
/>

<ReviewSourceReference reference={exactSource.locator} onOpen={openExactSource}>
  Version {exactSource.version} · {exactSource.supportLabel}
</ReviewSourceReference>

<InspectionDialog
  trigger={<Button type="button" variant="outline">Inspect attachment</Button>}
  title={attachment.filename}
  description={sourceDescription}
  actions={<Button type="button" onClick={openExactSource}>Open source</Button>}
>
  {existingSbvAttachmentOrMediaViewer}
</InspectionDialog>
```

The snippet assumes existing reader state and components. The working specimen
renders the retained SBV attachment adapter with a synthetic missing-byte fixture;
it issues no retained-media request. It does not claim a real-source adapter was
integrated or a communication episode reconstructed.

For selection actions, pass existing Buttons inside `ReviewSelectionActions`.
Enable each only when the caller's exact membership and operation are known.
Use `aria-describedby` to connect disabled controls to a visible reason as the
specimen does. An unknown count is `null`, never a fabricated zero.

## Compatibility and adaptations

- **Origin UI → COSS:** `cosscom/ui` revision
  `7e7381e23c0f0d0da11b222eb5ec210fbd045a0c`. The exact copied
  `apps/origin/` subtree has its own MIT license. The current monorepo root is
  AGPL; no code is copied from that root or its Base UI package. This verifies a
  compatible donor path instead of dismissing all COSS code as incompatible.
- **shadcn:** `shadcn-ui/ui` revision
  `ba1503c64472b82256d9de95e2e62c5901a38e8b`. Preserve the group/slot/CVA APIs;
  replace generated style-pack markers and imports with existing semantic
  tokens, current Radix attributes and the retained Separator.
- **shadcn.io:** `shadcnio/ui` revision
  `f4d135abd4fea3f5e8fc5a24533633a0518dc4bd`. Its dialog example retains
  shadcn copyright. Keep its scrolling-body/footer structure, parameterize
  content/actions, and use the existing Dialog/Button. This is code reuse from
  that fork, not a new primitive framework or independent original invention.
- The clipboard hook now cancels stale requests and feedback timers on
  retry/unmount and returns an explicit error for visible manual-copy recovery.
- The popover is bounded by viewport and respects reduced motion. Panel resizing
  uses the already installed v3 `react-resizable-panels` API. Phone behavior uses
  the existing `useIsMobile` and previously adapted ReUI tabs.
- Resize divider pointer/focus targets are enlarged. The inspector preserves a
  visible keyboard focus outline and retains its footer while the body scrolls.

No package manifest, lockfile, router, global theme, canonical source schema,
persistent-review writer or other module's business screen is changed.

## State and integration limits

Parent-owned draft and selection state survives opening/closing popups and the
inspector. Keep state above `ReviewComparison`: switching between desktop panes
and phone tabs remounts the presentation nodes. A child editor's internal state
is not promised to survive that remount. Each native reader retains its own
paging and exact locator contract; the wrapper does not add virtualization.

U04/U05 can pass their existing readers into these slots. U10 supplies persistent
marks, expected revisions, exact multi-page membership and operation outcomes.
The specimen's Add question/Add to chronology actions deliberately say
"requested" and "not saved". They demonstrate callbacks only. Real case-work
commands and navigation must use their existing owning module contracts.

## Remaining donor findings

MynaUI's exact public repository (`praveenjuge/mynaui` at
`3220d5d3e17bfb5d92f1dd830e07e2c4fb364048`) contains only an issue/config stub;
no component source or reuse license was established there. Its web previews
are not treated as a license grant. No Myna code is claimed as copied.

Cult UI's current source was inspected as an alternative. Its additional animated
controls overlap existing functionality or require libraries absent from this
stack; no equivalent is hand-built to claim donor adoption. Shadcnblocks' Kibo
registry was identified as a further compatible-source candidate, but no item is
claimed adopted without a specific source/license/functional check. Decorative
and 3D assignments retain the original outside-first-review-slice disposition.

## Verification

The existing browser harness now also exercises these actual donor imports:
clipboard exact readback and denied-write recovery, selection actions,
desktop keyboard resize, phone account tabs, inspector body scroll with visible
footer, existing SBV missing-attachment state, focus return, parent draft retention
and empty-state recovery. It refuses Windows browser launches. Run in the
authorized VPS devbox, after the standard build/Storybook gates:

```sh
U18_RECEIPT_DIR=u18-continuation-receipts \
SMOKE_BROWSER=/opt/google/chrome/chrome \
node smoke/review-controls.browser.mjs
```

The sibling October 21 handoff records actual results and limitations. Build,
component proof, product integration, deployment and owner acceptance remain
separate states.
