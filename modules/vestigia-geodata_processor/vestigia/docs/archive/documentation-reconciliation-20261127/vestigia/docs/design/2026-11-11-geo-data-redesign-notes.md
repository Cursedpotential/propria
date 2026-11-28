# Geo Data redesign: notes for the mockup (rev 3)

> _Byline: Claude Code · Fable 5.2 · 2026-11-11 23:55 EST, updated 2026-11-12. Mockup: `2026-11-11-geo-data-redesign-mockup.html`.
> Status: **built and live since 2026-11-12 01:58 EST**; the record list was rebuilt the same day (section 7). What is
> live and what was checked is in `modules/Consignatio/docs/LOG.md`, 2026-11-12._

## 1. Owner requests and where each one is

| Owner (2026-11-11) | In rev 3 |
|---|---|
| 21:54 Apply is pointless because ticks load at once | One Apply for dates and filters; grey until something changes, then blue, with Reset. Map layers load only on Draw map. |
| 21:54 The map should not load anything by default | No record data loads. The map opens on Genesee County with the home bases pinned (23:26: "I liked that"). |
| 21:54 A dropdown and a button for the same choice | One control type per kind of choice: segmented buttons to pick one of a few, a dropdown to pick one of many, tick-boxes to pick several. |
| 22:10 Which chart or map does a setting change? | Dates and filters are one bar for the whole page. Each view keeps its own settings on it. A view that does not follow the filters says so beside Export ("Filters not applied", "All dates"). |
| 22:10 The Charts page is noisy | Three charts shown, the rest under Add chart; dot charts replaced by an hour-of-day heatmap; one axis label per week. |
| 23:03 "never changed by the scope", "Your flags", the sentence in the scope bar | Removed. Labels are "Flagged", "All dates", "Filters not applied"; no sentences that explain the page. |
| 23:03 / 23:21 Fonts and sizing | Inter (the app's own font file), 13 px text, 20 px page title, 30 px controls, 34 px table rows. |
| 23:06 The results table is hard to look at | Separate columns for longest gap, start and end; numbers right-aligned; no button on every row; no caption. |
| 23:14 A small Export on every view, plus a Reports tab | Export beside the tabs on every view (report of that view, plus data or image). Reports is the sixth tab. |
| 23:20 The reports we researched go on the new tab | All 31 from `2026-11-11-reports-and-analysis.md`, in seven groups, each with its sections and the run-time options. |
| 23:21 How do I pick a day, a week, a month, a year or everything? | Day / Week / Month / 3 months / Year / All buttons, arrows to step, and the dates beside them. |
| 23:21 The map with the detailed points beside it | Record list on the left, map on the right (section 7); a row opens its address, place, coordinates (lat, lng, copy) and links. |
| 23:26 Do not hard-code her name | The person and timeline are a selector at the top, with "Add a person or timeline". |
| 23:26 Court preparation got dropped; a switch for court presentation | A "Court presentation" switch on every report (see section 4). |
| 23:37 Sources, API call dates and source file metadata with the evidence presentation | Three tick-boxes in the court options, on by default. |

## 2. Research recommendations (2026-11-11 research report)

| Recommendation | Source it cited | Status |
|---|---|---|
| Empty map with a clear way to fill it | NN/g, Carbon | Adopted: the Layers panel sits on the map with Draw map. |
| Own settings row for each chart and the map; one shared date range | Kibana | Adopted. |
| One Apply with a visible pending state and a Reset | Tableau | Adopted. |
| Layer ticks apply at once | Dawarich, Kepler | **Not adopted**: owner rule, nothing loads until he says. Display-only switches (home bases, cluster, hide noise, basemap) are instant. |
| A strip that shows what is applied | Kibana | Adopted: the filter pills and counts under the bar. |
| One time histogram for the whole page, with a draggable selection | Palantir | Adopted: the month strip with a brush. Dragging waits for Apply. |
| Heatmap in place of the dot charts | ApexCharts | Adopted. |
| One control type per kind of choice | Material, Primer, Carbon | Adopted. |
| Fewer tabs | Carbon | Adopted: 12 tabs become 6. |
| Kepler in the desktop app | kepler.gl package files | Adopted as a button; not embedded in this page. |
| Per-panel time override, shown on the panel | Kibana | Open question Q1. |
| Click a bar to select, then "filter to" | Palantir histogram | Adopted: click a bar, then "Set as date range" or "Show on map". |
| Playback speed 1x to 200x with a time bar | Magnet AXIOM Route View | Adopted: speed and step on the replay bar. |
| User-set step, no presets | QGIS temporal controller | Adopted: step by day or hour. |
| Cluster map | Cellebrite Inspector | Adopted as a display tick-box. |
| Saved views and search history | Timesketch | Saved views added as a button; search history not included. |
| Stats apart from the map | Dawarich | Adopted: record totals at the top. |
| Every chart has a table view; tooltips never the only way to read a value | dataviz skill | Adopted: table button on each bar chart. |
| Text in text colours, not series colours | dataviz skill | Adopted: totals are white with a colour dot that matches the map. |

Not verified: that ApexCharts' brush can drive the month strip (the fallback is visx brush, which supports React 19);
that Kepler's current alpha runs on React 19.

## 3. Where everything on today's page went

| Today | Rev 3 |
|---|---|
| Layer ticks (Visits, Activities, Paths, Points), Homes, Heatmap, Two phones | Layers panel on the map |
| Hide noise and radius, map style | Layers panel and the map's top-right corner, instant |
| Replay by day | Replay bar on the map |
| "Selected" panel | The open row in the record list beside the map |
| Map's table (Visits, Activities, Paths, Points, All events) | Record list beside the map; full tables under Tables |
| Visits, Places, Overnights, Late night tabs | Tables |
| Trips tab (place to place) | Tables, "Routes" |
| All visited locations | Tables, marked "All dates" |
| Charts tab (9 charts) and Anomalies tab (5 charts) | Charts: 3 shown, 11 under Add chart |
| Patterns tab | Analysis, Patterns |
| Dual-device (draft) tab | Analysis, Second device |
| Accuracy tab | Review, Place accuracy |
| Review tab | Review, Findings; owner flags under Flagged |
| Compare with a second scope | Compare |
| Clear filters | Filters, "Clear all filters" |
| Year dropdown, Whole record button, Period dropdown | Day / Week / Month / 3 months / Year / All |
| Chart by | Each chart's own Day / Week / Month / Year |
| Night 22–07 button | Filters, Arrival time, "Night, 22:00 – 07:00" |

## 4. Court presentation switch

Sources: owner 2026-11-11 14:09 ("And preparing for court. Presentation."), 23:26 and 23:37; section E of the reports
design. The word "switch" was not found in this session before 23:26 or in Engram, so the contents below are Claude's
reading and need the owner's check.

Off: every page is labelled "Context analysis — not evidence". On: the page label becomes the exhibit label and these
options appear: case caption, exhibit numbering, cover, exhibit index, exhibit stamp on every page, source cited for every
figure, source file metadata and checksum, provider call dates (Radar, Google), plain-language summary per exhibit,
recorded fact and inference marked separately, competing explanations, timeline exhibit, slides and presentation mode.

## 5. One rule for buttons

Anything that loads data waits for the button beside it: Apply (dates and filters), Draw map (layers), Run analysis,
Generate report. Anything that only changes how loaded data looks happens at once.

## 7. Record list, rebuilt 2026-11-12

Owner, 2026-11-12 09:56–10:24: "three different layer selectors all on screen at one time", "the list is sloppy and the text
too large", path rows "show empty even though they should show the first and last point and their alignment", "it doesn't
need tabs and boxes, just the boxes for the layers"; then, of Reitti's main view: copy its layout into our page.

- **One layer selector:** the Layers panel on the map. The record list has no tabs and no tick-boxes; it lists what is drawn.
  The first build broke this document's own rule (one control type per kind of choice): the mockup carried a five-button
  strip on the list and the build added a row of event tick-boxes.
- **One list in time order**, by day: a place, the move after it, the next place. Sources: Reitti's main view (screenshot
  read 2026-11-12: timeline left, map right, alternating place and "Trip" entries) and guides to Google Timeline's day view.
  The 2026-11-11 research read no application's record list; Google Timeline's layout, Reitti and Dawarich's day views
  were listed there as not verified.
- **One line per row:** time, a dot in the map layer's colour, name, length. Visit: street, then Google's place name or the
  city. Activity: type and miles, then from → to. Path: point count, miles and alignment, opening to its first and last
  point and every point in it. Gap: "No data".
- **Basemap picker** (Reitti has one): OpenFreeMap dark and streets (no key), Stadia dark and Stadia detailed (owner's key,
  set on the service). Only Stadia detailed (OSM Bright) has a house-number layer; no dark style checked has one.
- **Not adopted from Dawarich:** opening a day shows its visits even with the layer off. It breaks the owner's load rule.
- **Reitti itself** (AGPL-3.0, Java, PostGIS and Redis) is not deployed; the owner may run it on his desktop later.
- Claude's additions for the owner to veto: gap rows in the list; loose GPS point rows when GPS points is ticked without
  Paths; the list on the left.

## 6. Owner's answers, 2026-11-12 13:00

1. A single view does not take its own dates ("No").
2. Generated reports are kept in SurrealDB. At 15:47 he set the order: templates run and are saved to SurrealDB now and rendered at any time (database, then Markdown, then HTML or PDF), "somewhat interactive"; SurrealFS, so the documents show in folders like a file system, is a separate task that no longer comes first.
3. The court switch contents: he will check later. Still open.
4. Saved views: yes. Not built.
5. The page opens on Dark (Stadia). No dark style has house numbers; Dark and Detailed both stay as choices.
6. Reitti: later.
