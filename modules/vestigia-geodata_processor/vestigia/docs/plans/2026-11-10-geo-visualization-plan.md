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

## Decisions for the owner

**G1. Which map engine.** From the MapLibre GIS & Analytics list the owner sent
(makewithmaplibre.com, 2026-11-10). Hosted products (Felt, CARTO, Atlas.co, Plotly Studio) would
upload Katrina Kinzel's location data to a third party; Kibana/Elastic Maps needs Elasticsearch (no
new infrastructure); FSQ Spatial Desktop is a desktop app (nothing runs on the desktop).
- **A (default): kepler.gl** (open source, the engine under FSQ Spatial Desktop), as a donor in
  PART mode with an `UPSTREAM.json` pin. It already has what this data needs: time playback, a trip
  layer that animates a path through its own timestamps, point, arc, hexbin and heatmap layers,
  filters and a layer panel. Fed from our endpoints, self-hosted.
- B: extend the existing `vestigia/ui` deck.gl map by hand.
- C: GeoLens (open-source catalog + map builder, OGC APIs). Built for cataloguing layers more than
  for a timeline.
- To check before building A: kepler.gl's current release and whether it runs on MapLibre without
  a Mapbox token.

**G2. Where it lives.**
- **A (default): a card plus expanded module in the Workbench** (the donor contract in
  `docs/DONORS.md`: Workspace shell, dark charcoal/blue-slate tokens, no yellow, reads only through
  the Propria API). It reads through the one Probata Platform API (owner, 2026-10-31), which gets
  read routes over `analysis/geo`. Needs a check of which chat owns the Workbench lane before work
  starts there.
- B: the standalone `vestigia/ui` app on Coolify (the 2026-10-02 plan's V-2 A). Faster, but it is a
  second backend and a new container, against the newer donor contract and one-backend rulings.

**G3. Paths (owner, 2026-11-09: "we might need to discuss how to properly display the paths").**
- **A (default): each `geo_path` array drawn as its own line**, animated by its point times (kepler
  trip layer), coloured by its review class (aligned / partial / multi-activity / no activity /
  single point).
- B: only the GPS points, joined by thin lines inside each array.
- C: only paths that line up with an activity; the rest listed in the review table.

**G4. Basemap.** Carto's public tiles send every viewed area to Carto and break the "serve assets
locally" note.
- **A (default): self-hosted vector tiles** (one Protomaps PMTiles extract of Michigan, kept on B2
  and served same-origin).
- B: Carto public tiles (what `vestigia/ui` uses now).

**G5. The old app and its data.** The known-place editor writes to PostgreSQL `traceiq`.
- **A (default): park `vestigia/ui` unchanged** (no deletion); known-place labels move to a
  `geo_known_place` enrichment table in `analysis/geo` when the map is built.
- B: keep `vestigia/ui` running as well, on its old data.

**G6. Access.** **A (default): tailnet only** (`svc:` service tagged `tag:docker`); sign-in waits for
the Keycloak work. B: behind Keycloak from the start.

**G7. Address search on the map** (owner sent maplibre-gl-geocoder, 2026-11-10: MapLibre's official
search-box control, ISC licence, works with any geocoding provider).
- **A (default): add it, searching our own data first** (Google place names and addresses, Radar
  addresses, home bases in `analysis/geo`), then the G8 geocoder for any other address. Type
  "11090 Varna St" and the map flies there with that place's visits listed.
- B: leave search out.

**G8. A geocoder we run ourselves** (owner sent Nominatim, 2026-11-10: OpenStreetMap's geocoding
engine, GPL-3.0, self-hosted). The public nominatim.openstreetmap.org allows one request a second
and no bulk use, and would see every coordinate, so only a self-hosted copy fits.
- **A (default): self-hosted Nominatim with a Michigan extract**, as a third reverse-geocode
  source beside Google and Radar, loaded into its own enrichment table `geo_osm` (no change to raw
  tables). It fills what the other two miss: 271 visits have no Radar answer, and only 19,887 of
  39,974 points have a Radar address within 40 m. It also serves the G7 search box. Cost: one new
  Coolify service on ovh-files (a new container, for sign-off), a one-time Michigan import, and
  disk on `/` (164 GB free; `/data` is 85 % full, so not there). Import size and time to be
  measured on the server before any download, with the numbers shown first.
- B: not now; search and enrichment stay with Google and Radar.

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
