# Handoff — Vestigia geo: analysis and reports on SurrealDB `analysis/geo2`

> _Byline: Claude Code · Opus 5.5 · 2026-11-11 ~15:05 EST. Written for a context compaction. Durable facts live in the
> linked files and `modules/Consignatio/docs/LOG.md`; this summarises and points._

## 1. Objective
Build the analysis and reporting layer for Katrina Kinzel's Google Timeline export (Salem v. Kinzel) on the SurrealDB
graph `analysis/geo2`, shown in the Workbench Geo Data page. The current slice is **hidden stops**: GPS steps,
visit-to-visit legs and whole trips that took more than 125% or 150% of the expected time. After that, the rest of
`modules/vestigia-geodata_processor/vestigia/docs/design/2026-11-11-reports-and-analysis.md` (phases 1–5).

Done means:
- the reads are live on geo2 and checked on real data;
- the API and Workbench views are deployed from `main`;
- the work is committed and logged.

## 2. Owner requirements in force (2026-11-11)
- **Point to point: full resolution.** Owner 14:19: "Point-to-point calculations need to use full resolution. And if we
  end up using snap to road APIs that will also require full resolution."
- **Haversine for point to point (no API calls); Radar for paths and activities** (14:18).
- **The ratio is the detector** (14:16): flag durations "125 or 150% greater" than expected. "A set 20 minutes might be a
  nice flag, but that's not gonna help detect anomalies." The 200 m / 30 min stay rule is a secondary marker only.
- **Snap to road needs another service**: Radar route match is not in Radar's free test plan (14:20).
- **The 5,885 Radar routing calls are approved** ("yes approve", 14:20), on the test key.
- **Quarterly chunks** for whole-record step reads (14:37).
- **Report options are tick-boxes at run time** (14:09).
- **Reports include data-quality reporting** ("not just user variance, but data quality reporting also"), court
  preparation and presentation.
- **Every scope edit waits for Apply; only the ◀ ▶ arrows apply at once** (12:38). No relative date presets.
- **Standing rules:**
  - Look up SurrealDB and Radar docs before claiming, and validate every `.surql` with `surreal validate` (4.0.1).
  - Count calls before any API call.
  - Explicit-path commits to `main`, then deploy Platform API `rz41wqhpjfh1rj796ixvjhfs`.
  - Nothing runs on the desktop; jobs run on ovh-files.
  - Never print secrets.
  - End each turn with a list of what I added unasked.
- **Owner remark, 14:51**, on the May 2024 findings: "2024 was when she was up to the most bullshit. So that tracks."

## 3. State

### Done and verified live today
- **geo2 graph:** visits, 4 trip modes, 6,545 tracks, 39,974 fixes, `followed_by` (6,583, stable ids), `trips_to`
  (2,659), label cache.
- **Review fixes (`009`):** `$subject`, stored `derived.local_*`, the `visits_by_month` view, `fn::monthly` with all 84
  months, the radius via the spatial index.
- **Patterns** (`006`) and its tab.
- **Accuracy** (`007`): screen and API. At 30 m: Radar 55.6% within, Google 85.2% within, 159 disagreements.
- **Address search** (`008`).
- **Radius on every data point:** points 51 of 1,705, paths 34 of 260, activities 2 of 247 (Jan–Mar 2020, 0.5 mi).
- **Scope bar:** Apply, stepper, Chart by follows the period, empty periods filled.
- **Hints, map counts, and the reload once on `vite:preloadError`.**
- **Reports design doc** (pushed).
- **Radar routing:** `010_routing.surql` and `ops/radar_route.py`; 5 test calls read back.
- **Devbox cleaned.**

### In progress
- **Radar routing run** on ovh-files: `/root/geo2/run_route.sh go`, log `/root/geo2/route_run.log`. Last seen
  1,250 of 5,880 answered, 0 failed, at about 14:36. Completion NOT VERIFIED.

### Written, not committed, not run over the whole record
- **`vestigia/db/graph/011_hidden_stops.surql`:**
  - `fn::trip_spans`, `fn::gps_steps_year`, `fn::gps_steps` (quarter loop: local file only, validated, NOT applied);
  - `fn::slow_steps` (ratio 1.5, 100 m jitter floor, her own median speed per mode);
  - `fn::slow_legs` (visit to visit, 200 m floor).
- **Tested on May 2024 with the first version:** 434 of 1,236 judged steps over 150%. Worst two:
  - 2024-05-07 16:12–17:10 ET, 189 m in 58 min, ratio 22.6;
  - 2024-05-28 14:46–15:39 ET, 1,455 m by car in 53 min, ratio 22.1.
- **Whole record:**
  - first version failed: `array::windows ... Output must not exceed 16777216 bytes`;
  - year-chunk version: the curl **timed out after 900 s** with no answer, so it is too slow as written.

### Answered today
- **`ops/load_geo_enrichment.py`** (deleted in the working tree by someone else; not committed). It is the only loader
  from the original files (Google place cache, Radar `locations.db`, home bases). geo2 copies those from old `geo`, so it
  is still needed: recommend restore. **Waiting for the owner's yes** to run
  `git restore modules/vestigia-geodata_processor/vestigia/ops/load_geo_enrichment.py`.
  The owner said "The geo-agent is checking on that file", then "you are the Geo agent, continue".

### Waiting on the owner
- Reports storage location. Default: `report_run` in SurrealDB, files in B2 `propria-vault/reports/geo/<date>/`.
- Snap-to-road service. Options in the design doc; Valhalla self-hosted is the default proposal, and it is a new server
  service.
- Rest of Geo Data cutover to geo2 (`PROPRIA_GEO_SURREAL_DATABASE=geo2`).
- Old `geo` export and drop.

## 4. SurrealDB specialist consult (owner: "test it tell me what you think")

**Asked:** stored steps vs quarter loops; whether the 16 MiB limit is configurable; nested-closure capture; defects in
`011`. It read the files only, fetched no docs and ran nothing, and said so.

**Useful and correct (adopt):**
- **Store the steps.** A `track_step` table, one row per consecutive pair, built per track (`ORDER BY seq`), holding
  `prev`, `cur`, `track`, `t0`, `t1`, `p0`, `p1`, `m`, `s`, `mps` and mode. Per-track windows cannot reach 16 MiB, and the
  whole-record read becomes a scan of stored rows instead of recomputing 40,000 haversines; the 900 s timeout supports
  this.
- **Quarter chunks drop the pair that crosses a quarter boundary**, a real defect of the quarter loop.
- **Medians taken per window** make the 1.5× test change with the dates. Keep the calibration over the whole record, or
  stored separately.
- **`$v_foot` has no fallback** when a window has no foot steps.
- **The date-from-string construction is fragile.**
- **Do not use `DEFINE EVENT` for the bulk load.** A view cannot produce steps, since it has no previous-row lag.

**Wrong or unverified:**
- **Nested-closure capture of `$trips`.** It said this was unconfirmed and risky, but the May 2024 live test gave a mode
  on 835 of 1,360 steps, so it works on 4.0.1 here.
- **The 16 MiB limit.** It does not know whether it is configurable. Treat it as fixed.
- **Interleaved segments.** The worry is plausible, but overlapping tracks are not shown to exist. Building per track
  removes it either way.

**Verdict:** a good structural reviewer. Its main recommendation (stored steps per track) is the right fix, and it
caught a real boundary bug. It does not check docs or test, so its 4.0.1 claims need verifying. Use it for design review,
not as a source of facts.

## 5. Key references
- **Repo:** `E:/AI_Workspace/Projects/Propria`, `main`. Today's commits include, among others:

  | Commit | Content |
  |---|---|
  | `5028516c9` | Accuracy |
  | `4e06e7836` | radius on all data |
  | `f7858d8bf` | review items |
  | `9935118ab` | counts and wrap |
  | `3fa5a4e92` | preloadError |
  | `1def45fc1` | LOG |
  | (several) | design-doc commits |
  | (one) | 010 routing commit |

- **Graph SQL:** `modules/vestigia-geodata_processor/vestigia/db/graph/001`–`011`. Ops: `vestigia/ops/radar_route.py`,
  `build_graph.py`, `radar_reverse.py`.
- **API:** `modules/Probata/probata/server/geo/__init__.py`.
  - Graph DB via `PROPRIA_GEO_GRAPH_DATABASE` (default `geo2`).
  - Routes: `/api/geo/accuracy*`, `/api/geo/patterns/*`, `/api/geo/address-search`.
- **Web:** `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/` and `src/main.tsx`.
- **ovh-files `100.91.190.107`:** SurrealDB at `:8479/sql` with headers `surreal-ns: analysis` and `surreal-db: geo2`.
  Root login from the `surreal-analysis*` container env (`SURREAL_USER` / `SURREAL_PASS`). Work dir `/root/geo2`;
  `/tmp` is full.
- **Radar key:** `RADAR_TEST_PUBLISHABLE` in `/root/.secrets/radar-test.env` on ovh-files.
- **Coolify:** `COOLIFY_API` and `COOLIFY_API_TOKEN` in `~/.secrets/coolify-ionos-api.env`.
- **Deployed page:** `https://workbench.tilapia-skilift.ts.net/workspace?view=geo` (params `g_tab`, `g_start`, `g_end`,
  `g_layers`, `g_near`).
- **Builder bug:** `track_point.derived.prev` holds a malformed 3-part id, so `derived.step_m` is empty on all fixes.

## 6. Do not repeat
- Whole-record `array::windows`: hits 16 MiB. Whole-record per-call recompute: timed out at 900 s. Store steps instead.
- `array::range(a, b)` is start to exclusive end.
- Use `time::min` / `time::max` for datetimes, not `math::min` / `math::max`.
- `math::fixed(x, 0)` is refused; use `math::round`.
- No nested aggregates.
- COMMENT strings with apostrophes must use double quotes.
- There is no `rand::shuffle`; use `array::shuffle`.
- The `TooltipProvider` crash: `Hint` now wraps its own provider.
- Bash heredocs with nested quotes break: write scripts with the Write tool.
- A "stopped" tool call can still finish in the background: check before redoing.

## 7. Resume here
1. **Build `track_step`** (stored, per track, `ORDER BY seq`, full resolution, haversine) as `012_track_steps.surql`,
   plus a builder run on ovh-files. Validate, apply, then check that the count equals fixes minus tracks (39,974 − 6,545
   for single-point-free tracks).
2. **Rewrite `fn::slow_steps` and `fn::slow_legs`** over `track_step`:
   - whole-record median speed per mode;
   - fallback when a mode has no steps;
   - mode by sorted join to the trips.
   Run at 125, 150, 200 and 300%.
3. **Check the Radar run** (`route_run.log`, `route_estimate` by status), then build trip-level hidden stops.
4. **Commit `011`/`012`, then the API route and the Workbench Hidden stops view**, then deploy, take a devbox screenshot
   and add a LOG.md entry.
5. **Restore `ops/load_geo_enrichment.py` only on the owner's yes.**

**Main constraint:** full-resolution haversine for point to point, Radar only for trips, the ratio as the detector.
**Main mistake to avoid:** recomputing steps for the whole record in one call.
