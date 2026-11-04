# U15 - Probata — Timesketch timeline and conflict review

Read [COMMON-BRIEF.md](COMMON-BRIEF.md) in full before work. Implement a bounded working increment, not another speculative plan.

## Ownership

Timesketch fork, server/timeline projection and its dedicated temporal adapter, ordinary timeline/conflict UI. No as-lived analysis runtime or shared review-mark storage.

## Existing implementation to reconcile

- `modules/Probata/probata/modules/forks/timesketch/personal_case_authority/README.md`
- `modules/Probata/probata/modules/forks/timesketch/personal_case_authority/importer.py`
- `modules/Probata/probata/server/timeline/projector.py`
- `modules/Probata/probata/server/temporal/timeline_activities.py`

## Functional deliverable

Turn existing projection/importer into a usable maintained timeline capability. Reconcile older sealed/authority assumptions with current context processing; do not require evidence admission. Automatically ingest extracted events/schedules and linked people, show plain-English source-linked conflicts, relative-time anchors, intervals and unplaced events, and persist reversible working resolutions. Timesketch remains primary; calendar donors are supporting references only. U12 is only the first integration fixture; accept supported output from every selected extractor through the verified adapters, not a Kimi-only timeline.

## Required proof

Synthetic extractor output -> projection -> Timesketch view -> source; correction survives reopen; alternative recollections remain; anchor change invalidates dependent placement; unknown timezone/date not invented; repeat projector does not duplicate; Hindsight/Surreal selection adapters.

Acceptance: A19, A27, A34, A36, A37, A38, A39, A40. Dependencies: U01, U10, U12.
Dependencies permit independent repairs and fixture work; do not invent another task's contract or report fixtures as integrated.

## Donors and preserved tools

- Existing Timesketch membership/projector/importer
- Approved event and time-pointer vocabulary
- D046: TimelineJS - Retain for later chronological/calendar surface. 
- D047: amCharts 5: SerpentineChart and CurveColumnSeries (owner 23:33 EDT) - Retain for later chronological/calendar surface. 
- D048: amcharts.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/amcharts-js/
- D077: date-fns.js - Retained reference; use only for a demonstrated viewer/interaction gap. https://freefrontend.com/date-fns/
- D091: FullCalendar.js - Retain for later chronological/calendar surface. 
- D092: Calendar.js (review) - Retain for later chronological/calendar surface. https://github.com/williamtroup/Calendar.js
- D093: TOAST UI Calendar - Retain for later chronological/calendar surface. https://ui.toast.com/tui-calendar
- D094: jsCalendar - Retain for later chronological/calendar surface. https://github.com/GramThanos/jsCalendar
- D095: Event Calendar (vkurko) - Retain for later chronological/calendar surface. https://github.com/vkurko/calendar
- D096: Caleandar - Retain for later chronological/calendar surface. https://github.com/jackducasse/caleandar
- D097: Evo Calendar - Retain for later chronological/calendar surface. https://github.com/edlynvillegas/evo-calendar
- D098: CalenStyle - Retain for later chronological/calendar surface. https://github.com/nehakadam/CalenStyle
- D099: dhtmlxScheduler - Retain for later chronological/calendar surface. https://github.com/DHTMLX/scheduler
- D100: calendar-javascript-lib - Retain for later chronological/calendar surface. https://github.com/nizarmah/calendar-javascript-lib
- D101: jquery-calendar-bs4 - Retain for later chronological/calendar surface. https://github.com/ArrobeFr/jquery-calendar-bs4
- D108: react-calendar-timeline - Retained engine candidate; declaration is not delivered UI. 
- D109: vis-timeline - Retained engine candidate; declaration is not delivered UI. 
- D110: Timesketch - Core maintained fork; primary timeline application, not merely a pattern donor. 

Record provenance and adoption/rejection for each assigned donor. Reference rows need no installation.

Worktree slug: `wb-timesketch-20261020`. Shared packet: `E:/AI_Workspace/Projects/Propria/docs/planning/workbench-rebuild-20261018/`.

## Explicit midpoint-review approval - 24 October, 12:33 EDT

Owner approval independently read back from https://github.com/Cursedpotential/propria/issues/12#issuecomment-6386620093 (comment6386620093, Cursedpotential). A39/A40 conflict reconciliation belongs inside midpoint collection review/processing. The first usable slice starts from an explicitly selected registered logical collection/unit, compares separate source-grounded accounts with divergent dates/places/people, preserves all original versions/native passages/relative phrases and AI-retelling independence, and supports unresolved alternatives plus link/split/correction/reversible working interpretation with durable source-anchored readback. Do not assume similar statements describe the same event or count repeated AI accounts as independent corroboration. Preserve plans versus outcomes, unknown precision, stale dependent projections and as-lived/hindsight separation. Broad uncertainty-preserving Neo4j retention precedes review; later Surreal inclusion remains explicitly selected. No blanket manual extraction approval or real-case writes. Parent remains sole coordinated release owner; each independently usable increment needs exact deployed SHA and actual targeted browser/source-return proof.
