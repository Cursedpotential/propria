---
status: proposed-for-owner-approval
version: 1.0.0-rc.1
---

# Workspace composition and components

The supplied image remains the visual authority. New domain requirements change the information architecture. This proposal keeps the familiar shell and first row, then groups related work without shrinking twelve cards into the original nine-card height.

## Proposed desktop composition

| Row | Left, strongest reading region | Middle | Right |
|---|---|---|---|
| 1: selected source | Sources | Metadata | Provenance |
| 2: reading and knowledge work | Messages | Context | Knowledge Processing |
| 3: time and relationships | Timeline | Geo Data | Graph Relationships |
| 4: analysis and operations | Claims & Knowledge | Activity & Workflow | Audio & Video |

This placement is proposed for whole-package approval. The newly requested cards are not evidence that their adapters already exist. Photos is deferred and absent from the working overview until its design is chosen. Search is a persistent destination and full workspace, not a thirteenth summary card.

At the 1672 px reference width, use a 182 px sidebar, 54 px top bar, 22 px main horizontal inset, and approximately 72 px page-heading band. Target the first row at y=140 ±4 px in the reference viewport. Row-one track proportions start at 40/30/30 after gaps. Reading rows use 40/30/30; analytical and lower rows use 36/32/32. Values are layout proposals, calibrated against the approved image at implementation time. The image has unequal track widths across rows; do not replace it with nine or twelve identical boxes.

Reference-scale minimum row heights: first row 310 px; reading row 256 px; analytic/lower rows 206 px. Treat these as minimums, not truncation boxes. Content, text enlargement and errors may increase height. Normal document scrolling reveals lower rows; do not compress text or clip cards to keep everything above the fold.

At widths below 1440 px, use two columns with source order preserved and cards of natural height. Below 1000 px, use one column and a collapsible labeled navigation rail. This is narrow-desktop/zoom resilience, not a mobile build. Do not implement new mobile journeys. Tables/maps may have explicit internal scroll while their toolbar and context stay reachable. At 200% zoom, all actions remain available; at 400% zoom the shell reflows, with documented two-dimensional exceptions for data grids and maps.

## Persistent shell

- Top bar: Propria identity; source/workspace breadcrumb; global Search; source-related navigation and available review/export actions. Never substitute the image's fictional case or device name. Only expose working actions for the active scope.
- Sidebar: Workspace, Sources, Messages, Context, Knowledge Processing, Timeline, Geo Data, Claims & Knowledge, Graph, Search, Audio & Video, and existing authorized Exports. Settings/Help remain at the lower edge. Long navigation scrolls without hiding its current position. A secondary destination may be omitted until its complete path is connected; do not fake a working destination.
- Heading: “Unit Workspace” when a unit is selected; “Workspace” with honest selection guidance otherwise. Context header shows the selected object and scope, stable ID, source type and revision where available. Do not show a case identifier as a unit identifier.
- Expanded modules retain the shell and a visible **Back to all cards** control. Global Search returns to the invoking module/source rather than clearing it.

The new destination labels and grouping are proposed. Owner-approved card names and domain separation are recorded in the decision register. If a label conflicts with the actual workflow, discuss the mismatch before changing it.

## Card anatomy

Each card has an outline icon, left-aligned title, explicit named open control, read-only domain summary and concise state information. The summary contains real domain content: fields, coherent passages, tiny charts, source thumbnails, relationship rows or workflow markers as appropriate. Avoid a repeated centered icon and “coming soon” body as the main composition.

The heading/open affordance is keyboard reachable and named, for example “Open Geo Data”. The background can forward a pointer click to that same navigation when it does not intercept text selection or nested links. Do not nest buttons inside one giant card button. Copy/source links or read-only view switches are distinct controls; editing, retrying, accepting, moving, processing and other mutations belong in the expanded view.

Compact segmented controls only switch the visible read-only summary; the named Open control navigates and opens the selected view. Do not use identical tab styling for navigation elsewhere. If a source link opens an exact record, style and name it as a link. Messages may switch Messages/Attachments previews, Context may switch Conversations/Works/References, and Knowledge Processing may switch Proposed/Completed. Cards without a useful preview switch do not gain tabs for decoration. Knowledge Processing also shows the other view's state in a short summary line, so choosing Proposed cannot hide an existing completed revision.

## Reusable parts

| Part | Contract |
|---|---|
| Field row | Left-aligned label and value; 32–36 px dense rhythm; multiline values grow; preserve full original on disclosure |
| Metric | Value, counting unit, scope and as-of/definition; unavailable is a word, not zero; percentages require a denominator |
| Status pill | Label plus optional icon; one state dimension per pill; do not combine “indexed” and “reviewed” |
| Source chip/link | Human-readable source name plus exact locator on inspection; keyboard return to originating result |
| Message preview | Sender/role, bounded coherent text, time and source context; source-specific rendering |
| Thumbnail strip | Actual image/media/page previews, file labels, availability; keyboard access opens the correct source |
| Segmented view control | Visible choices for common modes such as Proposed/Completed or Original/Readable/Twin; no buried dropdown |
| Table | Visible filter/search toolbar; row focus independent of checkbox membership; selection count and batch controls when relevant |
| Grid | Spreadsheet capabilities only for genuine cell work; edits commit through the owning API with conflict state |
| Inspector | Contextual detail beside a selected item; resizable and dismissible without losing selection |
| Chart / graph / map | Units, scope, legend, text/table alternative and exact source drill-through; no decoration implying data |
| Workflow step | Named operation and machine state; completed/running/failed/waiting visually distinct; run detail in expansion |
| Empty state | Specific cause and permitted navigation; no generic green checks, example metrics or false zero |
| Error state | Local failure text, affected scope, retained known context; supported recovery in expansion |

## Density and overflow

Compact summary limits are purposeful: typically 4–6 field rows, 3–4 meaningful list entries, a bounded preview or one chart. “View all” opens the expanded view with the same scope. These are display limits, never hidden result limits. Display count, total count and truncated status remain separate. Keep date/time labels readable. Do not wrap action toolbars into ambiguous unlabeled icon rows.

## Visual evidence for approval and later QA

The original PNG is the only approved rendering at this stage. This document supplies proposed expanded composition and behavioral detail; it is not a new screenshot claiming visual acceptance. Future screenshots must cover both the original-like selected-source composition and the added domains. Compare at equal viewport, browser zoom and data state. An empty workspace can be judged for empty-state quality, not used as proof of populated-card fidelity.
