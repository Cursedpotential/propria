# Seeing the geo analysis: maps, charts and tables over `analysis/geo` — PLAN, nothing built

> _Byline: Claude Code · Opus 5.5 · 2026-11-10. Status: proposal for the owner. Nothing in it is
> approved; every lettered choice has a default that applies only once the owner says go._

## What exists today

- SurrealDB 4.0.1 `surreal-analysis`, NS `analysis`, DB `geo`: 24 tables, 10 views, 34 stored
  functions (inventory read live 2026-11-10). Katrina Kinzel's Google Timeline export,
  2017-09-20 → 2024-08-05: 7,236 visits, 6,379 activities, 6,545 paths, 39,974 points, plus Google
  places, Radar answers and the six home bases. Backup: `b2:salem-data/db_backups/surrealdb/analysis-geo-20261110/`.
- The only way to see it: Surreal Studio with `db/surreal/queries/studio_saved_queries.surql`
  (tables, no maps or charts).
- `vestigia/ui`: a Next.js 16 app (deck.gl 9 over MapLibre 5) with pins, a heatmap, a time-of-day
  mode, a time scrubber and a known-place editor. It reads the **old** PostgreSQL `traceiq`
  `analysis.latest_events`, a different dataset with different ids, and has only ever run as a
  desktop dev server. Its "paths" mode draws one line through every event centroid, which is not a
  Google path.

## Rule for every choice below: modular and multiple (owner, 2026-11-10)

"I said modular and multiple … you don't need to remove one to add another." Every engine, path
mode, basemap, geocoder and plugin below is a module that sits beside the others and is switched on
or off in configuration, **and modules run concurrently** (owner, 02:01: "with concurrent use"):
- several geocoders are called at the same time for one point and their answers compared;
- several path modes and layers are drawn on the map at once;
- the MapLibre view and the kepler.gl view can be open side by side on the same time window;
- two basemaps can be compared with a swipe or side-by-side view.

Nothing is picked instead of something else; "default" only means what is switched on first.

## Decisions for the owner

**G1. Map engines (all of them, side by side).** From the MapLibre GIS & Analytics list the owner
sent (makewithmaplibre.com, 2026-11-10). Left out on purpose, not by preference: hosted products
(Felt, CARTO, Atlas.co, Plotly Studio) would upload Katrina Kinzel's location data to a third
party; Kibana/Elastic Maps needs Elasticsearch; FSQ Spatial Desktop is a desktop app (nothing runs
on the desktop). Over the same data and the same read functions:
- **MapLibre GL JS workspace with the plugins below and deck.gl layers on top** (on first). This is
  the engine `vestigia/ui` already uses (deck.gl 9 over MapLibre 5), so the plugins drop in. Heavy
  layers (39,974 points) come as windowed GeoJSON per time range, or as vector tiles if that is too
  slow (the maplibre-tile-sources skill puts 5,000-50,000 GeoJSON features in a 1-3 s "lag zone").
- **kepler.gl view** (open source, the engine under FSQ Spatial Desktop): its own time playback,
  trip layer, hexbins and filter panel, opened on the same window of data. It draws its own map, so
  the MapLibre plugins work in the first view, not this one.
- **GeoLens** (open-source catalog + map builder, OGC APIs): optional later, for publishing and
  cataloguing layers.

**MapLibre plugins the owner sent (2026-11-10)**, each pinned as a donor (PART, `UPSTREAM.json`):
| Plugin | Licence | What it does here |
|---|---|---|
| maplibre-gl-temporal-control (MUG-JP) | MIT | Time slider that animates time-series layers: playback over 2017-2024, and the one-day chain |
| map-gl-js-spiderfy (Nazka Mapps) | BSD-3 | Fans out visits stacked on one place (823 visits at 7416 Roger Thomas Dr) so each can be clicked |
| maplibre-gl-export (Water GIS) | MIT | Export the current view as PDF, PNG, JPEG or SVG at a chosen DPI and page size, for exhibits |
| MapLibre Theme (Pentatrion) | MIT | Restyles the map's own controls to the Workbench dark tokens |
| route-snapper (Dustin Carlino) | Apache-2.0 | Draws routes snapped to the road network. It snaps routes a person draws, not recorded GPS points, so it serves hand-drawn or corrected routes; matching the recorded points to roads (the "snap-to-road before any speed" rule) needs a map-matching engine (Valhalla or OSRM, self-hosted), listed as G9 |
| maplibre-gl-geocoder (MapLibre) | ISC | Address search box, G7 |

**G2. Where it lives.**
- **A (default): a card plus expanded module in the Workbench** (the donor contract in
  `docs/DONORS.md`: Workspace shell, dark charcoal/blue-slate tokens, no yellow, reads only through
  the Propria API). It reads through the one Probata Platform API (owner, 2026-10-31), which gets
  read routes over `analysis/geo`. Needs a check of which chat owns the Workbench lane before work
  starts there.
- B: the standalone `vestigia/ui` app on Coolify (the 2026-10-02 plan's V-2 A). Faster, but it is a
  second backend and a new container, against the newer donor contract and one-backend rulings.

**G3. Path display modes (owner, 2026-11-09: "we might need to discuss how to properly display the
paths").** All of these, as a switch on the map:
- each `geo_path` array as its own line, animated by its point times, coloured by its review class
  (aligned / partial / multi-activity / no activity / single point) (on first);
- the GPS points only, joined by thin lines inside each array;
- only paths that line up with an activity, the rest listed in the review table;
- the road-snapped version of each path once G9 exists.

**G4. Basemaps (several, chosen on the map).** Carto's public tiles send every viewed area to Carto
and break the "serve assets locally" note, so the self-hosted one is on first:
- self-hosted vector tiles: a Protomaps PMTiles extract of Michigan on B2, served same-origin
  through the `pmtiles` protocol (`url: 'pmtiles://…'`, which reads the zoom range from the
  archive header) (on first);
- Carto light and dark (what `vestigia/ui` uses now), off until switched on;
- room for aerial imagery or terrain as further basemaps later.

**G5. The old app and its data.** The known-place editor writes to PostgreSQL `traceiq`. Both stay:
`vestigia/ui` keeps working on its old data (no deletion), and known-place labels are also brought
into a `geo_known_place` enrichment table in `analysis/geo`, so the new views can use them.

**G6. Access.** **A (default): tailnet only** (`svc:` service tagged `tag:docker`); sign-in waits for
the Keycloak work. B: behind Keycloak from the start.

**G7. Address search on the map** (owner sent maplibre-gl-geocoder, 2026-11-10: MapLibre's official
search-box control, ISC licence, works with any geocoding provider).
- **A (default): add it, searching our own data first** (Google place names and addresses, Radar
  addresses, home bases in `analysis/geo`), then the G8 geocoder for any other address. Type
  "11090 Varna St" and the map flies there with that place's visits listed.
- B: leave search out.

**G8. Geocoding: many providers, configured, checking each other** (owner, 2026-11-10: "build
this with options, not just a single solution … one service to check, another service to check
another service … configurable … add Google and Radar, but those are going to be custom … add
Mapify and a couple others"; and keep the old enrichment data).

What already exists and is reused, not rebuilt: ADR-0014 (accepted 2026-07-24) and
`ops/provider.py` make each provider **data, not code**: a provider row (functions served, base
URL, enabled, rate and cost), call templates (method, URL template, auth header), credentials in
their own audited table, and a ledger row for every call. Geoapify, HERE and Radar passed live
reverse-geocode calls on 2026-07-26 (`ops/PROVIDER_TEST_REPORT.md`); Google is registered with no
template yet. That registry lives in PostgreSQL `traceiq`; its old call ledger and results are the
"old enrichment data" to bring across (contents not yet read: the owner stopped a read-only look on
2026-11-10, so the counts come when he says go).

The design:
1. **Provider registry** (ADR-0014 rows): every provider is configured, switched on or off,
   given a priority, a daily quota, its terms (may results be stored, may they be shown on a
   non-Google map) and where its key lives. A new provider with the same request shape is a new
   row; a provider whose answer looks different gets one small response mapping, nothing more.
2. **Check chains, configurable**: a chain is an ordered list of steps, each a provider with a
   role: **answer**, **verify** (asks the second provider and records agree / disagree with the
   distance between the two answers), **tie-break** (a third provider when the first two
   disagree by more than a set distance), and **fill** (only where earlier steps returned
   nothing). Steps run in sequence, or a group of providers runs **concurrently** for the same
   request and all their answers are compared at once (each provider keeps its own rate limit and
   quota). Example default chain for a visit: Radar answer (custom, already held for 6,965
   visits) → Google verify (custom, already held for 7,236) → Nominatim tie-break → Geoapify fill.
   Chains, distances and roles are rows in `geo_parameter`-style tables, edited in Studio or the
   UI.
3. **Results stay enrichment**: one result table for every provider (request, provider, answer
   point, address parts, distance to the request, raw response, call id), plus a **consensus**
   record per visit or point (which providers agreed, the spread in metres, the chosen answer and
   why). Disagreements beyond the set distance become `geo_review` items (rule
   `GEOCODE_DISAGREE`). The existing `geo_place` (Google) and `geo_radar` (Radar) tables become the
   first two providers' results as they stand; nothing in them is rewritten.
4. **Where calls run**: on the server, as Temporal Activities started by the Go engine (the donor
   contract), never from the browser or the desktop. Every call writes its ledger row (process
   journaling, PostgreSQL) and its result (SurrealDB `analysis/geo`).

Providers offered (each a row; the owner switches on the ones he wants):
| Provider | Kind | Free tier (makewithmaplibre.com, checked Sept 2026) | Storing results |
|---|---|---|---|
| Radar | custom, already loaded | (not on the list) | to check |
| Google | custom, already loaded | 10,000/month | restricted; not with a non-Google map |
| Nominatim | self-hosted (OSM, PostgreSQL) | unlimited | allowed |
| Photon | self-hosted (OSM, Elasticsearch) | unlimited | allowed |
| Pelias | self-hosted (OSM + Who's on First + GeoNames + OpenAddresses, Elasticsearch) | unlimited | allowed |
| Geoapify ("Mapify"?) | hosted, tested 2026-07-26 | 3,000/day | allowed |
| MapTiler | hosted | 100,000/month, non-commercial | allowed |
| OpenCage | hosted | trial only | allowed |
| HERE | hosted, tested 2026-07-26 | 30,000/month | restricted (30 days) |
| TomTom | hosted | 20,000 + 20,000/month | restricted |
| Esri, Stadia, Mapbox, Amazon, Azure, Jawg | hosted | see the list | restricted or forbidden |

**Where each provider's data comes from (owner asked, 2026-11-10).** Two providers that read the same
map are not two independent checks, so every provider row records its **data family**, and a
verify or tie-break step prefers a provider from a different family than the answer it checks. Where a
response names its own source, that per-answer source is stored too (Geoapify returns
`properties.datasource.sourcename`, e.g. `openstreetmap`; Pelias, Stadia and Geocode Earth return a
`source` such as `osm`, `oa`, `wof`, `gn`). Families as known on 2026-11-10, to be confirmed against
each provider's own documentation before a row is marked confirmed:
- OpenStreetMap: Nominatim, Photon, Jawg, Maptoolkit; mostly OSM: Geoapify, MapTiler, OpenCage.
- OSM + OpenAddresses + Who's on First + GeoNames: Pelias, Stadia.
- Own proprietary map: Google, HERE, TomTom.
- Mixed or bought in: Radar ("open and commercial datasets", no named list found), Esri, Mapbox,
  Amazon Location (HERE and Esri underneath), Azure Maps (TomTom data since 2019 per Microsoft and
  TomTom; current geocoding sources not confirmed).

**Old enrichment data in PostgreSQL `traceiq` (read-only look, 2026-11-10 04:55).** To be brought in
as provider results, each row keeping its source file:
- `geo.legacy_radar_cache`: 49,250 Radar rows from 901 source files (38,588 distinct), the largest
  `lite/radar_geocode_cache.db` (18,968 rows) and two copies of `geocoding_cache (1).json` (5,902
  each).
- `src.radar_api_batch`: 8,958 raw Radar responses, 5,688 distinct coordinates, 896 batch files, all
  called 2025-07-12.
- `src.radar_csv`: 4,760 coordinates with review columns (good/bad/questionable match, manually
  verified, custom label), all unset.
- `src.google_place_cache`: 643 places, the same count as `geo_place`.
- `geo.provider`: 8 providers (Radar, Geoapify, HERE, Google, geodata; road-snap Mapbox, OSRM,
  Valhalla switched off), 10 logged calls. Credentials stay where they are.
- `ref.known_place`: 3 rows, all test rows ("smoke test place", "Test Place", "LatLng Place"), so
  there are no real known-place labels to bring across (G5).
How many of these coordinates are not already in `geo_radar` (6,136) is measured when they are
loaded.

Self-hosting cost: Nominatim needs its own PostgreSQL; Photon and Pelias each need Elasticsearch
(new infrastructure, which the platform has avoided so far). Each is a new Coolify service on
ovh-files on `/` (164 GB free; `/data` is 85 % full), sized and timed on the server before any
download, numbers shown first.
Every provider in the table is configured as a module; any number run at once, and adding one
never removes another. Switched on first: Radar and Google (held data), Nominatim (self-hosted,
Michigan) and Geoapify. The rest are configured and switched on as keys and services exist; Photon
and Pelias come in as further self-hosted modules when the owner wants them (each is its own
service).

**G9. Snap-to-road (map matching).** Needed before any speed is shown. Valhalla (its Meili matcher)
or OSRM, self-hosted with a Michigan extract, as another configured provider of kind `road-snap`
(ADR-0014 already names that function). Same sizing-first rule. Default: plan it, build after G8.

## The data seam (same for every option)

All reads are stored functions in `analysis/geo` (logic stays durable in the database), windowed
over the time-keyed `*_t` tables, each returning `{ rows, total_in_window, truncated }` so a window is
never shown as the whole record:
`fn::geo_window_visits($src, $from, $to, $limit)`, `…_activities`, `…_paths` (line + point times +
review class), `…_points`, `…_review`, and small fixed ones (homes, places, monthly counts). The
API route only calls these; no SurrealQL in route code. Credential: a Surreal database user for the
API, stored in Coolify env and `~/.secrets`, never in Git.

## What to show — strike any line you don't want

Map layers
1. Visits, coloured by Google type (HOME, WORK, UNKNOWN …), sized by time spent.
2. Paths per G3.
3. GPS points (optional layer, off by default).
4. Home bases: the six, each with its date range and the at-home radius ring (radius waits on the
   open 200 m question).
5. Overnight and late-night visits highlighted.
6. Review items: unaligned paths, activities without points, recording gaps (gap = a marked span on
   the time bar, not a map shape).
7. DRAFT dual-device layer, labelled DRAFT: T1 off-visit points with a line to the visit place, T4
   same-minute pairs, T2 flips.
8. Heatmap or hexbins of points.

Time
9. Time bar with playback over the whole 2017–2024 record, with the loaded window always shown
   against the full extent.
10. One-day view: visit → activity → path → visit in order, Eastern time, hours and minutes, miles
    to a tenth.

Charts (from the owner's chart-library list; served locally, no CDN)
11. Visits per month, stacked by type.
12. Overnights per month, at home vs away.
13. Late-night starts: weekday × hour grid.
14. Top places by visits and by time.
15. Time at each home base, per home period.
16. DRAFT dual-device hits per month (shows the September 2019 cluster).
17. Recording gaps over time.

Tables (Glide Data Grid, sortable, CSV export)
18. Each Studio saved query as a table: unique places, GPS cells, overnights away, late night,
    review items, home bases, parameters, dual-device tests.

Display rules throughout: hours and minutes (seconds kept underneath), miles to a tenth, Eastern
time, no speed until snap-to-road, full names, every row links to its record id.

## Build order (after sign-off)

1. Windowed stored functions in a new `db/surreal/0006_geo_read.surql`; validated with the surreal
   CLI on the server, read back live.
2. Read routes in the chosen backend (G2).
3. Map engine (G1) with layers 1–8, time bar 9–10.
4. Charts 11–17, tables 18.
5. Deploy from `main` on Coolify (port registry entry, `svc:` registration, credentials in Coolify
   env); verify on the live tailnet URL in the browser pane with screenshots. Nothing runs on the
   desktop at any step.

## Not reached during planning

Docstore and memsearch need sign-in (`/mcp`), so the decision preflight could not search them;
the local code search tool failed. Owner decisions were taken from the root `AGENTS.md`,
`docs/DONORS.md`, the Workbench web `AGENTS.md`, the 2026-10-02 continuation plan and this session.
