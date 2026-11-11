---
name: vestigia-geo-data
description: Query and analyse the Vestigia geo database (SurrealDB 4, namespace analysis, database geo) that holds Katrina Kinzel's Google Timeline export for Salem v. Kinzel. Use for any question about visits, activities, paths, GPS points, overnights and other night labels, home and away, data gaps, GPS noise, two-phone signals (twins, flips), visited-location statistics, or when writing SurrealQL, a report or a chart over this data. Covers the entity definitions, label rules, adjustable settings, stored functions, standard filters and the mistakes to avoid.
---

# Vestigia geo data

> _Byline: Claude Code · Fable 5.2 · 2026-11-10. Built with the data-context-extractor skill from the live schema and the
> owner's rulings of 2026-11-09/10. The database is the authority; regenerate `references/*.md` after schema changes._

## What this is

One Google Timeline export, loaded unchanged and then enriched. Subject: **Katrina Kinzel**. Range: 2017-09-20 to
2024-08-05. Source id (SHA-256 of the export): `6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374`.
The export mixes fixes from **two phones**; separating them is open work (see Gotchas).

It is **context, not evidence**. Nothing here has been promoted to evidence, and every derived label is a draft rule
with adjustable settings. Use full names; never redact.

## Connecting

- SurrealDB 4.0.1, container `surreal-analysis` on ovh-files. HTTP: `http://100.91.190.107:8479/sql` with headers
  `surreal-ns: analysis`, `surreal-db: geo` (tailnet only). Login: user `vestigia_geo`, in `~/.secrets/vestigia-surreal.env`
  (parse it with a regex; never `source` it, never print it).
- Read-only API for applications: `https://workbench.tilapia-skilift.ts.net/api/geo/...` (routes in
  `modules/Probata/probata/server/geo/__init__.py`).
- **Nothing runs on the owner's desktop.** Run queries over SSH on ovh-files; long jobs detached with a pid file.
- Schema source files: `modules/vestigia-geodata_processor/vestigia/db/surreal/0001…0017_*.surql`.

## The one table to start with

`geo_event`: every visit, activity, path and data gap, flat, in time order. Its record id is a readable code,
`YYYYMMDD_HHMM_<kind>` in Eastern time (`V` visit, `V1` nested visit, `A` activity, `P` path, `G` gap), so
`ORDER BY id` is time order. A point's code is its path's code plus `.<seq>` (`20240414_0511_P.3`).

```surql
SELECT * FROM geo_event WHERE date_local = '2024-04-14' ORDER BY id;
```

In Surreal Studio use `geo_view_events_ordered` and `geo_view_visits_ordered`: SurrealDB always shows columns
alphabetically, so these views number their columns (`00_code`, `01_kind`, `02_date`, …) to give a logical order.

## Entities (details in `references/entities.md`)

| Entity | Raw table | Derived table | What it is |
|---|---|---|---|
| Source | `geo_source` | | One export file; every row carries `source` |
| Visit | `geo_visit` | `geo_visit_d` | A stay at a place, as Google supplied it. `level0 = true` is a top-level visit; others are nested inside one |
| Activity | `geo_activity` | `geo_activity_d` | Movement between two places. Google gives only the start and end, not a route |
| Path | `geo_path` | `geo_path_d` | One array of GPS fixes |
| Point | `geo_point` | `geo_point_d` | One GPS fix (minute resolution) |
| Gap | | `geo_gap` | An hour or more with no recorded data between two events |
| Place stats | | `geo_location_stats` | One row per visited location with counts and times |
| Leg | | `geo_leg` | Graph link visit -> next visit (6,583), with seconds between and straight-line miles |
| Trip | | `geo_trip` | Graph link place -> place (2,429 edges): a cache of `fn::geo_trips` over the whole record |
| Home base | `geo_home_base` | | Her home address for a date range (owner-supplied) |

Raw tables are never edited. Derived (`*_d`) rows share the raw row's id: `type::record('geo_visit_d', record::id($visit))`.

## Labels and how they are decided (details in `references/metrics.md`)

| Label | Rule | Count (2026-11-10) |
|---|---|---|
| `overnight` | **Away from the home base**, and there at 03:00 or 4 h+ inside 23:00–06:00 | 303 (158 with a known home, 145 home unknown) |
| `overnight_home` | The same rule at the home base | 1,076 |
| `late_night` | 20 min+ inside 00:00–04:00 | 1,445 |
| `night_event` | Any part inside 22:00–07:00, or crosses midnight | 2,141 |
| `late_start` | The stay starts 23:00–04:59 | 466 |
| `at_home` | Within the same-place radius (150 m) of the home base on file that day | 1,814 visits |
| `home_unknown` | No home base on file that day; `home` and `at_home` are NONE | 1,021 visits |
| `noise` | GPS fix within the radius of the place she is staying at, or an exact copy | 17,970 of 39,974 points |
| `twin_of` | Two fixes in the same minute, 0–20 m apart (both phones on her) | 84 |
| `flip` | A fix that jumps away and back at impossible speed (the other phone) | 2 |

Overlap rules measure how much of the stay falls in the window, so a stay that starts before or ends after the window
still counts. Only `late_start` looks at the start time alone.

## Standard filters (always apply unless the question says otherwise)

- **Top-level visits only:** `level0 = true`. Nested visits double-count time.
- **One source:** `source = type::record('geo_source', '<sha>')`.
- **Noise:** hide with `noise != true` on `geo_point_d`, or call `fn::geo_noise_points(src, from, to, radius_m)` to
  decide by another radius. **Never treat twins or flips as noise.** Points more than 500 m from their visit are
  two-phone candidates and are never hidden.
- **Home unknown:** when counting overnights away, say whether `home_unknown = true` rows are included (145 of 303).
- **Times:** every `*_et`, `*_local` and `date_local` value is Eastern. Raw `*_utc` fields are UTC. `date_local` is text
  `YYYY-MM-DD`.

## Ask with functions, not hand-written joins (full list in `references/functions.md`)

```surql
LET $src = type::record('geo_source', '6df477c7f0eb951c6b9b6ddd3668d0dfca08aada8c6aed2adcdcbfbb6a5c7374');

-- Visits in a scope, with totals, per-bucket series and top places (the Workbench's scope bar)
RETURN fn::geo_query($src, { from: d'2024-04-01T04:00:00Z', to: d'2024-05-01T04:00:00Z', home: 'exclude', overnight_only: true });

-- THE shared definition: visits with all five night labels computed live from any rules; nothing is written.
-- where: any | away (includes home-unknown days) | away_known | home | unknown;  label: keep one label only
RETURN fn::geo_visits_where($src, { rules: { present_hour: -1, overnight_from: 22, overnight_to: 7, overnight_min_h: 5 }, where: 'away', label: 'overnight' });
RETURN fn::geo_rules(NONE);   -- the saved rules as one object

-- Noise decided by a radius you pass (metres); nothing is written
RETURN fn::geo_noise_points($src, d'2024-04-01T04:00:00Z', d'2024-05-01T04:00:00Z', 100);

-- Data gaps: all | moved | same | after_night_moved | after_night_same
RETURN fn::geo_gaps($src, 'after_night_moved', 200);

-- The trip graph: place -> place edges in any dates; share_pct = share of departures from the start place (low = unusual)
RETURN fn::geo_trips($src, { from: d'2024-04-01T04:00:00Z', to: d'2024-05-01T04:00:00Z', min_trips: 2 });
-- One place: where she goes next (next) and where she comes from (previous)
RETURN fn::geo_follows($src, 'place:ChIJ...', { min_trips: 5 });
-- Runs of 2-5 consecutive places and how often each happened (through = a loc_key the run must include)
RETURN fn::geo_sequences($src, { length: 3, through: 'place:ChIJ...' });
-- Graph traversal between places (whole record): one hop, two hops
SELECT ->geo_trip->geo_location_stats.address FROM geo_location_stats:['<sha>', 'place:ChIJ...'];

-- Everything in a window, flat and in order
RETURN fn::geo_events($src, d'2024-04-14T04:00:00Z', d'2024-04-15T04:00:00Z', 500);
```

Scope dates are UTC instants: an Eastern day starts at 04:00Z in summer and 05:00Z in winter.

## After changing a setting (`references/parameters.md`)

| You changed | Then run |
|---|---|
| A night window or threshold | `fn::geo_apply_night_rules($src)`, then `fn::geo_build_gaps`, `fn::geo_build_location_stats`, `fn::geo_build_events` (by year) |
| `noise_stay_radius_m` (also decides `at_home`) | `ops/detect_noise.sh` (month by month, about 6 minutes), then `fn::geo_apply_home($src)` and the night chain above |
| A home base row | `fn::geo_apply_home($src)`, then the night chain |
| A gap threshold | `fn::geo_build_gaps($src)`, then `fn::geo_build_events` |
| Visits or their `loc_key` | `fn::geo_build_legs($src)`, then `fn::geo_build_trips($src)` (about 5 seconds) |

For a one-off look at a different radius or overnight rule, call the `_where` / `_points` functions above instead: they
read only.

## Gotchas (each one cost time)

- **SurrealDB 4 stalls on long loops.** One transaction with a `FOR` loop doing thousands of `UPDATE`/`CREATE` runs for
  30–60 minutes or times out. Use set-based statements, or run a function per month or per year.
- **`array::windows`, `array::range`, `array::concat`, `string::join` cap their result** (`SURREAL_GENERATION_ALLOCATION_LIMIT`; this server runs 24 = 16 MiB, the default is 1 MiB). Indexing an array inside a closure over thousands of rows (`$v[$i]`) timed out at 300 s; pair rows with `array::windows` in a one-off build and keep reads as grouped SELECTs.
- **A trip's time between is not travel time.** `between_s` runs from leaving one visit to arriving at the next and includes any data gap; use the median, or pass `max_hours`.
- **Killing the client does not stop the server.** Make jobs idempotent and track them with pid files.
- **`math::min` / `math::max` on datetimes or strings return Infinity.** Sort and take the first or last.
- **A field's type cannot be narrowed on a table with rows** without `MIGRATE EXISTING ROWS AS <name> USING <expr> FALLBACK <value>`,
  and not while a view or index reads the field. `date_local` still accepts `string | date` for that reason; its values are text.
- **Do not define one function in two files.** Re-applying the older file silently replaces the newer definition.
- **Views are stored copies** rewritten on every change to their table. The six night-label filter views were removed on 2026-11-10; use `fn::geo_visits_where` or the indexed cached columns (`WHERE source = $src AND overnight = true`).
- **One definition, many callers.** The label rules live in `fn::geo_labels` (pure) with `fn::geo_rules` (settings object). The label columns on `geo_visit_d` are a cache of it at the saved settings. Add new questions as parameterised read functions, never as a new table or view per screen or report.
- **Home matching uses 150 m on purpose** (owner). At 200 m, 369 visits to 7359 Joubran Dr (a theatre 173 m from the
  7416 Roger Thomas Dr home) and neighbouring shops were counted as "at home".
- **Home bases have gaps** (2017-09-20 to 2018-08-17, 2020-03-16 to 2020-09-30, 2023-03-28 to 2023-03-31, 2024-02-19 to
  2024-07-06). Rows in those periods are flagged `home_unknown`, never assumed.
- **Two phones in one file.** They do not write separate tracks. Together: twin fixes a few metres apart and visits with
  near-identical start and end. Apart (one phone left with the daughter): concurrent visits far apart, flips, points far
  from the visit in progress. `fn::geo_dd_*` are DRAFT tests, not findings. The track split is not built.
- **`<string>` of a float gives `43.01f`.** Use `fn::geo_num_text`.
- **The HTTP `/sql` body has a size limit.** Send inserts in batches of 100 rows.

## Reference files

- `references/entities.md`: entity definitions, ids and how records link
- `references/metrics.md`: every label and count, its exact rule, source and caveats
- `references/tables.md`: every table and view with its role (generated)
- `references/functions.md`: every stored function with its signature (generated)
- `references/parameters.md`: every adjustable setting with its current value (generated)
- `regenerate_references.py`: rebuilds the three generated files from `ops/dump_geo_schema.sh` output

## Not yet known (ask the owner; do not guess)

- Where home was during the four home-base gaps, and whether an Otisville address (7259 or 7365 Wilson Rd) was a second home.
- The anchor places that tell the two phones apart (the daughter's places; places that are only Katrina Kinzel's).
- Whether 7141 N Dort Hwy (7 overnights away) is the same building as the 7127 N Dort Hwy home.
