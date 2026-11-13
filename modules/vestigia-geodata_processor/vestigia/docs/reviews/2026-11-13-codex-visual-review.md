# Codex visual and usability review of the GPS page (2026-11-13)

> _Byline: review by Codex (codex-Propria-aa4f73a1905c), read-only, at Matt's request; copied verbatim below by Claude Code · Opus 5.5 · 2026-11-13. Screenshots stay in the reviewer's folder `C:/Users/matts/.codex/visualizations/2026/11/13/01a1d5a0-dc18-7733-a997-22c4863d74d2/` (they show her data, not committed)._

**Triage by the GPS session (owner rulings win):**
- "Fresh page opens with every layer off; Draw disabled": withdrawn by the reviewer after reading the owner history (manual Draw map and home bases first are the owner's 2026-11-11 decision; no guidance prose).
- "Header says No source selected while her Timeline is loaded": real bug; the header's source card does not know the GPS page's export.
- "Record shows no original timeline-entry locator": real gap; fixed by the merge (every record keeps its segment number and verbatim JSON) and the new record detail.
- "Home-base circles in dates with no visits": the reviewer narrowed it to a missing label only; the all-dates overlay is intended.
- "Row detail opens below the table": already known; fixed in the new tables screen (beside, not below).
- "Count scopes unclear (6,584 vs 7,200 vs 6,869; 652 nested)": real; label top-level against nested and whole record against filtered.
- "Reports opens on a report that cannot run": real; open on the first report that can run.
- Chart labels colliding at 1280 wide, one heading-order issue: real, small.

- The reviewer's follow-up audit of owner history and deliverables: `C:/Users/matts/.codex/visualizations/2026/11/13/01a1d5a0-dc18-7733-a997-22c4863d74d2/GEO-HISTORY-AND-DELIVERABLES.md`. Main points: the owner promoted the researched analytics and reports to work (2026-11-12 16:11 "Start this"; daily, book, weekly, monthly and charts next at 18:26); of 31 report templates 18 run, 4 of those only in part (Trips and routes, Behaviour measures, Internal consistency, Noise and duplicates), 13 cannot run; a run with a "Not built" section is saved as done with one failed and needs a partial state; saved views were approved (2026-11-12 13:00) and are not built.
---

# Geo visual workflow and usability review — 2026-11-13

Reviewed the live Workbench at https://workbench.tilapia-skilift.ts.net/workspace using headless Chrome through agent-browser 0.42.0 in the existing ovh-files devbox. The isolated session was `geo-review-20261113` and was closed after the review. Desktop viewports: 1440×1000 and 1280×800. The loaded application entry asset was `/assets/index-Cq2_JY_f.js`; this is a deployed asset identifier, not a verified Git revision.

No application code, records, reports, annotations, permissions or infrastructure were changed. UI filters and navigation changed only in the isolated review session. This is an observed usability review, not implementation sign-off or a validation of location facts.

## Findings to act on

### 1. P1 — Record inspection stops short of the original source

**Reproduce:** Open GPS → choose September 2017 → Apply → Tables → click record `20170920_1738_V`. Its day-detail area opens and expands that visit. Read the expanded fields.

**Observed:** Details include a local ID, timestamps, address, Google place, coordinates, a Google Maps link, and the SurrealDB identifier `geo_visit:['6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374', 3]`. There was no original timeline-entry link, package/member locator, or source version in the inspected detail UI. The global source chip also says “No source selected” while the timeline selector shows “Katrina Kinzel · K- Timeline.json”.

**Impact:** The user can investigate the plotted location but cannot complete the source-verification journey from the record. The two source indicators disagree about what is loaded.

**Recommendation:** Show the loaded timeline identity in the Geo scope indicator and provide an “Open original entry” action with its actual source/version/native locator. If container tagging is pending, say so accurately without hiding the available timeline. Keep database IDs in a secondary technical-details disclosure. Do not invent membership or source locators.

**Acceptance:** From the inspected row, one visible action opens its exact original entry. The scope indicator identifies the same timeline as the selector.

Evidence: `expanded.png`, `record.png`, `record-laptop.png`; live record-field text observed during review.

### 2. P2 — The initial map gives little guidance about how to display recorded data

**Reproduce:** Open GPS from a fresh `/workspace` session.

**Observed:** Visits, Activities, Paths, GPS points and Second device are all off. Home bases is on. “Draw map” is disabled until a data layer is selected. After selecting Visits, a separate Draw map action is required. A real basemap and home circles are already visible, which can make the screen look populated before the timeline data is drawn.

**Impact:** The first-use path is easy to miss, especially when the header advertises tens of thousands of points.

**Recommendation:** Retain manual rendering if it is intentional, but put a concise instruction in the map: “Choose a recorded-data layer, then Draw map.” Explicitly distinguish “No recorded layers selected” from “No records in this range.” Consider a bounded initial Visits view only if it agrees with the owner's current performance/design decisions.

**Acceptance:** A new user can tell whether recorded data is displayed and identify the next action without guessing.

Evidence: `expanded.png`, `september-map.png`.

### 3. P2 — Home-base reference locations remain on an empty historical range without a scope explanation

**Reproduce:** Draw Visits, then navigate to November 2017 using the next-period control.

**Observed:** The summary correctly says zero visits and the record pane says “No records in this range,” while home-base circles remain on the map. The initial home-base list includes date intervals extending through 2025 and “now,” outside the selected timeline's September 2017–August 2024 coverage.

**Impact:** Persistent reference locations can be mistaken for observed locations in the chosen period. This is a scope-presentation issue; the review does not establish that the underlying home data is wrong.

**Recommendation:** Label this as an all-date reference overlay, distinguish it clearly in the legend, and either dim out-of-period homes or offer an explicit time-scoped home overlay.

**Acceptance:** With zero results in November 2017, the screen explains why reference circles remain and does not suggest those are visits in that month.

Evidence: `empty.png`, `expanded.png`.

### 4. P2 — Table selection opens the important detail below the visible working area

**Reproduce:** At 1280×800, use Tables and select `20170920_1738_V`.

**Observed:** The table retains most of the viewport. The newly opened day-detail heading appears near the bottom, with the map and record details below the fold. Changing tabs can retain a vertical scroll position that hides the timeline selector and page heading. The Apply control also wraps onto its own line at this width.

**Impact:** Selection appears to do little until the user notices and scrolls to the detail. Navigation and inspection cost unnecessary scrolling.

**Recommendation:** Use a resizable detail area or bring the opened detail into view while preserving the selected row and a clear return action. Keep date actions together at common laptop widths and preserve an explicit source/period cue while scrolling.

**Acceptance:** On a 1280×800 viewport, selecting a row makes its details immediately apparent, and the selected record and date scope remain understandable.

Evidence: `record-laptop.png`, `summaries-laptop.png`.

### 5. P2 — Summary totals need explicit counting definitions

**Reproduce:** Read the compact GPS card and then open the expanded view.

**Observed:** The card exposes 6,584 Visits, 7,200 “With address” visits and 6,869 “Google places” visits. The expanded view separately lists 652 Nested visits. The screen does not explain whether the enrichment counts include nested visits while the main Visits count excludes them. Whole-record totals also remain above the filtered summary, for example 6,584 Visits above an eight-visit September result.

**Impact:** The labels appear contradictory, although different counting scopes may explain them. This review has not proved an arithmetic or backend defect.

**Recommendation:** Label top-level versus nested-inclusive counts, and label “Whole timeline” versus “Current filters.” Show a consistent denominator for enrichment coverage.

**Acceptance:** A user can reconcile the totals from the labels without knowing the database schema.

Evidence: workspace accessibility snapshot; `workspace.png`, `expanded.png`, `table.png`.

### 6. P2 — Reports opens on an unavailable report despite saved working reports

**Reproduce:** Open Reports.

**Observed:** The default choice is Daily rundown, with disabled Generate and “Not built.” The report menu presents many choices without availability badges. Saved reports exist for other report types, including Coverage and Routine.

**Impact:** The first report workflow is a dead end even though other report types have produced artifacts. The “Not built” label is honest, but it appears only after the unavailable choice is selected.

**Recommendation:** Indicate availability in the report list and default to an available report or the last usable selection. Keep unavailable types discoverable if desired, with a clear state before selection.

**Acceptance:** Opening Reports leads to a usable next action, and unavailable reports are identified in the list.

Evidence: `reports.png`; live Reports text including the saved-report list. Report generation and saved-report content were not tested.

### 7. P3 — Daily chart labels are crowded at laptop width

**Reproduce:** September 2017 → Charts at 1280×800.

**Observed:** The Visits and Hours at places charts render side by side, with consecutive daily labels crowded together (“Sep 20Sep 21…”). Two repeated period toolbars occupy space above them.

**Recommendation:** Reduce tick density automatically, use shorter labels with full dates on hover, or stack charts below the width at which the axes become hard to read.

**Acceptance:** Consecutive dates remain visually separable at 1280px without horizontal zoom.

Evidence: `charts-laptop.png`.

### 8. P3 — Heading semantics need a small accessibility correction

An axe-core 4.12.1 scan of the November empty Map view reported one confirmed violation: heading order at `.pw-geo-layers > h3`. It reported 44 passing rules, 45 inapplicable rules and two groups needing manual review (avatar ARIA labeling and map-overlay contrast). Those incomplete checks are not confirmed failures or a full accessibility sign-off.

**Recommendation:** Make the Layers heading level consistent with its surrounding structure; manually verify the avatar label and overlay contrast against actual map backgrounds.

## Working behavior verified live

- GPS opens from both the workspace card and the sidebar; Back to all cards works.
- The MapLibre basemap renders in headless Chrome.
- Selecting September 2017 and applying it gives eight visits, six places and three days. Tables gives 29 records across its enabled record types.
- The Visits layer draws; row selection opens the corresponding day and expands the selected visit.
- Tables exposes gridcell and columnheader accessibility nodes once loaded/focused; the canvas is not completely absent from the accessibility tree.
- Summaries and Charts render data for the selected dates.
- November 2017 gives zero visits and an explicit “No records in this range” state.
- Applied dates and layer choices survive reload and navigation back to cards and into GPS again.
- No page-level JavaScript errors were returned by the browser's error collection during the checked flows. This is not a claim that every network request or console warning was inspected.

## Scope and context

Engram was searched for Geo, Geo Data and Vestigia. The full stored conversation `conv_MSQ0E5siCjVJ9-5q_a6e1`, “Propria | Unit Workspace visual direction | 2026-10-28,” was read: sequence 1 records the compact dark workspace reference; sequence 3 is the owner's “NO PLACEHOLDERS” instruction. Sequence 2 is an assistant interpretation, not an additional owner decision. The prior search also returned the blue/slate approval in `conv_1NThjqJ8u8oYTRn1Dok2F`, sequences 17–18. These establish historical design context, not today's owner handoff or live correctness. Current repository DONORS.md, OWNER-RULES.md and ADR-0101 with its supersessions were checked earlier in the session.

Analysis and Review tabs were opened; their labels indicate filters do not apply / all dates. Their substantive calculations were not audited. Compare controls were opened but comparative calculations were not verified. Exports, report generation, edits, review actions and evidence promotion were not invoked. Mobile was outside scope. No API failures were deliberately injected; error recovery is therefore unverified.

## Session task list

- [x] Check Engram and current repository design context.
- [x] Complete live headless visual/workflow review and retain screenshots.
- [x] Record prioritized findings and concrete verification steps.
- [x] Identify the current owner: coordinator identifies desktop Claude chat “Geo data formats comparison.”
- [x] Deliver the complete review through A2A to coordinator `claude-Propria-1b5bd8cd109f` at `http://127.0.0.1:7459`, who explicitly agreed to relay it to that owner. Direct owner receipt remains unverified.

Review artifacts are local to this chat. They are not a repository commit, deployment receipt or owner acceptance.
