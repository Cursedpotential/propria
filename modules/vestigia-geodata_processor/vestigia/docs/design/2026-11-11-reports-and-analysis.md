# Geo reports, analysis and exports — design proposal

> _Byline: Claude Code · Opus 5.5 · 2026-11-11. Status: proposal for the owner's sign-off. Nothing here is built yet._

Owner, 2026-11-11 14:06–14:07: "Reports including daily reports, weekly reports, whatever kind of report. Variance and
quality reports. And exports — both what's on screen, as well as one-offs. Maybe even a report builder." And: "Additional
analysis. Things that aren't easy to view on screen, or aren't available on screen. Full daily rundowns … What might I
want? What are we missing? What are the gaps? How do we implement it?" Then, 14:09: "And also data quality. Variance not
just user variance, but data quality reporting also." "And preparing for court. Presentation." And on the choices below: "I
don't see why these can't be options that are ticked."

## Settled before this proposal (not re-asked)

- Typst is the PDF engine; reports are Markdown first, then exported (owner 2026-11-10 15:41).
- A report is built from the same reusable database functions as the screens. Nothing is hard-coded into one report
  (owner 2026-11-10 15:39).
- "Print this view" is one kind of report: the current view in print layout (owner 2026-11-10).
- The converters are shared platform tools, live on the server: `convert.pandoc`, `convert.typst-pdf`,
  `pdf.set-metadata` and `pdf.attach-files`. A 2,000-visit PDF took about 12 s.
- Context first: the data is context, not evidence, until the owner flags it. AI output is never evidence.

## What a report is

A report is a saved definition plus a run of it:

- `report_def`: name, period kind (one day, a week, a month, any range, one place), parameters, and an ordered list of
  sections.
- Each section names one registered read function and how to show it: a narrative, table, chart or map.
- `report_run`: the definition and parameters used, when it was made, the export it read (its sha256), the rule
  thresholds in force, the files produced and their hashes.

The same definition drives three outputs:

1. the on-screen preview;
2. the Markdown (readable by agents and Docstore);
3. the PDF, with metadata and the data files attached.

Templates are saved definitions, and one-offs are unsaved ones. The report builder edits definitions.

## The report catalogue

Each report is built from the reads listed beside it. **New** means the read does not exist yet.

### A. Time

| Report | What it gives that the screen does not | Reads |
|---|---|---|
| **Daily rundown** | One day as a narrative in time order, Eastern time. Where she woke; each departure, trip (mode, miles, route), arrival and stay; where she slept. Silences in the data are named as gaps, not travel. Ends with totals (time home and away, miles, places) and that day's data-quality flags. | **New** `fn::day_rundown`; `visits_between`, `trips_between`, `gaps`, `overnights` |
| **Daily book** | A daily rundown for every day in a range, one section per day with PDF bookmarks. A month or the whole record (2,512 days). | same, batched |
| **Weekly summary** | Each day of the week as one line. Nights home or away, late nights, new places, longest trip, total time at the top places. Compared with her usual week. | **New** `fn::week_rollup`; `place_rhythm`, stored monthly view |
| **Monthly / period summary** | Monthly totals table (the stored view), top places, routine changes, places new and gone that month. | `fn::monthly`, `place_timeline`, `place_rhythm` |
| **Period comparison** | Two windows side by side, for example before and after a date. The same measures for both, with the differences highlighted. | **New** `fn::compare` over the existing reads |

### B. Place

| Report | What it gives | Reads |
|---|---|---|
| **Place dossier** | One address: every visit (date, weekday, arrival, leaving, stay), its weekday and hour pattern, where she came from and went next, overnights there, and the first and last time seen. | **New** `fn::place_dossier`; `followed_by`, `trips_to` |
| **Proximity report** | Every recorded data point within X of an address: visits, GPS fixes, paths, trips. Grouped by day, with first and last time near it each day. | **New** `fn::near_records` (the spatial index, as the radius now uses) |
| **Homes and nights** | Each home period: nights at home, nights away and where. | `homes`, `overnights` |

### C. Behaviour

| Report | What it gives | Reads |
|---|---|---|
| **Overnights and late nights** | Every night away and every late night, with the place, arrival and departure. | `overnights`, `late_nights` |
| **Routine** | The most regular places and her weekly rhythm. When a routine starts and stops. | `place_rhythm`, `place_timeline` |
| **Unusual days** | Days that differ most from her usual pattern for that weekday: places never seen before, unusual hours, long gaps, nights away. Ranked, each linking to its daily rundown. | **New** `fn::day_scores` |
| **Trips and routes** | Most frequent routes, trips at unusual hours, longest trips. | `trips`, `trip_legs` |

### D. Data quality and variance (the reports that say how far to trust the others)

Two kinds. **Data quality** is about the recording itself: what Google captured, how sure it was, and where it contradicts
itself. **Geocode variance** is about what the address providers made of it. Both go in every report's appendix as a short
summary, and each has a full report of its own.

| Report | What it gives | Reads |
|---|---|---|
| **Source data quality** | Google's own confidence: visit probability, place probability and activity-type probability, with how many records fall below thresholds you set. Hierarchy (nested visits). Records with missing fields. Timestamps that overlap, run backwards or repeat. Segments that start before the previous one ends. | **New** `fn::source_quality` |
| **Movement plausibility** | Jumps between consecutive fixes that need an impossible speed. Teleports (a fix far from both neighbours). Trips whose distance disagrees with their route. Stays shorter than the time between their own fixes. | **New** `fn::plausibility` |
| **Internal consistency** | Visits whose spot and Google place are far apart. Activity start and end against the visits either side. Paths against the activity they belong to (aligned, partial, none). Semantic labels that change for the same place. | **New** `fn::consistency`; path alignment already stored |

| Report | What it gives | Reads |
|---|---|---|
| **Coverage** | Per day: hours with any data, the longest silence, number of fixes, and days with no data. A calendar heat map. | **New** `fn::coverage` |
| **Geocode accuracy and variance** | The Accuracy screen's numbers for a window: Radar and Google within the variance, medians, where the providers disagree, unanswered spots, and the owner's checks with the accuracy they imply. | `fn::accuracy` |
| **Noise and duplicates** | GPS jitter hidden at the chosen radius, exact copies, twin fixes, and how much each changes the totals. | existing noise and twin reads, moved to the graph |
| **Two phones (draft)** | The dual-device signals, clearly marked draft. | to be rebuilt on the graph |
| **Method and provenance appendix** | Attached to every report: the export file and its sha256, what was loaded, the rules and thresholds used, the provider calls, and what each figure means. | **New** `fn::method` |

### E. Court preparation and presentation

Context first still holds: reports are context analysis until you flag material for evidence. When you do, the same
reports become exhibits.

| Output | What it gives |
|---|---|
| **Exhibit packet** | One PDF per exhibit set. It has: a cover with the case caption (Salem v. Kinzel, 2025-53985-DC); an exhibit index; each exhibit numbered, with a short plain-language caption; every page stamped with its exhibit and page number. A method and provenance appendix (sources, sha256, rules, thresholds, what each figure means) and the data files are attached. Every fact cites its source record and locator (the source-traceability rule). |
| **Plain-language summary** | One page per exhibit saying what it shows and what it does not, in short sentences. Limits are stated next to the claim (gaps, low-confidence records, geocode variance). |
| **Presentation mode** | Full-screen, large type, one point per screen, stepped with the arrow keys: a day replayed on the map, a place's visit calendar, a chart. It reads the same report definition, so what is shown in court matches the packet. |
| **Slides** | The same exhibits as a slide deck (PDF slides from Typst; PowerPoint through pandoc if wanted). |
| **Timeline exhibit** | A chronology of chosen days or events on one page each, with map thumbnails. |

### F. Exports

| Export | Formats |
|---|---|
| What is on screen | PDF (print layout of the current view); CSV and XLSX of the current table; PNG and SVG of the map or chart (the map export exists) |
| Data | GeoJSON, KML and GPX of the visits, paths and points in scope; CSV and JSON of any read |
| Full data package | Every table for a window, with a manifest (counts, sha256), zipped |

## Options ticked at run time, not decided once

When you run a report you tick what you want; the definition stores your usual choices. None of these is a fixed policy.

- Output: one PDF for the whole range (a section and bookmark per day), one PDF per day, or both.
- Label on every page: "Context analysis — not evidence" (ticked by default), an exhibit label, or none.
- Include: the method and provenance appendix, the data-quality summary, the geocode-variance summary, attached data files,
  maps, charts.
- Thresholds: the acceptable variance (default 30 m), low-confidence cut-offs, the noise radius, the minimum gap length.
- Layout: portrait or landscape, Letter, page numbers, exhibit stamps, a cover page.

## Gaps today

- No read builds a day as a narrative; the daily rundown is new work.
- No coverage read on the graph. The old gap and noise tables live in the old database.
- Place dossier, proximity across all record types, unusual-day scoring and period comparison are new reads.
- PDF charts and maps need two shared tools that are planned but not built: a chart tool (spec in, image out) and a
  static-map tool.
- There is no report storage, no `report_def` or `report_run`, no render route, no builder screen and no batch runner.
- The method appendix does not exist. Every figure needs its rule and threshold written next to it.
- GPX and KML exports do not exist.
- The rest of Geo Data still reads the old `geo` database; reports should read the graph (`geo2`).

## How it is built

1. **Reads first, in SurrealDB.** Each new read is one `fn::*` with a COMMENT and a docstring. A report section is
   "this function, shown this way". The builder's section list is generated from those comments, never hand-written.
2. **One render route** on the Platform API: `POST /api/reports/render` with `{def | def_id, params}`.
   - It runs the reads and writes Markdown and the data files (CSV, JSON, GeoJSON).
   - It renders charts and maps with the shared tools.
   - It compiles the PDF with `convert.typst-pdf`, then sets metadata and attaches the data files.
   - It records a `report_run`.
   - One day takes seconds and runs straight through. A book of many days runs as a background job: the Go engine's
     Temporal workflow, with one Activity per day.
3. **Screens.**
   - A "Report" button on every Geo Data tab prints that view.
   - A Reports tab lists the templates (Daily rundown, Weekly summary, Place dossier, Coverage, Accuracy…) and the past
     runs.
   - The builder adds, orders and configures sections from the catalogue and previews them live.
4. **Tests on the live data.** Each read is checked against a hand count for one known day. Each report is rendered
   once and read back: page count, metadata, attachments.

## Phases

| Phase | Delivers |
|---|---|
| 1 | Daily rundown (one day and a book); coverage; source data quality; render route with run-time options; "Print this view" |
| 2 | Weekly summary; movement plausibility and internal consistency; geocode variance report; method appendix; chart and static-map tools |
| 3 | Place dossier, proximity report, overnights, period comparison, unusual days |
| 4 | Court: exhibit packet, plain-language summaries, presentation mode, slides, timeline exhibit |
| 5 | Report builder, saved templates, GPX/KML/GeoJSON exports, full data package |

## Decisions for the owner

1. **Where finished reports are kept.**
   - (a) Default: a `report_run` record in SurrealDB, with the Markdown, PDF and data files in B2 under
     `propria-vault/reports/geo/<date>/`, and the Markdown also in Docstore so agents can read it.
   - (b) Only in SurrealDB/SurrealFS.
   - (c) Under a container's folder once the geo export becomes a container.
2. **Order.** The phases above, starting with the daily rundown, coverage and source data quality. Or name a different
   first report.

Everything else listed earlier as a choice (one PDF or many, the label, what to include) is a tick-box at run time.
