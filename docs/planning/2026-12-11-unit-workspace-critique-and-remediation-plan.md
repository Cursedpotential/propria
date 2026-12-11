# Probata Workbench — Unit Workspace Critique & Remediation Plan

**Date:** 2026-12-11 (Eastern)  
**Scope:** `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/` (working tree including uncommitted diff on `page.tsx`, `workspace-chrome.tsx`, and `src/lib/sbv-viewer-link.ts`)  
**Related:** [Workbench delivery plan (2026-12-10)](2026-12-10-workbench-delivery-plan.md) · [Workspace design approval](../design/workspace-system/APPROVAL.md) · [Approved reference PNG](../design/workspace-system/assets/approved-workspace.png) · [Major donors](../DONORS.md) · [Workbench web AGENTS](../../modules/Probata/probata/modules/workbench/web/AGENTS.md)

> **Evidence boundary:** Source code + visual-reference (`approved-workspace.png`) inspection only. Per `modules/Probata/probata/modules/workbench/web/AGENTS.md`, no browser or dev server was launched on the Windows workstation. Live rendered contrast, DOM geometry, keyboard focus traversal, and responsive behavior remain **unverified** until checked in the VPS devbox (`ovh-files`) browser.

---

## 1. Critique Summary

### Design Health Score (Source-Inspected Scope)

*Qualitative heuristic judgment over inspected source code — not measured user outcomes or live browser proof.*

| # | Heuristic | Score | Key Finding |
|---|-----------|-------|-------------|
| 1 | Visibility of System Status | 2/4 | Honest loading/error/truncation states, but root scrollbars are hidden (`workspace.css:85-91`), fixed-height cards silently clip overflow, `<1440px` breadcrumb hides current page leaving a trailing `/`, and `AnalysisGraph` alerts use undefined `.pk-bad`. |
| 2 | Match System / Real World | 2/4 | Strong forensic domain framing, but `"Your containers"` vs `"Cells"` conflicts in one card (`container-summary.tsx:83,102`) and internal terms leak (`analysis/main`, `resolution_state`, `Review P1/P2/P3`, placeholder `katrina_kinzel`). |
| 3 | User Control and Freedom | 2/4 | Good focus/scroll restoration returning to overview (`page.tsx:198-227`), but `Messages` hard-exits the shell via `window.location.assign` / `replace`, breaking the unified frame and Back history; no `Esc` dismiss for expanded views or mobile nav. |
| 4 | Consistency and Standards | 1/4 | Widespread inert controls ported from the static mockup (`Copy`/`Info` SVGs, disabled-looking-active tabs, fake `Events ▾` dropdown, dead `...` menus); nested `.pw-card` clips Timeline/Claims rows at `206px`; Timeline filter inputs are unstyled. |
| 5 | Error Prevention | 2/4 | Exact source/version pinning prevents silent mix-ups, but `open("viewer")` now hijacks source-pinned readers (`page.tsx:194-197`), disabled buttons look nearly active (`opacity: 0.85`), and Place lanes require typing raw person slugs by hand. |
| 6 | Recognition Rather Than Recall | 2/4 | Rail items pair icons with visible text labels and `WaitingOnYou` surfaces blocked reviews, but 15 ungrouped rail items, 6–8 `Unavailable` overview stubs, and truncated IDs with dead Copy icons raise recall load. |
| 7 | Flexibility and Efficiency | 1/4 | Persistent Agent Chat dock is useful, but there are zero keyboard shortcuts (`/` search, `Esc`, dock toggle), no batch review actions, and the default-open `380px` dock crushes the 3-column grid at `1440px`. |
| 8 | Aesthetic and Minimalist Design | 2/4 | Approved dark charcoal/blue-slate palette (`workspace-tokens.css`) is disciplined and free of decorative gradients/glow, but 11 cards (many `Unavailable` stubs with ragged heights) + 15 rail items + sticky banner + `380px` dock create uncurated density. |
| 9 | Error Recovery | 3/4 | Specific, non-blaming error states with `role="alert"`, explicit partial/truncation notices, and `ChatError` retry. Gaps: `AnalysisGraph` alerts are unstyled and lack retry; `SourcesHome` errors clip inside the `310px` card. |
| 10 | Help and Documentation | 1/4 | Plain inline copy on unwired states, but no contextual definitions for `P1/P2/P3`, `resolution_state`, or `Eastern midnight`, and the `Help` link from `approved-workspace.png` is missing from the rail. |
| **Total** | | **18/40** | **Poor** (source-inspected scope) |

**Cognitive Load Checklist:** **8 / 8 failures (Critical)** — simultaneous choice overload (15 flat rail items + 11 cards + sticky `Waiting on you` + open 380px dock), flat action hierarchy with no clear primary CTA, recall required for internal `Person key` slugs and shell exits, unwired cards exposed upfront, weak grouping and ragged card heights, source/cell identity repeated across 4 regions, conflicting internal jargon (`containers` vs `cells`), and trial-and-error required to tell real controls from inert mockup glyphs.

### Composition Verdict

Preserve the owner-approved **dark charcoal / blue-slate token system** (`workspace-tokens.css`) and dense investigative purpose (`APPROVAL.md`, `DONORS.md`). The defects are structural: grafting a `380px` right-side chat dock, 11 overview cards (mostly unwired stubs), a sticky `40dvh` review banner, and literal static-PNG glyphs onto a fixed-height 3-column grid originally sized for 9 cards without a dock produces silent CSS clipping, crushed columns at `1440px`, ragged rows, and deceptive dead controls.

### What's Working

1. **Honest data states & provenance discipline:** Loading, error, truncation, missing pins, and unwired surfaces are stated explicitly (`workspace-summary.tsx:80-100`, `waiting-on-you.tsx:252-272`, `analysis-timeline.tsx:183-220`) — nothing fabricates counts or completion.
2. **Cohesive dark token ramp:** `workspace-tokens.css` uses a tight neutral ramp (`#0d0e0f` → `#1c1f23`), one blue accent (`#5aa8f7`/`#2f7ff0`), semantic status tokens, `tabular-nums`, and `prefers-reduced-motion` (`workspace.css:2376-2381`).
3. **Focus/scroll restoration & single mounted chat controller:** Returning from expanded views restores originating button focus and scroll position (`page.tsx:198-227`); `AgentChat` stays mounted across route/dock moves via portals (`page.tsx:501-507`).

---

## 2. Priority Issues Register

| ID | Sev | Area | Exact Location | Observed Defect |
|----|-----|------|----------------|-----------------|
| **F1** | **P0** | Layout / Clipping | `analysis-timeline.tsx:289,344,380`, `workspace.css:669-678,773-777` | `EventRow`, `ClaimRow`, and `PlaceRow` reuse `className="pw-card p-3"` inside `.pw-expanded > .pw-card`. Only direct children override height, so every expanded Timeline/Claims row is locked to `height: 206px; overflow: hidden;` on desktop (`>=1000px`), clipping timestamps, verbatim quotes, source anchor links, participants, and `<details>` accounts. |
| **F2** | **P0** | Layout / Clipping | `container-summary.tsx:115-133`, `workspace.css:679-681,826` | `SourcesHome` stacks `B2Search` (+ up to 4 results), `CreatedContainers`, `CreateContainer`, `ProposalsLink`, and `StatStrip` inside a fixed `310px` `overflow: hidden` card. Running a search silently clips the create form, errors, and inventory totals. |
| **F3** | **P0** | Routing / State | `page.tsx:194-197,514-518,678,706-714`, `workspace-chrome.tsx:154-156` | Uncommitted `open("viewer")` unconditionally calls `window.location.assign(messageTablesHref(containerId))`, hijacking pinned human-messaging readers (`ContextMessageReader`, `SourceMessagePreview`, `UnitIntakeWorkspace`) and breaking "Open selected source reader" (`page.tsx:678`). Unpinned exits drop the shell + `AgentChat` with no external-link cue; `MessageTablesRedirect` uses `window.location.replace`, breaking Browser Back. |
| **F4** | **P1** | Affordance / Trust | `workspace-summary.tsx:377,384,391,469,763,770,777,808-816`, `analysis-timeline.tsx:107-109,167` | Inert mockup controls styled like interactive UI: decorative `<Copy>`/`<Info>` SVGs in `ProvenanceSummary`/`NativeSummary`, disabled `<Tabs>` without `onChange` styled identically to active tabs (`workspace.css:1042-1045`), fake `<span className="pw-select">Events ▾</span>` dropdown, and inert `<MoreHorizontal />` (`...`) on every claim row. |
| **F5** | **P1** | Responsive / Density | `workspace.css:350,659-688,2197-2206`, `workspace-chrome.tsx:168-188`, `workspace-summary.tsx:859-871` | Breakpoint `max-width: 1439px` ignores the default-open `380px` chat dock, squeezing right-column overview cards to `~240px` at `1440px` (`~60px` per tile). Left rail has 15 flat ungrouped entries; 6–8 `NOT_WIRED` overview cards collapse to `height: auto; align-self: start` beside fixed-height cards, creating jagged rows. |
| **F6** | **P2** | Accessibility / HTML | `workspace-summary.tsx:396-415,782-796`, `workspace.css:85-91,223-228,403-407,2249-2250` | Orphan `<dt>`/`<dd>` rendered outside `<dl>` in `ProvenanceSummary` and `NativeSummary`; root document scrollbars completely hidden (`scrollbar-width: none` / `width: 0`); `.pw-button:disabled` (`opacity: 0.85`) barely differs from active; coarse-pointer hit targets (`24–32px`) below 44×44px. |
| **F7** | **P2** | Missing CSS / Copy | `analysis-graph.tsx:162,180,318`, `analysis-timeline.tsx:419-467`, `container-summary.tsx:83,102`, `workspace.css:436-450,2216-2218`, `page.tsx:308` | `AnalysisGraph` alerts use `.pk-bad` (only defined in `package.css`, not loaded by `unit-workspace`) and reference `"Events in order"` instead of `"Events by date"`; Timeline filter `<input>` controls are unstyled and hardcode `placeholder="katrina_kinzel"`; `ContainerSummary` mixes `"Your containers"` and `"Cells"`; `<1440px` breadcrumb hides `span[aria-current]` leaving a trailing `/`; duplicate `.pw-waiting` block; unreachable `MediaSummary` dead code. |

### Persona Red Flags (Heuristic Walkthrough — Not User Research)

- **Impatient Power User ("Alex"):** Zero keyboard shortcuts (`/` search, `Esc` collapse, dock toggle); `Messages` hard-exits `/workspace` and drops `AgentChat`; expanded Timeline/Claims rows clip at `206px`; 15 flat rail items and one-at-a-time `WaitingOnYou` triage slow repetitive review.
- **Accessibility-Dependent User ("Sam"):** Orphan `<dt>`/`<dd>` outside `<dl>`; hidden root scrollbars; disabled controls nearly indistinguishable from enabled; small (`24–32px`) icon/tab targets; unstyled `AnalysisGraph` alerts. *(Live focus order, `WaitingOnYou` polling announcements, and 200% zoom remain untested until VPS browser verification.)*
- **Deliberate Stress Tester ("Riley"):** B2 search clips `CreateContainer` and `StatStrip` inside the `310px` card; `<1440px` breadcrumb leaves a dangling `/`; clicking `Copy`, `Events ▾`, `...`, or preview tabs fails silently; `One event` references a non-existent `"Events in order"` tab.

---

## 3. Owner Decisions Needed Before Execution

> [!IMPORTANT]
> **Decision 1 — Unpinned `Messages` navigation (`/sbv/`):**
> Fixing the P0 hijack on **source-pinned** message views is mandatory either way. When **no** specific message source is pinned and the user clicks **Messages** (rail or card):
> - **(A — Recommended)** Same-tab navigation to `/sbv/` with an explicit external-exit cue (`ArrowUpRight` icon + tooltip `"Opens SBV message tables"`) using standard link / `assign` navigation (never `replace()`) so Browser Back returns to `/workspace`.
> - **(B)** Open `/sbv/` in a new tab (`target="_blank" rel="noopener noreferrer"`) so the active `AgentChat` session and `Waiting on you` bar stay mounted in the Workbench tab.

> [!WARNING]
> **Decision 2 — Unwired (`NOT_WIRED`) cards on Overview:**
> - **(A — Recommended)** Move unwired overview cards into a single collapsed disclosure below active cards (`"Not yet connected (N)"`) so active cards align cleanly and carry immediate visual priority.
> - **(B)** Keep unwired cards in their 4-row grid positions, but restore uniform row heights so they stop collapsing into jagged stubs.

> [!IMPORTANT]
> **Decision 3 — `SourcesHome` compact card (`310px` clipping):**
> - **(A — Recommended)** Change overview row 1 from fixed `height: 310px` to `min-height: 310px; height: auto;` so `B2Search` results, `CreateContainer`, errors, and `StatStrip` never clip.
> - **(B)** Enforce `unit-workspace/AGENTS.md` (*"Compact cards are read-only"*) by showing only the cell list + inventory strip on the compact card and keeping `B2Search` + `CreateContainer` in the expanded Sources view.

> [!NOTE]
> **Navigation label alignment (`2026-12-10-workbench-delivery-plan.md`):**
> Per [2026-12-10-workbench-delivery-plan.md](2026-12-10-workbench-delivery-plan.md#reconciliation-needed-before-implementation), replacement top-level navigation labels (e.g., for Sources) remain open under TASK-72 / TASK-11. Phase 4 below **groups** the existing rail entries without renaming settled section labels.

### Open Questions

1. **Place Lanes person filter (`analysis-timeline.tsx:458-467`):** Keep a styled text input with a generic placeholder (`"person_key"`) for now, or wire a `<datalist>`/`<select>` from an existing Reference/Analysis people endpoint?
2. **Keyboard shortcuts:** Include minimal shell shortcuts in this pass (`Esc` to collapse an expanded module or close mobile nav; `/` to focus Search outside inputs), or defer shortcuts to a separate pass?

---

## 4. Phased Implementation Plan

Execute in strict order: **Phase 1 (P0 Clipping)** → **Phase 2 (P0 Routing)** → **Phase 3 (P1 Inert Controls)** → **Phase 4 (P1 Layout & Rail)** → **Phase 5 (P2 Semantics, CSS, Copy & Contract Tests)**.

---

### Phase 1 — Fix Desktop Clipping on Expanded Timeline/Claims & Sources (F1, F2)

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace.css`
- Remove fixed `height` from base `.pw-card` and scope fixed overview heights strictly to `.pw-grid:not(.pw-expanded)`.
- Allow row 1 (`Sources` / `Metadata` / `Provenance`) to grow via `min-height` (if Decision 3A is chosen).
- Add `.pw-record-card` for nested Timeline/Claims/Place items using `--pw-color-surface-raised` separation (`height: auto; overflow: visible;`).

```css
.pw-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  border: 1px solid var(--pw-border);
  border-radius: var(--pw-radius-card);
  background: var(--pw-color-surface);
  overflow: hidden;
}
.pw-grid:not(.pw-expanded) .pw-card {
  height: var(--pw-layout-overview-row-analysis-min);
}
.pw-grid:not(.pw-expanded) .pw-grid-row:first-child > .pw-card {
  min-height: var(--pw-layout-overview-row-source-min);
  height: auto;
}
.pw-grid:not(.pw-expanded) .pw-grid-row:nth-child(2) > .pw-card {
  height: var(--pw-layout-overview-row-reader-min);
}

.pw-record-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  height: auto;
  overflow: visible;
  padding: 14px 16px;
  border: 1px solid var(--pw-border);
  border-radius: var(--pw-radius-inset);
  background: var(--pw-color-surface-raised);
}
```

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/analysis-timeline.tsx`
- Lines `289`, `344`, `380`: replace `<li className="pw-card p-3">` with `<li className="pw-record-card">`.
- Lines `535–566`: add consistent horizontal padding (`px-5`) to the module status caption and `<ul>` list so records align with `.pw-module-tabs` (`padding: 12px 20px`).

---

### Phase 2 — Fix `Messages` Routing Hijack & External-Exit Signposting (F3)

```mermaid
flowchart TD
    A["Click Messages (Card / Rail) or onOpen('viewer')"] --> B{"messageSourceLinked?\n(selection | raw | handle | context_unit | unit | raw_message_source | view=reader)"}
    B -- Yes --> C["Stay in /workspace?view=messages\nRender ContextMessageReader / SourceMessagePreview / UnitIntakeWorkspace"]
    B -- No --> D["Navigate to /sbv/?container=..."]
    D --> E["Show ArrowUpRight external-exit icon + title"]
    D --> F["Use standard link / assign (preserve Browser Back)"]
```

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/page.tsx`
- Define one shared boolean `messageSourceLinked` in `WorkspaceSession` and pass it into `ExpandedModule` so `open()` and `ExpandedModule` cannot diverge:
```tsx
const messageSourceLinked = Boolean(
  selection ||
    raw ||
    handle ||
    packageId ||
    legacyParams.has("raw_message_source") ||
    legacyParams.get("view") === "reader"
);
```
- Line `194`: gate the `/sbv/` exit on `!messageSourceLinked`:
```tsx
const open = (section: WorkspaceSection) => {
  if (section === "viewer" && !messageSourceLinked) {
    window.location.assign(messageTablesHref(containerId));
    return;
  }
  ...
```
- Lines `434–437`: on the `Messages` overview card button, render `<ArrowUpRight size={18} aria-hidden="true" />` instead of `<ChevronRight>` when `!messageSourceLinked`, with `aria-label="Open Messages in SBV tables"`.
- Lines `514–518` (`MessageTablesRedirect`): stop calling `window.location.replace(href)` in `useEffect` (which breaks Browser Back); render an explicit state/button `<a className="pw-button pw-primary" href={href}>Open SBV message tables</a>` or guard `assign` without wiping history.

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace-chrome.tsx`
- Pass `messageSourceLinked?: boolean` into `WorkspaceRail`.
- Lines `154–156`: only render `<a href={messageTablesHref(container)}>` (with trailing `<ArrowUpRight size={14} aria-hidden="true" />` and `title="Opens SBV message tables"`) when `!messageSourceLinked`; when a message source IS pinned, let `onSelect("viewer")` expand the in-shell reader.

---

### Phase 3 — Eliminate Inert Mockup Controls (F4)

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace-summary.tsx`
- **Provenance & Native Copy buttons (lines `373–393`, `758–780`):**
  - Replace inert `<Copy size={15} aria-hidden="true" className="pw-field-glyph" />` with a small `CopyValueButton` component (`navigator.clipboard.writeText(rawValue)`, swaps `<Copy>` → `<Check>` for 1.5s, announces `"Copied"` via `aria-live="polite"`, hidden when value is absent/`"—"`).
  - Remove inert `<Info size={15} aria-hidden="true" className="pw-field-glyph" />` on `Version Pin` (or replace with a real accessible disclosure/tooltip).
- **Read-only `<Tabs>` in `ReaderSummary` (`469`) & `NativeSummary` (`808–816`):**
  - When `onChange` is omitted, do not render disabled segmented buttons styled identically to active tabs. Render a quiet section caption (e.g., `Messages preview` / `Conversations preview`) until real sub-tabs are wired.
- **Dead code cleanup (lines `692–710`):** Delete unreachable `MediaSummary` and its 48-bar placeholder waveform (`.pw-wave` in `workspace.css` if unused elsewhere).

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/analysis-timeline.tsx`
- Lines `107–109`: remove fake dropdown `<span className="pw-select" aria-hidden="true">Events <ChevronDown size={14} /></span>`.
- Line `167`: remove inert `<MoreHorizontal size={16} aria-hidden="true" className="pw-muted" />` from claim preview rows.

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace.css`
- Line `1614`: update `.pw-claims > li` from `grid-template-columns: 16px minmax(0, 1fr) auto 16px;` to `16px minmax(0, 1fr) auto;`.
- Add `.pw-inline-icon-button` styling for real copy buttons with `:hover` and `:focus-visible` states.

---

### Phase 4 — Container-Aware Responsive Grid, Rail Grouping & Overview Curation (F5)

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace.css`
- Add `container: workspace-main / inline-size;` to `.pw-main`.
- Drive overview column count from `.pw-main` inline width instead of viewport width so opening/closing the `380px` chat dock at `1440px` reflows cleanly without crushing cards to `240px`:
```css
.pw-main {
  min-width: 0;
  padding: 16px var(--pw-layout-main-inset) 24px;
  container: workspace-main / inline-size;
}
@container workspace-main (max-width: 1059px) {
  .pw-grid:not(.pw-expanded) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .pw-grid:not(.pw-expanded) .pw-grid-row {
    display: contents;
  }
}
@container workspace-main (max-width: 679px) {
  .pw-grid:not(.pw-expanded) {
    grid-template-columns: minmax(0, 1fr);
  }
}
```
- Add `.pw-sidebar-group` header styles (`11px`, uppercase, `letter-spacing: 0.08em`, `--pw-color-text-muted`, `margin-top: 10px`) for rail grouping.
- Enforce `44×44px` minimum hit targets under `@media (pointer: coarse)` / `max-width: 999px` for `.pw-chat-dock-button`, `.pw-waiting-toggle`, and `.pw-navigation-toggle`.

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace-chrome.tsx` & `workspace-sections.ts`
- Organize the 15 flat rail entries into 4 visual groups (preserving existing labels per the Dec 10 delivery plan):
  1. `Workspace`
  2. **Sources & Readers:** `Sources`, `Messages`, `Context`, `Media`
  3. **Analysis:** `Knowledge`, `Timeline`, `GPS`, `Graph`, `Claims`, `Agent Chat`
  4. **Operations:** `Activity`, `Search`, `Proposals` (with `Settings` anchored at bottom)

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/page.tsx`
- Apply Decision 2 for `NOT_WIRED` overview cards (recommended: move unwired cards into a collapsed `"Not yet connected (N)"` disclosure beneath active cards so live cards align in clean rows).
- Apply `.pw-primary` to the single highest-priority CTA when appropriate (e.g., `Open Source` when no source/cell is selected).

---

### Phase 5 — Semantics, Missing Styles, Terminology & Contract Tests (F6, F7)

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace-summary.tsx`
- Fix invalid `<dt>`/`<dd>` outside `<dl>` in `ProvenanceSummary` (`396–415`) and `NativeSummary` (`782–796`) by wrapping `.pw-field-row--lineage` inside a `<dl className="pw-field-list">` (or passing it into `SummaryFields`).

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/workspace.css`
- **Restore root scrollbars (`85–91`):** Replace `scrollbar-width: none` / `width: 0` with `scrollbar-width: thin; scrollbar-color: var(--pw-color-border-control) var(--pw-color-canvas);`.
- **Distinct disabled buttons (`223–228`):** Change `.pw-button:disabled` to `opacity: 0.48; color: var(--pw-color-text-muted);`.
- **Fix `<1440px` trailing `/` breadcrumb (`2216–2218`):**
```css
.pw-breadcrumb > span:has(+ [aria-current]),
.pw-breadcrumb > span[aria-current] {
  display: none;
}
```
- **Style `.pw-module-tabs` inputs:** Add rules for `.pw-module-tabs label` and `.pw-module-tabs input` (`--pw-color-surface`, `--pw-color-border-control`, `--pw-color-text-primary`, `color-scheme: dark`, `min-height: var(--pw-layout-control-height)`).
- **Deduplicate `.pw-waiting`** rules (`436–450`).

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/analysis-graph.tsx`
- Lines `162`, `180`: replace undefined `className="pk-bad"` with `className="pw-waiting-note"` (styled with `--pw-color-danger` via `[role="alert"]`), and add a `Retry` button to the error state (`162`).
- Line `318`: change `"Events in order"` → `"Events by date"` to match tab label at line `189`.

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/container-summary.tsx`
- Line `83`: change `"Your containers"` / `"No containers created yet"` → `"Your cells"` / `"No cells created yet"`.

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/analysis-timeline.tsx`
- Line `463`: replace hardcoded `placeholder="katrina_kinzel"` with `placeholder="person_key"` (or person selector per Open Question #1).
- Lines `536–537`: replace `"bare dates are Eastern midnight · read from analysis/main"` with plain-language copy (`"Dates without a time start at midnight ET"`).

#### [MODIFY] `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/page.tsx`
- Line `308`: replace generic mockup copy `"Explore source content, generate knowledge, and build connections — all in one place."` with `"Select a cell or source to inspect originals, review processing, and trace analysis."`.

#### [NEW] `modules/Probata/probata/modules/workbench/web/smoke/unit-workspace-remediation.contract.test.mjs`
Add browser-free contract assertions verifying:
1. `open("viewer")` preserves source-linked readers and only exits to `/sbv/` when unpinned.
2. `AnalysisTimelineModule` rows use `.pw-record-card` (never nested `.pw-card`).
3. `ProvenanceSummary` / `NativeSummary` have no orphan `<dt>`/`<dd>` outside `<dl>` and no inert `pw-field-glyph` `<Copy>` SVGs.
4. `AnalysisGraph` uses workspace alert classes (no `.pk-bad`) and references `"Events by date"`.
5. `ContainerSummary` uses `"cells"` consistently (no `"Your containers"`).

---

## 5. Verification Plan (VPS Devbox Only)

Sync edited files to an isolated task directory on `ovh-files` and execute **inside the VPS devbox** (never on the Windows host):

### Automated Gates
```bash
cd <remote-task-dir>/modules/Probata/probata/modules/workbench/web
npm run lint
npm run format:check
npm run build
npm run smoke
npm run build-storybook
bash smoke/run-in-devbox.sh
```

### Live Browser Acceptance Checklist (VPS Devbox)
1. **Desktop `1672×941` and `1440×900` (Chat dock open vs. collapsed):**
   - Overview switches cleanly from 2 columns (dock open at `1440px`) to 3 columns (dock collapsed or `1672px`) with no crushed metric tiles or horizontal scroll.
   - Root scrollbar is visible and functional; `<1440px` breadcrumb has no dangling trailing `/`.
2. **Expanded Timeline & Claims (`view=timeline`, `view=claims`):**
   - Multi-line Event/Claim rows expand past `206px` with timestamps, verbatim quotes, source anchors, participants, and `<details>` accounts completely unclipped.
   - Filter date and text inputs match dark workspace tokens.
3. **Messages routing (`view=messages`):**
   - Source-pinned message view stays in `/workspace` and renders `ContextMessageReader` / `SourceMessagePreview`.
   - Unpinned Messages shows external-exit cue, opens `/sbv/`, and Browser Back returns cleanly to `/workspace`.
4. **Provenance & Copy actions:**
   - Clicking Copy on Catalog Version / Native Locator copies the full un-truncated string and confirms visually + via `aria-live`.
   - Zero remaining dead tabs, fake `Events ▾` select, or inert `...` menus.
5. **Narrow viewport (`390×844`), 200% zoom & keyboard-only pass:**
   - Tab through skip link, topbar, grouped rail, overview cards, and chat dock; verify visible `:focus-visible` ring and no keyboard traps.
   - Run `SourcesHome` B2 search and `CreateContainer`; confirm results, status/error messages, and totals never clip.
