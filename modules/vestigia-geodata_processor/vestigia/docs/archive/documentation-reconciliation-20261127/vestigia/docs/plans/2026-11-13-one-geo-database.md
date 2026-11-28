# One geo database: merge plan and load runbook

> _Byline: Claude Code · Fable 5.2 · 2026-11-13. Status: plan written before any database change; steps are ticked here as they are done and checked. Facts of each day go in `modules/Consignatio/docs/LOG.md`._

Owner, 2026-11-13 03:20–03:21: "Should they just be merged? I figured that's what we would do. I don't know why we're going to have two." "DO IT. And figure out how to get this right and make sure it's documented. Because her file is 13 megabytes. Mine is 55."

## Where things stand

Both databases are on `surreal-analysis` (SurrealDB 4.0.1, ovh-files, `100.91.190.107:8479`), namespace `analysis`.

| | `geo` (first build, 2026-11-09) | `geo2` (graph, 2026-11-10) |
|---|---|---|
| Shape | One raw table per record type and a derived table beside each | Graph: person, export, location, visits and trips as edges, tracks, points |
| Loaded from | The export file, through DuckDB (`ops/explode_timeline_duckdb.py`, `ops/load_timeline_surreal.py`) | `geo`, by `ops/build_graph.py` |
| Read by | Map, Tables, Charts, Summaries (22 `fn::geo_*` calls in `server/geo/__init__.py`) | Analysis, Review, Reports (`ANALYSES`, report routes) |
| Records | 7,236 visits, 6,379 activities, 6,545 paths, 39,974 points | 7,236 visits, 6,375 trips, 6,545 tracks, 39,974 points |

`geo2` becomes the one database. `geo` is retired at the end, with the owner's yes.

## Problems the merge has to solve

1. **`geo2` assumes one person and one export.**
   - `$subject` is a database-wide parameter fixed to `person:katrina_kinzel` (`db/graph/009_review_fixes.surql`); 33 uses across nine files.
   - `fn::export_sha()` returns the first export it finds; 12 uses.
   - `ops/build_graph.py` has the export's sha256 and the person as constants.
   - Reports never pass the picked export to an analysis; several reads (the `followed_by` reads in `018`) filter on neither.
   - With a second export loaded, most reads would mix the two people. This must be fixed before Matt's file is loaded.
2. **The load chain runs through the database being retired:** file → DuckDB → `geo` → `fn::geo_build` → `build_graph.py` → builders run by hand. A builder that was run for part of the record and never checked is how the night labels ended up covering 2017–2019 only (found 2026-11-12).
3. **Four activities are missing from `geo2`** (segment 2106, 13790, 14618, 18567). Cause: `phase_trips` skips an activity with no end location (`if not a.get("to_key"): continue`), because a trip is an edge to a location. They are not ordinary activities: all four are Google `timelineMemory` trip records (a start and end time, one destination `placeId`, and `distanceFromOriginKms` of 59, 100, 103 and 53), the only four of that kind in her export. Owner, 2026-11-13 03:29: they must be visible; a record with no end point is still data. They get their own record kind ("Google trip memory"), listed with every other record, with the destination place resolved from its place ID.
4. **Row caps cut silently.** `MAX_LIMIT` is 50,000 and the events route has no "cut off" flag. Her record has 39,974 points; a file four times the size passes the cap. Tables need server paging.
5. **Path records have no verbatim JSON in either database** (visits and activities do). The original is only in the export file, which is not on the server.
6. **Uncommitted edits by another session** sit in `db/surreal/` (`0004`, `0007`, `0019`, `0021`, `0022`). Nothing there is ported or retired without telling that session.

## Owner rulings this build must honour

- No deduping: every source record is in the database (2026-11-12 23:32).
- A path runs from its first point to its last point in every view. Google's two-hour block stays in the stored JSON for provenance and is used nowhere (2026-11-13 03:12–03:14).
- Never change her original records; derived values live in `derived{}` or their own tables.
- Coordinates shown "lat, lng"; storage stays [lng, lat].
- Tables screen (2026-11-13 01:05–02:59): one kind of control per choice; dates and Apply on the table; paged and memory-safe for any range; a row opens details, the path's points and the map beside it; every coordinate pair, address and Google place is its own link.
- Flat raw view (02:54–03:11): one point per row; export order and time order; in time order an activity is split into its start and its end with the points between.
- "Residence" label: parked (01:39).

## Open, for the owner

- **Database name.** Claude's proposal (03:24, not confirmed): one database for every location source, the source as a label on each record (export format and person), final name `geo`. The owner asked whether the label, the database or the namespace should say "Google Timeline" because Snapchat and other small sources are coming. `OWNER-RULES.md` puts geo data in `analysis/geo` on its own server (2026-11-09). Not blocking until retirement; SurrealDB has no rename, so a new name costs an export and import.
- **Getting the export files onto the server** (for path JSON and for the direct load): a transfer, so count, size, source and destination are stated and signed off first.
- **Retiring `geo`**: export to B2, verify, remove. Waits for the owner.

## Design review (SurrealDB graph adviser, 2026-11-13 03:43 EST; advice, not yet owner-approved)

Owner, 03:32: "Do we have to reconsider the database design? Don't go by my rules ... consult the best practices ... the surreal specialist agent ... the documentation and examples." The adviser read the graph schema, the functions, the loader and three SurrealDB doc pages (record ids, SELECT, USE). It ran no live query; its doc quotes came through a summarising model. Claude has not re-verified its claims except where noted.

**Verdict: keep the graph and its record-id spine; change five parts.**

| Part | Verdict | Why |
|---|---|---|
| Record ids led by the export's sha256 | Keep | The sha never changes; who a stream belongs to can be corrected without rewriting ids; id ranges are the reliably fast read |
| One fixed person (`$subject`), `fn::export_sha()`, `SELECT ... FROM ONLY export LIMIT 1` | Remove | Each assumes one export; the last idiom was missing from this plan's counts (`004:35`, `005:25`, `009:39`) |
| Visits as person -> location edges on a shared 4-decimal spot | Keep, with fixes | Records with no coordinate, and bare points, cannot be edges and go in plain tables; per-spot counts (`labels.visits`, `listed_as.visits`, `grouped_as`, `trips_to`) mix people once a second person loads; "same place" must be decided by distance, never by key equality |
| Four trip tables, one per mode | Merge into one `trip` with a `mode` field | Every read joins four tables and every field is defined four times; the closed `movement` type would reject a mode her file does not contain (IN_BUS, FLYING) when Matt's file has it; `semantic` has the same risk |
| Points in their own table | Keep; make the track optional, add accuracy and the verbatim row | A source with only bare points (Snapchat) could not load today |
| Track ids | Re-key on the first point's time | They are keyed on Google's two-hour block start, so a window read by id misses tracks at the edges |

**Model for more people, exports, devices and formats:** `export` is one source file, carrying its `format`, its `person` and, only when the source names one, a `device`. Every record keeps id `[export, time, ...]`, its verbatim `raw` and a separate `derived{}`. What differs between sources is which record kinds they have and what is inside `raw`.

**How reads are scoped:** one resolver, `fn::scope({export | person | format, from, to})`, returns the exports and the window; an unknown export returns nothing. Reads run one id range per export and merge. The flat list pages by a cursor `(time, table, id)`, reading a page plus one row from each table, instead of sorting everything and slicing.

**One database:** yes. Co-presence and "near this address across everyone" need all sources together, and no single statement reads across databases. Name `analysis/geo`, source and person as data on `export`. There is no rename, so `geo2` becomes `geo` by one export and import when the old `geo` is retired.

**Order:** (1) add `fn::scope` and move every read to it, old wrappers kept; check identical JSON for her export and empty for a made-up sha. (2) Scope the builders (they delete and rebuild whole tables today). (3) Fix track ids. (4) Create `trip`, copy the 6,375 edges, switch reads. (5) Loosen the schema for other sources. (6) Direct loader; load Matt's export; run a co-presence check on a known day. (7) Remove what nothing calls.

**Fragile at four times the size (from reading the code, not measured):** `fn::query` loads the whole window into memory before filtering (`005:35-55`); five sub-reads per track (`004:91-95`); a scan of `place` and `visited` per row in `fn::trip_memories` (`022`); the API's 50,000-row cap has no cursor. Possible bug: `fn::build_track_points` builds the previous point's id with three elements where the id has four (`003:151`), which would leave `gap_prev_s` and `step_m` empty on every point. That matches the gap recorded in the reports design ("`derived.step_m` on `track_point` is empty on all 39,974 fixes").

**Choices that are the adviser's or Claude's, for the owner to accept or change:** person kept out of ids; a device record only when the source names one; one `trip` table; tracks re-keyed on first point; optional track on points; the paging cursor; the name `geo`; the step order.

## The position table (owner, 2026-11-13 03:59-04:00)

Owner: "should we have a table that's not only path points, but all of the points, in time order, regardless of whether it was a visit or an activity or a path point ... every single point in time order?" "You would need to split the activities." "Visits will always be the same, but you would have the same point at two different times." "So that's the flat table."

One derived table, `position`: every moment a record puts the person at a coordinate, one row each, in time order.

| Source record | Rows | Time | Coordinate |
|---|---|---|---|
| Path point | 1 | the point's time | the point |
| Visit | 2: arrived, left | start, end | the visit's spot, the same on both rows |
| Activity | 2: started, ended | start, end | start pair, end pair |
| Bare point from another source | 1 | its time | the point |

- Each row carries its export, its person, its kind, and a link to the record it came from; both rows of a split visit or activity link to the same record.
- For her export: 39,974 + 2 x 7,236 + 2 x 6,375 = 67,196 rows (built 2026-11-13: 67,196).
- Built from the records and rebuildable at any time; the visits, activities, paths and their verbatim JSON are not changed or replaced.
- Trip memories have no coordinate and are not in it; they stay in the record list.
- Id `[export, time, kind, source segment, seq]`, so it is read by id range per export and paged by cursor.
- It is the time-order flat view, the "near this address across every record type" read, and the same-place-same-time comparison between people or devices.
- The second flat view, export order, is a read of the original records in the file's own order with each path followed by its points. Same screen, one switch.
- Built after the reads are scoped (step A), with a count check: rows = points + 2 x visits + 2 x activities, per export.

## Steps

### A. Make `geo2` hold more than one export (before anything else)

_Reads done 2026-11-13 (Claude Code · Opus): `db/graph/023_scope.surql` adds `fn::scope({export | person | format, from, to})` → `{exports, people, f, t}`; every read in `004`-`022` now takes its exports from it. Only the changed `DEFINE FUNCTION` statements were applied to `analysis/geo2` (78 statements, no table, field, index or record touched; `INFO FOR DB` differs only in those functions and the `$subject` comment). Builders are not done: they still use `$subject` and `fn::export_sha()` and move to step B._

- [x] One convention: every read takes its scope from `fn::scope`. Records keyed `[export sha, ...]` are scoped by the sha in their id (one id range per export, or `record::id(id)[0] INSIDE`); homes (`lived_at`) by the people who recorded the exports (`person ->recorded-> export`). No read uses `$subject`, `fn::export_sha()` or `FROM ONLY export LIMIT 1`. Nothing given = every export; several exports are read export by export (oldest loaded first) and joined.
- [x] Proved on 26 reads across 004, 005, 006, 009, 012, 014, 015, 018-022, plus four `fn::geo_*` wrappers: with `export: 'fff…f'` each returns empty or zero; with her sha each returns exactly what it returns with no export.
- [x] Reports and analyses pass the picked export: `report_work` sends `export` with each section's options, `POST /api/geo/analyses*` accept `export` (or `source`), checked as a sha256; `gaps`, `rhythm` and `timeline` get the options object as a trailing argument. The `fn::geo_*` routes still read the old `geo` database (step C).
- [x] Check: all 87 baseline reads (May 2024 and whole record) give the same result as before, except `geo_window_activities` and `geo_events`, which failed before on 4.0.1 (`type::range()` takes one argument) and now return data; 36 further reads captured before and after are the same too.
- [x] Builders scoped (step B of the structure work below): every `fn::build_*` and `fn::home_on` takes the export; `$subject` and `fn::export_sha()` are removed.
- [ ] Not scoped by design, shared by everyone: `fn::accuracy` and `fn::accuracy_spots` (spots, provider answers, checks; `labels.spot_visits` counts every person's visits), `fn::address_search`, `fn::exports`, `fn::method_rules`, report storage.

### Structure work after step A (owner 04:05 "Go ahead with the adviser's design", 06:43 "Keep going")

_Claude Code · Opus · 2026-11-13. These are the adviser's order (2)-(5) plus the position table, lettered B-F in the brief that ordered them; they are not the B-E below. Each step: only the changed DEFINE statements applied to `analysis/geo2` (apply and rollback files under `/root/geo2/structure/` on ovh-files), her export rebuilt where the step changes a builder, then the 87 baseline reads compared with the step before (`baseline.sh`, `cmp87.py`; record ids rewritten through a crosswalk where a step re-keys them)._

- [x] **B. Builders per export.** Every builder takes the export sha (`fn::build_visited`, `build_local_times`, `build_trips`, `build_tracks`, `build_track_points`, `build_track_steps_range`, `build_step_modes`, `build_followed_by`, `build_trips_to`, `build_location_labels`, `build_all`; new `fn::build_spot_tags`), derives the person from it (`fn::export_people`, 023) and rebuilds only that export's rows by id range. listed_as, grouped_as and trips_to are now one row per export, ids `[export sha, ...]`, with `export` and `person` fields; the spot label cache keeps `visits_by_person` beside the all-people `spot_visits` the Accuracy screen shows. `visits_by_month` groups by export and `fn::monthly` sums it over the exports in scope. `$subject` and `fn::export_sha()` removed. Proof: every builder run for her export; every derived value and aggregate edge identical to before (fingerprint of 15 tables, 108,871 rows: 0 changed, 0 missing, 0 added; listed_as 760, grouped_as 755, trips_to 2,659, followed_by 6,583, track_step 33,429); `visits_by_month` equals a direct GROUP BY (232 rows). 87 reads: all 87 identical to the step-A capture; whole-record times 0.65-0.81x (coverage 20.4 s, rare transitions 23.0 s, unusual days 12.2 s, daily measures 12.2 s, trips 15.5 s, slow legs 20.1 s). Rebuild time for her export: 63 min, mostly `fn::build_tracks` (its first and last fix lookup scans `track_point` per track).
- [x] **B2. Previous fix per point.** Confirmed: `fn::build_track_points` built the previous fix's id as `[sha, time, segment - 1]` (three parts, the fix's own time), so it never named a real fix; `derived.step_m` was on 0 of 39,974 points. A fix's id holds its own time, so no id arithmetic reaches the previous one: the new `fn::build_track_point_prev` reads each track's fixes in seq order and pairs them (as `fn::build_track_steps` does). Rebuilt for her export in 30 s: 33,429 points now have `prev`, `gap_prev_s` and `step_m` (= 39,974 points - 6,545 first points); every `prev` is in the same track, and all 33,429 equal the stored step's earlier fix and metres. 87 reads: 86 identical; `geo_window_points` (May 2024) differs only by `gap_prev_hm` and `step_mi` now filled on 1,418 of its 1,592 rows (the other 174 are first points of their path). Whole-record times 0.91-1.05x of step B.
- [x] **Export before records change.** `analysis/geo2` exported over HTTP after B2 (14:07 UTC): 106,555,253 bytes, sha256 `f03ca6e4e3c991db16caf196cf8c7e4ac8b546b5511e38f6e0b0deb56c8faafe` (sha1 `2762417dc1a08673e548a72f5a198cb6728f4515`), 32 tables with data. Copied to `b2native-full:salem-data/cleanup-archive/ovh-files-20261113/geo2/geo2-before-structure.surql` (the server's B2 remote is named `b2native-full`, not `b2`; GPS session agreed); B2's sha1 matches and `rclone check` found 0 differences; the server copy was then removed.
- [x] **C. Track ids on the first fix.** Every track re-keyed `track:[export sha, first fix, segment]` (first fix = lowest seq, which is also the earliest time on all 6,545 tracks; 6,545 distinct new ids); 6,398 moved, 147 already had their first fix at the block start. Same content (export, segment, start, end, line, point_count, raw, derived); `track_point.track` and `track_step.track` repointed; no flag or edge pointed at a track. `track.start`/`end` (Google's block) kept for provenance and taken out of every filter: `fn::build_track_steps`, `fn::build_track_point_prev` and `fn::noise_path` read a path's fixes from its first to its last fix, `fn::noise_points` reaches back by the longest path (first to last fix), and `tracks_between` and `events_between` select tracks by first fix through the id. Re-key took 57 s. Counts before and after, per Eastern year: tracks 44/222/1,408/260/990/1,184/1,337/1,100 (2017-2024, total 6,545), points 39,974, steps 33,429, visits 7,236, trip memories 4, all unchanged; 0 dangling references; every track, point and step identical through the old-to-new id crosswalk (`crosswalk_C.json`), and identical again after rebuilding steps, point gaps and step modes with the new builders. 87 reads through the crosswalk: 86 identical. No track sits on a May 2024 window edge, so `geo_window_paths` and `geo_events` are unchanged. The one difference is `noise-points` (whole record): 1 fix moved from `stay_jitter_edge` to kept (noise 17,967 -> 17,966). It is the first fix of path 13428 (2023-03-10 16:45 Eastern; Google's block began 15:00). Its "previous visit" was the visit of 2023-03-04 20:00 Eastern, 5.9 days earlier, which only the old window reached (it started the look-back at the block start). The new window starts at the first fix and finds no previous visit. Saved reports keep the old track id text in their stored results. Whole-record times 0.95-1.16x of B2.
- [x] **D. One `trip` relation.** `person ->trip-> location` (002) replaces `driving_to`, `walking_to`, `cycling_to` and `travelled_to`. The 6,375 edges were copied with the same id arrays (only the table name changed) and the same fields, `raw` and `derived`. Counts by mode before (old table) and after (`trip.mode`): IN_PASSENGER_VEHICLE 6,218 (driving_to), WALKING 111 (walking_to), CYCLING 8 (cycling_to), UNKNOWN_ACTIVITY_TYPE 38 (travelled_to); total 6,375. References repointed: `track_step.trip` (17,998 links to 4,727 trips, the same before and after), the three owner flags (re-keyed `review_flag:['owner_flag', trip:[...]]` with the same content, `fn::owner_flags` reads all three with kind `trip` and the Radar estimate), and their `flagged` edges (recreated from the trip, new random edge ids). `flagged` now runs FROM visited | trip | track; 013 names `trip:[...]`. Every read and builder switched; `fn::mode_class` (WALKING foot, CYCLING bike, anything else car) replaces the table-to-mode mapping in 010, 011, 012 and 016, and `fn::mode_rank` keeps the old table order where a read keeps the first of several matches (step modes, trip lists). `movement` and `semantic` are open text: a value her export does not hold (IN_BUS, FLYING, a new semanticType) loads and is shown as written in every `type` column; the speed detectors class an unknown activity type as car, as the unknown type always was. 4.0.1 needed `MIGRATE EXISTING ROWS ... USING $value FALLBACK <constant>` to retype `visited.semantic`, `trip.mode` and `track_step.trip`, and the `visits_by_month` view had to be removed and defined again around the `semantic` change. Counts by value were checked before and after each: no fallback was used, visits by semantic are unchanged (HOME 1,118, INFERRED_HOME 1,057, INFERRED_WORK 217, SEARCHED_ADDRESS 190, UNKNOWN 4,580, WORK 74), and `visits_by_month` is identical (232 rows). Proof: fingerprint of the old tables against `trip` and of every other derived table identical (6,375 trips, 33,429 steps, 3 flags, 3 flagged edges, 108,871 other rows), again after re-running `fn::build_trips`, `fn::build_step_modes` and `fn::build_location_labels` and after narrowing `track_step.trip`. 87 reads: 87 identical to step C with the old trip ids written as `trip:` ids (before the old tables were removed, and again after; whole-record times 0.78-0.90x of step C). The four tables were then removed (their rows remain in the fingerprint and in the B2 export taken before C). `ops/build_graph.py` writes `trip`.
- [x] **E. Other sources.** `export` carries `format` (hers: `google_timeline_semantic_segments`, unchanged), `person` (a record link; hers set to `person:katrina_kinzel`) and an optional `device` (a string, only when the source names one; hers has none). The `recorded` edge stays and says the same; `fn::export_people` reads both the field and the edge, and `fn::scope` resolves people through it. `track_point.track` is optional (NONE for a bare point from a source without paths), and `track_point` gains optional `accuracy_m` and `raw` (the verbatim row of a bare point). No data change for her beyond her export's `person`. Proof: `fn::scope` gives her export and person for no options, `{ person: 'katrina_kinzel' }` and `{ format: ... }`, and nothing for a made-up export; 0 of 39,974 points have a NONE track, an accuracy or a raw row; fingerprint of every table identical. A bare point (made-up export id, no track, accuracy 12.5 m, its raw row) was created, read back whole, deleted, and the count went back to 0. 87 reads: 87 identical to step D, whole-record times 0.74-0.88x. `ops/build_graph.py` writes `person` on the export. Also from the Codex review of A-D: `GET /api/geo/flags` takes an optional `source`/`export` and passes it to `fn::owner_flags` (3 flags for her export, 0 for a made-up one, 3 with none, as before).
- [x] **F. The position table** (`db/graph/024_positions.surql`, the section below). `position` rows have id `[export sha, time, kind, segment, seq]` and fields export, person, kind (`point`, `arrived`, `left`, `started`, `ended`), time, point, source (the track_point, visit or trip), segment and seq. `fn::build_positions(export)` deletes and rebuilds an export's rows one year at a time (6 s for hers). `fn::positions($o)` takes the scope, from, to, limit (default 500, at most 5,000) and cursor. It reads one id range per export from just after the cursor, a page plus one row each, and merges by (time, kind, segment, seq, export). It returns `{ rows, next_cursor, total_in_window }`; each row has Eastern and UTC time, kind, lat, lng and "lat, lng" text, the spot's address and place name (its location label, else for a path point its Radar answer), a Maps link, source, segment, seq, export and person. Proof for her export: 67,196 rows = 39,974 points + 2 x 7,236 visits (6,584 top level and 652 nested, both included) + 2 x 6,375 trips. The brief's 67,198 is an arithmetic slip: 39,974 + 14,472 + 12,750 = 67,196. By kind: point 39,974; arrived 7,236; left 7,236; started 6,375; ended 6,375. No visit or trip lacks a coordinate, so none was skipped. May 2024 (Eastern month): 2,440 rows in 5 pages of 500. Page 1 starts with the departure (01:24 Eastern on 1 May) from a visit that began on 30 April; the last page ends with the trip that ended at 22:43 on 31 May. Each page took 0.36-0.44 s. Walking every page (May at 500; the whole record at 5,000, 14 pages) returned exactly `total_in_window` rows, 0 duplicates, in order, equal to the table's own rows (0 missing, 0 extra). A made-up export returns no rows and a total of 0. A 500-row page from the middle of the record (cursor at the 33,600th row, 2022-03-15) took 0.25-0.35 s three times. 87 reads: 87 identical to step E (nothing reads the new table yet), whole-record times 0.89-1.08x. API: `GET /api/geo/sources/{sha}/positions?from&to&cursor&limit` calls `fn::positions` on the graph database; `next` is the next cursor as one URL-safe token, decoded and checked (400 otherwise). A report run for an export the graph database does not hold answers 404 and saves nothing. Both are checked statically (ruff, a cursor round trip) and through `fn::positions` directly; the routes are not deployed.

### B. Bring across what only `geo` has
- [ ] Activities with no end location: stored so they are counted and listed (6,379 of 6,379).
- [ ] Radar's raw responses (8,843) and Google place records, linked as now.
- [ ] Whatever the old reads use that the graph lacks: the events list with gaps and record codes, location statistics, noise and twin marks, path-to-activity alignment, review findings. Each is listed in the inventory below with its source.
- [ ] Path verbatim JSON, once the file is on the server.

### C. Move the page's reads to `geo2`, one route at a time
- [ ] For each route: same response shape; run old and new for May 2024 and the whole record; differences explained or fixed; then switch.
- [ ] Server paging on the table routes (page size and total in the response).

### D. Direct load, documented (the runbook below)
- [ ] One command per stage from an export file to a checked graph, with no hop through `geo`.
- [ ] Run it for Matt's 55 MB export after A is proven.

### E. Retire `geo`
- [ ] Owner's yes; export to B2 with checksum; remove from the server; delete `db/surreal/` reads that nothing calls (git keeps them).

## Route inventory

`geo2` already carries same-named functions for most routes (written 2026-11-10/11 for this cutover). "Exists" means the function is defined in `db/graph/`; none has been compared with the old one yet.

| Route's function | In `geo2` | Notes |
|---|---|---|
| `fn::geo_sources`, `geo_summary`, `geo_homes`, `geo_location_choices` | Exists (`004`) | |
| `fn::geo_window_visits / activities / paths / points` | Exists (`004`) | Needs paging |
| `fn::geo_query` | Exists (`005`) | The scope bar's main read |
| `fn::geo_events` | Exists (`005`) | Check gaps and record codes match |
| `fn::geo_trips`, `geo_trip_legs` | Exists (`005`) | |
| `fn::geo_overnights`, `geo_late_night`, `geo_monthly`, `geo_hour_grid`, `geo_unique_cells` | Exists (`005`, `009`) | Night labels now built for all years |
| `fn::geo_gaps` | Exists (`006`) | |
| `fn::geo_location_stats` | Missing | "All visited locations" table |
| `fn::geo_noise_summary`, `geo_twins` | Missing by that name | `fn::noise_points`, `fn::dd_twins` exist (`015`) |
| `fn::geo_review_open`, `geo_dd_summary` | Missing | Review table; second-device summary |
| `fn::geo_visits_where`, `geo_sequences` | Missing | Named reads behind the Tables tab |
| `fn::geo_build_*`, `geo_apply_*` | Not ported | Writers in the old database; replaced by the graph builders |

## Load runbook (to be completed in step D; this is the required shape)

Each stage ends with a count that must match the stage before it. A stage that does not match stops the load.

1. **File.** Record name, size and sha256. If several files are the same export, load only the best one (owner, 2026-11-05).
2. **Explode** (`ops/explode_timeline_duckdb.py`): segments and points counted from the file. Her file: 20,160 segments, 39,974 points.
3. **Export and person records**: one `export` (sha256, file name, format, first and last time, counts) and its `person`, linked by `recorded`.
4. **Records**: visits, trips (all activities), tracks, points, each keeping the segment's verbatim JSON. Check: visits + activities + paths = segments; points = points.
5. **Locations, addresses, places**: from the coordinates; geocoding calls are counted and signed off before any is made.
6. **Builders, over the whole record, each followed by its check**: home in effect, night labels, local times, followed-by, trips-to, track times from points, track steps, noise and twins. Check for each: rows with the value = rows that should have it, by year.
7. **Read-back**: the summary counts on the page equal step 2's counts.

Nothing in steps 3–7 runs on the desktop; long steps run detached on ovh-files.
