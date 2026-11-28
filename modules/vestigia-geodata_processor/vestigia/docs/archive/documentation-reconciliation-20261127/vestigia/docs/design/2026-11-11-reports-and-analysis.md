# Geo reports, analysis and exports — design proposal

> _Byline: Claude Code · Opus 5.5 · 2026-11-11; status updated 2026-11-12 (Claude Code · Fable 5.2). Status: the owner's 2026-11-12 15:47 order built the core:
> templates (`report_def`) and saved runs (`report_run`, `report_section`) in `db/graph/017_reports.surql`, rendered as Markdown and an HTML page by
> the Platform API (`/api/geo/reports…`). By 16:50 the same day 18 templates run at least one section (reads in `018_report_reads.surql` and `019_report_reads_2.surql`); the others
> wait for their reads. The Typst PDF, charts, maps, the builder and the B2 copies are not built. What follows is the proposal as written._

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

### C2. Where the data went silent (owner 14:11: "locations in which there was a gap in data after, especially at night")

Every silence has a last place before it and a first place after it. This report is built around those two places.

| Report | What it gives | Reads |
|---|---|---|
| **Gap anchors** | Each silence with its last place, its first place after, how long it lasted, the distance between the two places, and whether it ran overnight. Ranked lists: the places where silences most often begin, and the places where she most often reappears. | `fn::gaps` (built) plus **new** `fn::gap_anchors` |
| **Night silences** | Silences that begin between 22:00 and 07:00, or cover most of a night. Gives the last place before each and the first place after, and whether she reappeared somewhere other than where she went silent. Repeated night silences at the same place are grouped. | **new** `fn::night_gaps` |
| **Silences unusual for her** | Her own silence pattern by hour and weekday is the baseline. A silence is flagged when it happens at an hour or on a day where she is normally recorded, or when it lasts far longer than usual. | **new** `fn::gap_baseline` |
| **Could she have got there?** | For each silence that ends somewhere else: the shortest drive time between the two places, compared with the length of the silence. An impossible gap is a finding. A possible gap shows only that the route is unknown. | **new** `fn::gap_feasibility` (straight-line distance first; road time later if a routing service is added) |

Sorting the gaps, from Winkler, Mesaric and Axhausen (ETH Zurich, 2021):
- About 65% of silences end within 100 m of where they started. Those are most likely an idle phone.
- Silences that end somewhere else, silences at night, and long silences are the ones worth a person's attention.

### C2b. Hidden stops: trips and stretches that took too long (owner 14:13)

Owner: flag places where the time between two points is far longer than the distance needs ("more than 125%, 150% of the
time it should have taken to get from point A to point B"), because some of those are really stops.

Measured on the graph, 2026-11-11. Her own median driving pace, by trip length:

| Trip length | Median pace (s per km) |
|---|---|
| Under 3 km | 221 |
| 3–10 km | 143 |
| 10–30 km | 104 |
| Over 30 km | 91 |

Measured against that pace, of 5,614 drives over 500 m:

| Took more than | Drives |
|---|---|
| 125% of expected | 2,194 |
| 150% | 1,815 |
| 200% | 1,348 |
| 300% | 898 |

Trip time alone flags too many to read, because a Google "trip" often includes parking and waiting. The check therefore
works **step by step**, as the owner set out (14:16): "calculate the expected time from point to point, then flag any
point-to-point duration that was 125 or 150% greater. A set 20 minutes might be a nice flag, but that's not going to help
detect anomalies."

**Steps checked:**
- every pair of consecutive GPS fixes in a path;
- the end of one visit to the start of the next;
- each trip as a whole.

**Expected time, by level (owner 14:18: haversine for point to point, Radar for paths and activities):**
- **Fix to fix, and visit to visit: haversine only, no API calls.** Straight-line distance times her own detour factor,
  at her own pace for that mode, distance band and hour. The detour factor is measured from her data: Google's trip
  distance against the straight line between the trip's ends. Her pace is the median measured above.
- **Whole trips and paths: Radar routing.** One `GET /v1/route/distance` per trip, from its start point to its end point,
  with `modes` matching the trip (`car` or `foot`) and `departureTime` set to the trip's start, so the duration reflects
  historical traffic for that hour. A path uses its trip's answer.
  - Answers are cached by the pair of 4-decimal keys, the mode and the hour, and stored whole.
  - The rate limit is 50 requests per second.
  - The matrix endpoint is not used.
  - Source: docs.radar.com/api, Routing, read 2026-11-11.
  - Counted on the graph, 2026-11-11:

    | Item | Count |
    |---|---|
    | Trips | 6,375 |
    | Trips of 200 m or more | 6,161 |
    | Distinct start-end-mode pairs | 5,459 |
    | Calls needed, by pair and hour | 5,886 |

    No call is made until the owner approves the count, on the test key, at a gentle rate.

**Full resolution (owner 14:19).** Point-to-point distances and times use each fix's full-resolution coordinate and
timestamp, never the 4-decimal key. Snap-to-road input will also be full resolution. The 4-decimal key is used only
to cache trip-level Radar answers.

**Radar routing run (approved 14:20).**
- 5,885 calls, one per trip start, end, mode and hour, on the test key at 5 per second, started 2026-11-11 about 14:30 EST.
- The first 5 were read back: 200, with duration, route distance and straight-line distance stored whole in `route_estimate`.
- Script `ops/radar_route.py`, schema `db/graph/010_routing.surql`.

**Snap to road needs another service** (owner 14:20: Radar's route match is not in its free test plan). Options, from
their documentation read 2026-11-11:

| Option | What it is | Catch |
|---|---|---|
| Valhalla `trace_route` / `trace_attributes` | Open source, self-hosted on our server over OpenStreetMap; returns the snapped route, elapsed time per point, road names and speed limits | A new server service (your approval); Michigan map data to build |
| OSRM `/match` | Open source, self-hosted; returns matched geometry, per-leg duration and a 0–1 confidence | A new server service (your approval) |
| Hosted OSRM (simplerouting.io free; osrmroute.com daily free quota) | Same OSRM match API, no server to run | Sends her coordinates to a third party |
| Mapbox Map Matching | Hosted, 100 points per request | Results must be shown on a Mapbox map (their terms), and billed per request beyond a free tier |

All of them want dense traces (one point every 1–10 s). Her paths are about one fix a minute, so matches will be rough
and the confidence score matters. Default proposal: Valhalla self-hosted on ovh-files, once you approve a new service.

**Flag:** a step whose actual duration is more than the threshold times the expected duration. The threshold is a tick
option: 125%, 150% (default), 200% or 300%. Each flag gives the expected and actual times, the excess in minutes, the two
points and their addresses, the hour, and which expected-time source was used. Steps shorter than the GPS noise distance
(default 100 m, adjustable) are not judged by speed, since jitter makes their speed meaningless; they count only toward
dwell time.

**Grouping:** consecutive flagged steps in one place are merged into one finding with its time window. Findings are
ranked by excess minutes. A summary ranks the places where they recur, by weekday and hour.

**The fixed stay rule is only a secondary marker.** The standard stay-point rule (200 m for 30 minutes; Li, Zheng, Xie
et al., "Mining user similarity based on location history", ACM SIGSPATIAL 2008, with 20 to 40 minutes tested as
equivalent in Zheng et al., ACM TWEB 2011) marks long stays. Detection is the ratio above.

**Cost control (standing rule):** point-to-point checks make no calls. Trip-level calls are counted above and wait for
your approval.

Gap found while measuring: the per-fix step distance (`derived.step_m` on `track_point`) is empty on all 39,974 fixes,
so the track-point builder has to be re-run before step 2 works.

### C3. Behaviour measures from the research

| Measure | What it shows | Source |
|---|---|---|
| **Radius of gyration** per day and per part of day | How widely she ranged. At night it is normally far smaller than in the day, so a night with a large radius stands out. | Oliveira et al., "On the regularity of human mobility", 2016 |
| **Location entropy and predictability** | How regular her movement is, by week and by month. A rise means her routine changed. | Song et al., 2010; Qin et al., "Patterns, Entropy, and Predictability of Human Mobility and Life", 2012 |
| **Day types** | Her days clustered into a few usual kinds (home day, work day, out day). Each day scored by how well it fits one; the worst fits are the unusual days. | Qin et al., 2012 |
| **Home and anchor places** | The places where she is at night, and during the weekday middle of the day, computed from the data. Compared with Google's labels and with the home periods. | Google Latitude location-history paper; Trackintel (Martin et al.), OSNA method |
| **Stays and trips as a sequence** | Where she usually goes next from each place, and at what hour. A transition she rarely makes is flagged. | Wen et al., "Uncertainty-aware Human Mobility Modeling and Anomaly Detection" (USTAD), 2024 |
| **Time at home, unique places, distance, routine index** | The standard daily mobility measures, per day and per week. | Müller et al., "Analyzing GPS Data for Psychological Research: A Tutorial" |

### How the reports state limits (from forensic practice)

- **Absence of data is not absence from a place.** Battery saving, location settings, signal and retention all create
  gaps. Each gap is reported with its possible causes, not read as behaviour. Sources: the Computer Forensics Lab
  geolocation guide; AMR Digital Forensics on timeline reconstruction.
- **The data places the phone, not the person.** Every finding is worded about the device unless something else ties
  her to it. Source: Casey et al., "Structuring the Evaluation of Location-Related Mobile Device Evidence", DFRWS 2020.
- **Observation and inference are kept apart.** Each statement says whether it is a recorded fact or a conclusion
  drawn from facts, and which records support it. Source: AMR Digital Forensics.
- **Contradictions are findings.** Contradictions between records are listed, never quietly resolved. Source: the
  forensics timeline guidance above.
- **Known accuracy of Google Timeline.**
  - In seven validation studies it captured 32% to 95% of what happened. It is good at where the phone was and weaker
    at trips; about 1 day in 8 was empty in the largest study (summary in Stanford Tech Review, 2026).
  - The true position was inside Google's accuracy circle 52% of the time on GPS and 7% on Wi-Fi (Macarulla Rodriguez
    et al., 2018).
  - The data-quality appendix says this next to the figures it affects.
- **Competing explanations for court.** For a key claim, the report sets out the competing explanations (for example,
  "the phone was at X during the night" against "elsewhere"), and how well the records fit each. This is the
  evaluation structure in Casey et al., 2020.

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
| 3 | Hidden stops (fix to fix and visit to visit by haversine; whole trips by Radar routing, 5,886 calls after approval; 125/150% flags); gap anchors, night silences, silences unusual for her, could-she-have-got-there; place dossier, proximity, overnights, period comparison |
| 3b | Behaviour measures: radius of gyration, entropy, day types, anchor places, transition anomalies, unusual days |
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
