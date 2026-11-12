# Propria workspace design research — 2026-11-05

> **RETIRED AS ACTIVE DESIGN GUIDANCE — owner correction, 2026-11-05.** This report and its screenshot/layout recommendations are historical research, not an approved UI specification or a fallback design system. The owner rejected the hand-written approximation and instructed that the old design system stop being referenced. Do not use this document to recreate the old shell or invent replacement presentation. New UI work must trace exact components and interactions to the owner's current mockup, code donor and functionality donor. The direct owner semantics (independent selection, folder is not container, expanded editing, Stage/Accept before later physical saving/moving) remain requirements; the proposed visual arrangement below is not current authority. Source: reader-chat user messages 01a1acb4-2ab2-7233-8c54-c41b53973994 and 01a1acb5-1b16-7b30-b699-061cf1ad8e0a, read directly through Codex read_thread.

Status: research and proposed design for owner review. No application code changed. The inspected Propria Intelligence Workspace Dashboard.png is the visual reference. Current owner decisions override generic design-system examples: nine-card home, read-only condensed cards, expanded editing, individual file/folder checkboxes, right-pane organization, and no automatic folder-to-container conversion.

## Research tasks

- [x] Inspect the owner's exact visual reference.
- [x] Read current local donor and container contracts and retrieve related Docstore updates.
- [x] Compare dashboard, progressive-disclosure, details-hub, collection-selection and split-view guidance.
- [x] Check keyboard, checkbox, target-size and status-message guidance.
- [x] Map recommendations to the actual nine-card workspace and Sources workflow.
- [x] Produce a reviewable control map and implementation sequence.
- [ ] Review the proposed behavior with the owner before application implementation.
- [ ] Implement and verify approved interactions in the real browser.
- [ ] Resolve separately tracked Engram redaction and Memsearch retrieval defects.

## Main recommendation

Use a selected-source details hub: nine read-only summaries lead into full working views inside the persistent Propria shell. Use a list/details workspace for organizing sources. This is a combination of established patterns, adapted to the owner's work; it is not a recommendation to replace the existing stack or copy another product wholesale.

Nielsen Norman Group describes progressive disclosure as placing specialized work behind clear secondary views. AWS Cloudscape describes a details hub for complex resources and dashboard items that provide concise previews. Those patterns support the arrangement, while the owner's prohibition on editing condensed cards is a deliberate Propria rule. Some generic hub examples allow inline editing; those examples do not override that rule.

Sources:
- https://www.nngroup.com/articles/progressive-disclosure/
- https://cloudscape.design/patterns/resource-management/details/details-page-as-hub/
- https://cloudscape.design/patterns/general/service-dashboard/dashboard-items/

## Preserve the visual reference

Keep the sidebar, contextual header, dark charcoal/blue palette, and the stable nine-card order:

| Row | Left | Middle | Right |
|---|---|---|---|
| 1 | Source Package | Metadata | Provenance |
| 2 | Conversation / Viewer | RAGFlow Chunks | Timeline |
| 3 | Claims & Knowledge | Graph Relationships | Activity / Workflow |

Do not dynamically reorder cards when work completes or a count changes. Position is part of navigation. A card with no output still occupies its normal place and explains whether work has not run, has no results, or failed.

Three columns are the wide-desktop target. At narrower desktop widths or browser zoom, let the cards reflow in the same reading order. Nine cards need not all fit above the fold. Preserve readable content and visible navigation instead of shrinking text to imitate a screenshot. Desktop layout behavior does not restart the stopped mobile project.

## Card contract

Each card answers four questions: What is here? What is happening? What needs attention? Where do I open the full workspace?

Proposed common structure:
1. Stable title at the upper left and a plainly labelled Open link at the upper right.
2. A short summary with two or three meaningful measures.
3. One compact preview or recent-result excerpt when it is useful.
4. A status line for relevant work, including an actionable failure link when needed.
5. A freshness indication when displayed data may lag.

No editing, processing buttons, checkboxes, complicated filters, or embedded scrolling tables in condensed cards. Text remains selectable. Use a proper accessible link for opening rather than an invisible click handler covering interactive content. An issue link may open the expanded view already focused on that issue.

This specific structure and its suggested density are design proposals, not universal numeric UX rules. Cloudscape's dashboard guidance supports brief, scannable content and access to fuller detail.
Source: https://cloudscape.design/patterns/general/service-dashboard/static-dashboard/

| Card | Proposed summary | Expanded work |
|---|---|---|
| Source Package | Package/member counts, assembly state, unresolved membership | Browse, select, compose membership, inspect exclusions, plan placement |
| Metadata | Source type, acquisition details, missing or conflicting fields | Full fields and explicit corrections with history |
| Provenance | Original locator/version, lineage state, verification issues | Full source chain, versions, receipts, exact-source links |
| Conversation / Viewer | Available content types, readable records, last reading position | Full reader, find, attachments and exact message/page navigation |
| RAGFlow Chunks | Produced chunks, processing/review state, retrieval availability | Chunk list, source passage, review/edit and retrieval tools |
| Timeline | Event count, covered date range, unresolved dates | Full timeline, filters, source return, available analysis |
| Claims & Knowledge | Claims by actual review state, contradictions needing attention | Claim details, supporting/contradicting sources, review and corrections |
| Graph Relationships | Entity/relationship totals and a meaningful small preview | Full graph, filters, relation inspection and source links |
| Activity / Workflow | Active operation, progress, recent completion/failure | Run history, step reports and supported task controls |

Counts must specify their scope and unit. Do not present imported, processed, reviewed and evidence-designated as one completion state. AI material remains context under the project contract.

## Navigation and control placement

Expanded windows should occupy the main content region within the same shell, with their own addressable route. Avoid a modal for sustained reading, organizing or analysis. Provide both Back to all cards and direct switching among expanded views so frequent work does not require a trip home every time.

| Location | Controls and information |
|---|---|
| Persistent left sidebar | Workspace home and stable application destinations; Settings/Help at the bottom |
| Persistent top context | Breadcrumb, selected source/container/package identity and relevant scope; source picker with a clear label |
| Expanded-view heading, left | Back to all cards, view title, a compact View selector |
| Expanded-view heading, right | One principal action appropriate to this view; secondary actions visibly grouped |
| Above a collection | Search with explicit scope, filter chips, sort, refresh and result count |
| Selection summary beside the collection | Checked count, hidden checked count, Review selected and Clear selection |
| Right-pane header | Target container selector and New container |
| Right-pane body | Proposed package groups, included members, excluded items and exact source locations |
| Right-pane footer | Draft-save status, undo pending change, and the clearly named membership save action |
| Placement window | Destination structure, source-to-destination mapping, conflicts and script review |
| Activity / Workflow | Run-specific controls and detailed status; other cards link here when appropriate |

In-context actions should sit with the object or collection they affect, consistent with Cloudscape. Carbon's data-table guidance supports checkboxes and a visible batch-selection bar. Propria adaptation: the bar explains selection; membership commands have one clear home in the right pane rather than duplicate toolbars.
Sources:
- https://cloudscape.design/patterns/general/actions/incontext-actions/
- https://www.carbondesignsystem.com/building-blocks/core/components/data-table/guidelines

## Sources organizing view

Proposed desktop arrangement:

Persistent header: Workspace > selected source > Source Package   |   Back to all cards
Within expanded content:
Locations tree | file/folder list and preview | organization pane
               | scoped search and filters   | target container
               | row checkboxes              | groups / included / excluded
               | selection summary           | placement plan
               |                             | save membership

The app sidebar is separate from the local Locations tree. At narrower widths, collapse the local tree behind a labelled Locations control before squeezing both the file list and organization pane. Allow pane resizing with remembered dimensions. Initial dimensions should be tested using real long paths and 1000-, 1280- and 1440-pixel windows; these are test cases, not claimed standards.

The right pane is a persistent editing draft. It must not be replaced by a file preview merely because a filename was clicked. Keep three different states: focused/previewed item, checked items, and target container/draft. Preview can use the central region with Back to list; the right-side draft remains available. A large reader opens Conversation / Viewer while preserving the selection.

Cloudscape split view provides a useful collection-plus-context pattern but explicitly distinguishes it from full detail pages. Microsoft's list/details guidance supports adapting side-by-side versus stacked presentation to available space. Dremio's existing metadata/lineage/details patterns are relevant donors; the current Propria donor pin still governs actual reuse.
Sources:
- https://cloudscape.design/patterns/resource-management/view/split-view/
- https://learn.microsoft.com/en-us/windows/apps/develop/ui/controls/list-details
- https://docs.dremio.com/current/data-products/discover/metadata/

## Checkbox and grouping behavior

- Checkbox changes selection; the disclosure arrow expands a folder; the name opens or previews. Keep their targets distinct.
- A folder checkbox needs clear scope: direct contents or include subfolders. Show the scope inline and let the user change it without repeated modal prompts.
- Partially included folders use the mixed state. Every member remains individually selectable.
- Explicitly distinguish select visible rows from select all matching items. A complete enumeration must finish before claiming all items are selected.
- Preserve checked items across navigation and filters and show hidden selections. Offer Review selected.
- Excluded from a group, unchecked, removed from pending selection and unchanged at source are different conditions; use precise labels.
- Show current location and proposed destination separately. Folder selection, draft creation and membership save do not move bytes.
- Use Add to package, Reassign package or Move to destination with their actual meanings. Avoid one ambiguous Move button.
- Undo pending grouping changes. Save/reload and rescans preserve explicit exclusions.
- Drag-and-drop may later supplement explicit controls; it must not be required.

W3C's tree pattern separates focus from multiselection; its checkbox pattern defines checked, unchecked and mixed states. That supports the interaction foundation, while selection scope and membership behavior above are Propria design requirements.
Sources:
- https://www.w3.org/WAI/ARIA/apg/patterns/treeview/
- https://www.w3.org/WAI/ARIA/apg/patterns/checkbox/

## Feedback and state

Keep independent loading and error states per card. A failed graph request must not blank the viewer. Show not run, loading, empty, partial, running, complete, failed and stale according to actual backend state. Unknown counts display as unknown, not zero. A result can be readable while a later step is still processing.

Background work remains visible after navigation. Show stage and measured progress; use a percent only when the denominator is meaningful. Failures persist in the appropriate view with a useful error and a link to the run. Retry/cancel are exposed only if the backend actually supports them.

Cloudscape distinguishes determinate progress from indeterminate work and allows other work during long operations. W3C requires status updates to be available to assistive technology without taking focus.
Sources:
- https://cloudscape.design/patterns/general/user-feedback/
- https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html

Preserve filters, sort, scroll, reading position, draft and selection across card/expanded navigation. Use URL state for safe view identity and non-sensitive filters; a saved-view ID can represent complex or private query state. Keep draft payloads out of URLs. Draft autosave, if implemented, must be visibly separate from accepted membership. Do not show Saved until persistence is acknowledged. Ask about leaving only if leaving would genuinely lose unsaved work.
Sources:
- https://cloudscape.design/patterns/general/filter-patterns/filter-persistence-in-collection-views/
- https://cloudscape.design/patterns/general/unsaved-changes/

## Implementation approach after review

This is an architectural proposal, not a verified inventory of existing component APIs.

1. Define one shared selected-source context: stable identifiers, source version, package/container revision and processing generation. All cards and expanded modules consume it.
2. Define a shared card-summary contract and expanded-view contract, using one module registry so titles, routes and capabilities remain consistent.
3. Retain the shell while routing between overview and expanded modules. Browser Back, Forward, reload and deep links must agree with the on-screen navigation.
4. Separate focus, checkbox selection, draft membership, accepted membership and physical placement in state and commands. Preserve occurrence identity even for equal filenames or identical bytes.
5. Fetch small summaries on the home view. Load large readers, graphs, chunk lists and timelines when opened. Use bounded data requests and virtualization for large lists, while selection remains independent of rendered rows.
6. Refresh summaries from actual process events and server state. Reconnect by refetching authoritative status. Do not restart processing when a component remounts.
7. Use the existing pinned Dremio, SBV and other donor components through the agreed adapters. Researching Cloudscape, Carbon, Microsoft and SAP is not a new framework or donor adoption decision.
8. Apply membership revision checks and explicit conflicts, not silent last-write-wins. Save, seal, process and place remain independently named operations.
9. Implement keyboard navigation, labelled controls, visible focus and keyboard-resizable panes. Preserve/restore focus on expansion and return. Do not use color as the only status signal.

For pointer targets, WCAG 2.2's minimum is 24 by 24 CSS pixels or an applicable spacing/other exception; a 16-pixel icon can sit inside a larger target. Test actual zoom and narrow-window behavior. W3C's splitter pattern supplies useful semantics and keyboard guidance, though that page notes its example/review remains incomplete.
Sources:
- https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- https://www.w3.org/WAI/ARIA/apg/patterns/windowsplitter/
- https://www.w3.org/TR/WCAG22/

## Verification before acceptance

- Every card opens and returns to the same source, selected member and reading position.
- Direct links, refresh, browser Back/Forward and Back to all cards restore the intended view.
- Condensed cards contain no edit/processing controls.
- Select files in two directories, exclude one member, filter it from view, preview another file and return: membership and checkbox state survive.
- Folder selection never silently creates a container or adopts unseen/future objects.
- Save and reload preserve exclusions; rescan does not restore excluded members.
- Preview a long nested path without losing a directory prefix.
- Switch source during a pending fetch: no result from the old source appears under the new header.
- Continue reading while processing runs; completion updates the correct card without a duplicate dispatch.
- Verify long filenames, keyboard-only operation, zoom, narrow desktop layout and mixed checkboxes.
- Compare all visual changes against the actual supplied image and exercise the workflow with the owner.

## Scope and evidence limits

Web sources were retrieved on 2026-11-05. This report distinguishes established patterns from the proposed Propria adaptation. The existing screenshot and current owner instructions set product direction. Generic reference examples are not authority for a new platform, catalog model, mobile project or editable home cards.

Local donor contracts and historical restoration memory corroborate the nine-card shell; historical deployment claims were not rechecked for this research. Docstore related-update retrieval was performed. Prior Engram automatic redaction and Memsearch retrieval failures remain documented, not silently treated as healthy history providers. Current direct owner corrections in this chat are the controlling source.

