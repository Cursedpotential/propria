# Shared review controls: module usage

Byline: Codex · GPT-6 · 2026-10-20.

This increment **uses a pinned ReUI source fork**, alongside the already retained
shadcn-style Button, Badge, Checkbox and Sheet. See
[the exact fork and adaptation record](donors/reui/UPSTREAM.md).
It adds no runtime packages, global token changes, router or competing grid.
TanStack Router/Query, Storybook and Glide retain their existing roles.

## What module owners can use

Import the small Probata adapters from `@/platform-ui/review-controls`.
The donor's compositional Tabs and Alert exports are also directly available
under `@/platform-ui/donors/reui/` when an adapter does not fit.

| Control                | Owned by this component                                   | Owned by the consuming module                                |
| ---------------------- | --------------------------------------------------------- | ------------------------------------------------------------ |
| `ReviewSourceHeader`   | Wrapping title/summary/status/action layout               | Exact source identity and navigation action                  |
| `ReviewStatusChip`     | Existing Badge presentation                               | Truthful label; no implicit success or promotion             |
| `ReviewSelection`      | Checkbox label, mixed state, disabled explanation         | Selected identities, eligibility, save state and persistence |
| `ReviewDetailsDrawer`  | Existing Sheet modal, focus trap/return, full phone width | Version/locator/details content                              |
| `ReviewResultTabs`     | Forked ReUI tabs, disabled explanations                   | Stable unique tab IDs, active enabled ID, result content     |
| `ReviewResultNotice`   | Forked ReUI alert/title/action slots                      | Actual failure/empty/loading state and retry operation       |
| `ReviewReadingSurface` | Readable width and wrapping controls                      | Reader content, paging, editor drafts and scroll restoration |

```tsx
<ReviewReadingSurface
  header={
    <ReviewSourceHeader
      title={source.title}
      summary={source.sourceLabel}
      status={{ label: source.originLabel }}
      actions={
        <ReviewDetailsDrawer title="Source details" description="The exact source version supporting this result.">
          {sourceDetails}
        </ReviewDetailsDrawer>
      }
    />
  }
  controls={
    <ReviewSelection
      label="Select this source"
      checked={selection.has(source.id)}
      onCheckedChange={(checked) => onSelect(source.id, checked)}
    />
  }
>
  <ReviewResultTabs label="Source and results" value={activeTab} onValueChange={setActiveTab} tabs={resultTabs} />
</ReviewReadingSurface>
```

The example assumes module-supplied state; it makes no backend call.
`review-controls.stories.tsx` is a complete runnable synthetic composition.

## Existing tokens and primitives

Source baseline: Propria `7d9727a46b3ece1f3dbee31991f3942f636eb042`.
`app/globals.css` owns background/foreground, card, muted, accent, primary,
destructive, border, input, ring, radius and font tokens, including dark variants.
The fork consumes those semantic utilities. It does not import ReUI theme packs.
The source manifest records SHA-256 values for the unchanged primitive files.

The existing UI directory includes badge, breadcrumb, button, card, checkbox,
dialog, dropdown-menu, input, label, progress, separator, sheet, sidebar,
skeleton, sonner, switch, table, textarea and tooltip. Reuse these before adding
another primitive. Tab behavior uses existing `radix-ui` 1.6.7
(`@radix-ui/react-tabs` 1.1.21), as pinned in the unchanged lockfile.

## Integration contracts

- U04 can compose its master reader/results using these controls. Supply real
  source/version/locator references and the existing router's return destination.
- U10 supplies independent Hindsight, Known original, Evidence candidate and
  Surreal-selection values, exact membership, expected revisions and save outcomes.
  U18 never writes those records. A checked checkbox alone does not mean saved.
- The specimen is explicitly unsaved React state. Persist/reopen, stale revisions,
  partial saves and cross-page membership remain U04/U10 integration gates.
- Tabs use manual keyboard activation: arrows move focus; Enter/Space selects.
  Inactive contents unmount, so editor drafts belong above the tabs. The owning
  module must restore focus to its supported source locator when opening support.
  The specimen demonstrates this with its synthetic source article.
- Drawers remain modal at desktop and phone widths and return focus to their
  trigger. They use the current app's root theme; a theme scoped only to a nested
  wrapper cannot style the existing Sheet portal outside that wrapper.
- These components do not implement pagination or virtualize large sources.
  Retain the existing Glide and reader paging adapters for that work.

## Donor disposition

The full U18 donor assignment remains in the accompanying handoff inventory.
No donor is declared adopted merely because it is listed.

- **D015 ReUI: source fork used.** Pinned Radix tabs and responsive alert
  implementation, original bytes and MIT notice retained. Its actual code
  supplies the specimen's result navigation and failure/empty/loading surfaces.
- **D013 shadcn:** existing source-owned primitives remain in use; no chart
  package is necessary for this review increment. No fresh shadcn source copied.
- **D014 COSS:** its [official introduction](https://coss.com/ui/docs)
  identifies Base UI as its foundation. A wholesale component import would require
  compatibility adaptation; no Base UI installation is made in this increment.
- **D025 MynaUI:** [official site](https://mynaui.com/) identifies shadcn/Radix
  foundations. Exact candidate source/revision/license remains to be selected.
  No copy is claimed from a marketing preview.
- **D004 morluto:** the provided [URL](https://github.com/morluto) identifies a
  GitHub account, not a specified component/repository. Still unresolved; no copy.
- **D031 Psst.js:** a possible `flesch/psst.js` reference was found, but upstream
  retrieval did not establish identity or license. Still unresolved; no copy.
- **D045 Oculus II:** search located a possible weather-demo reference, but no
  verified primary source revision/license was established. Remains a decorative
  reference and is not installed.

Other assigned donors remain candidates for a demonstrated gap. In particular,
decorative/3D libraries remain inventoried without installation. This does not
replace the owner's instruction to extract useful donor implementation in later
increments.

## Verification scope

Build and lint use the existing scripts. The browser harness uses the repository's
existing Chrome DevTools pipe approach and the already installed Storybook axe
dependency, with an explicit Windows refusal.

On the authorized VPS, after `npm run build-storybook`:

```sh
SMOKE_BROWSER=/opt/google/chrome/chrome node smoke/review-controls.browser.mjs
```

Run Chrome as the devbox's non-root user. Screenshots and JSON remain under
`u18-receipts/`; profiles remain under `to_be_deleted/` for owner-only cleanup.
The handoff records actual results. Component proof does not establish product
integration, backend persistence, deployment or owner acceptance.
