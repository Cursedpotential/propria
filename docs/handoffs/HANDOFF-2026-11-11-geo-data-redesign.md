# Handoff: Vestigia geo (geo2) detectors and the Geo Data page redesign going live (2026-11-11 ~23:50 EST)

> _Byline: Claude Code · Fable 5.2 · 2026-11-11. Saved from the session's compaction handoff, as pasted by Matt at 23:59._

Earlier durable handoff: `docs/HANDOFF-2026-11-11-vestigia-geo-reports.md` (commit `fa47d70df`), still valid for older owner rules. The day's facts are in `modules/Consignatio/docs/LOG.md` under "## 2026-11-11 — Geo Data…".

## 1. CURRENT OBJECTIVE

**Build and deploy the redesigned Workbench Geo Data page from mockup rev 3.**
- Latest owner instruction (23:47): "just push it live" and "We will make tweaks if I don't like it."
- Subject data: Katrina Kinzel's Google Timeline, Salem v. Kinzel 2025-53985-DC.

**Done means:**
- The redesign is built in `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/`, and lint and build pass.
- It is merged to `main` and pushed.
- Platform API Coolify app `rz41wqhpjfh1rj796ixvjhfs` is deployed.
- The live page `https://workbench.tilapia-skilift.ts.net/workspace?view=geo` has been checked in the browser.
- A `LOG.md` entry is written.

**After that:** build the report engine (reports design phases 1–5), so the Reports tab and the per-view Export can actually generate reports.

## 2. NON-NEGOTIABLE REQUIREMENTS

### Page rules (owner, 2026-11-11 21:54–23:48; newest wins)

**Map**
- Nothing loads on the map until he ticks layers and presses Draw map.
- The map opens on Genesee County, Michigan, with the home bases pinned. Owner, 23:26: "I liked that." This replaced the earlier "map blank".
- The map sits beside the detailed record list (owner, 23:21).

**Dates, filters and controls**
- Every edit to dates or filters waits for Apply. Only the ◀ ▶ arrows apply at once.
- Apply must give visible feedback: disabled when nothing changed, with a Reset.
- No relative date presets.
- Selecting Day / Week / Month / Year / All must be visible in plain sight (23:21).
- One control type per kind of choice: "Why is it a dropdown and a button?"

**Labels and type**
- No self-explaining badges or sentences. The owner called these labels "AI slop":
  - "Whole record · never changed by the scope"
  - "YOUR FLAGS"
  - "Shared by every view below…"
- Use plain professional labels: "Flagged", "All dates", "Filters not applied".
- Type and controls must be smaller. 23:21: "fonts… too fucking big". 23:46: "All of the selectors and everything just seem large". The builder was told: 26px controls, 12px control text, 13px body, 32px rows.

**Person**
- Do not hard-code her name. The person and timeline are selectable, because the owner will load his own data too (23:26).

**Export and Reports**
- A small Export on each view exports that view as a report, plus a dedicated in-depth Reports tab (23:14).
- The Reports tab carries the report catalogue researched earlier, from `vestigia/docs/design/2026-11-11-reports-and-analysis.md` (23:20).
- The Reports page must be streamlined and dense. The mockup's Reports layout was rejected at 23:48: "busy and sloppy and ugly".

**Court presentation**
- A switch adds court presentation features to reports. Origin: owner 14:09, "And preparing for court. Presentation.", and 23:26.
- 23:37: it "includes sources and API call dates, and the source file metadata".
- What the switch contains is my interpretation. The owner has not confirmed it.

**Coordinates**
- Shown as "lat, lng" in Google order, with the address and the business or place name, copyable.
- Database geometry stays [lng, lat].
- Saved in memory as `coordinates-lat-lng-for-owner.md`.

**No tool is retired silently**
- Every existing tab, chart and control must stay reachable. The mapping is in the notes file.

### Analysis rules (owner, earlier 2026-11-11)
- **Full resolution:** haversine for point to point, no API calls; Radar only for whole trips.
- **The ratio is the detector:** 125/150/200/300%.
- "The detection is correct. Don't change it" (the raw Radar trip detection).
- **The three May 2024 trips** are real, with unclassified stops, and are critical example days. The owner's instruction was to flag them and analyse their points later.
- **Never change her original records.** The owner was alarmed by the word "fixed". Only the derived `track_step` table may be rewritten.

### Standing rules
- **Docs and validation:** look up docs before making claims. Validate every `.surql` with `surreal validate` (CLI 4.0.1).
- **Where things run:** nothing runs on the desktop. Database work goes through ovh-files `/root/geo2` (`/tmp` there is full).
- **Git:**
  - Commit explicit paths only; never `git add -A`, stash or reset.
  - Pull with `git pull --no-rebase --no-edit`, then push.
  - Deploy from `main` only.
- **No stubs presented as working.** A real stub is marked and tracked in `modules/Consignatio/docs/URGENT-TODO.md`.
- **Names and secrets:** no redaction, use full names. Never print secrets.
- **Each turn** ends with a list of what I added unasked. Any new rule I record must be announced ("recorded as…").
- **Advisor:** the owner switched the session model to Fable 5.2 ("You are the Advisor model"). I do the review myself now. The owner still expects consults when he asks for them.
- **Commit trailer:** `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.

## 3. CURRENT STATE

### COMPLETED AND VERIFIED (live on geo2 unless stated)

**Graph SQL** (in `modules/vestigia-geodata_processor/vestigia/db/graph/`; all committed, pushed and applied)

| File | What it holds | Verified result |
|---|---|---|
| `003_helpers_and_build.surql` | `fn::latlng` and `fn::spot_text` ({latlng, address, place}) | Applied |
| `010_routing.surql` | `route_estimate` | 5,885 of 5,885 rows answered |
| `011_track_steps.surql` | `track_step`, with a `next` link | 33,429 steps = 39,974 fixes − 6,545 paths; 5,580 last steps; 0 broken links |
| `012_hidden_stops.surql` | `fn::step_speeds`, `slow_steps`, `slow_legs`, `slow_trips`, `slow_repeats`, `trip_chain`, `slow_trip_points` | Whole record at 150%: see counts below |
| `013_owner_flags.surql` | `rule:owner_flag` and 3 flags on the May 2024 trips, with `detail.verdict` | Re-runnable |
| `014_second_device.surql` | `fn::dd_window`, `dd_off_visit`, `dd_flip_flop`, `dd_aba_flip`, `dd_jump`, `dd_cross_path`, `dd_impossible_speed`, `second_device` | April–May 2024: see counts below |
| `015_noise_twins_flips.surql` | `fn::mph_ms`, `dd_twins`, `dd_flips`, `noise_path`, `noise_points` (read-only) | See counts below |

- **012, whole record at 150%:**
  - steps: 9,483 of 26,483
  - legs: 2,395 of 5,369
  - trips: 4,103 of 6,087
  - repeated routes: 731 of 2,415
  - in-trip pairs: 2,878 of 31,051
- **014, April–May 2024:** off-visit 240, stay-and-move 36, A-B-A 48, jump 4, two paths 2, impossible speed 6. Whole-record A-B-A: 793.
- **015:**
  - twins: 84 (whole record)
  - flips: 2 (whole record)
  - noise, April–May: 2,881 points, 965 noise, 6 twins, 1 flip, in 9–12 s
  - noise, whole record: 148 s
- **011 builder:** reads by id range. A `WHERE` on a parameter inside a function does not use an index.

**Platform API registry** (`modules/Probata/probata/server/geo/__init__.py`, deployed and tested live)
- `ANALYSES` holds 15 entries.
- Routes: `GET /api/geo/analyses`, `POST /api/geo/analyses/run`, `POST /api/geo/analyses/{name}`.

**surreal-orchestrator agent test**
- Done. I independently re-checked its numbers on the live database before committing.

**Design work**
- Mockup rev 3 and its notes are committed and pushed as `fff3ad1f2`:
  - `modules/vestigia-geodata_processor/vestigia/docs/design/2026-11-11-geo-data-redesign-mockup.html`
  - `…/2026-11-11-geo-data-redesign-notes.md`
- Rev 3 was rendered at 1900×1000 in the browser pane, and every view was checked.
- A later small CSS tweak (record time column `nowrap`, 92px) was also included.

**Other**
- Memory rule file written and indexed in `MEMORY.md`.
- `URGENT-TODO.md` item added for the Platform API startup hang on a FUSE mount (commit `427ee8d4d`).

**Recent commits on `main`:** `e45c85c77`, `4f848f224`, `30eb1bc8f`, `98f6fd0f4`, `365b09e94`, `427ee8d4d`, `ac6a4ce22`, `5cbb4e493`, `fff3ad1f2`.

### IN PROGRESS

**Background build agent `geo-redesign-build`** (agent id `a2b105381803fdfe9`, type Implementation, model opus)
- It is building the redesign in worktree `E:/AI_Workspace/Projects/Propria/_worktrees/geo-redesign`, on branch `geo-redesign` from `origin/main`.
- Its brief:
  - build items 1–10;
  - do not push or deploy;
  - a new `016_flags.surql` plus route `GET /api/geo/flags`;
  - leave out Saved views and Kepler;
  - Export offers only what works today;
  - Reports Generate is disabled, with the line "Report generation is not built yet" and an `URGENT-TODO.md` line.
- A follow-up was sent by SendMessage at 23:48: build the Reports tab as a dense list plus a short form, with collapsed disclosure rows. It was queued; I have not seen it acknowledged.
- No result has arrived yet. Do not assume anything about its output.

### IMPLEMENTED BUT NOT VERIFIED
- Nothing beyond the agent's pending work.

### PLANNED BUT NOT STARTED
- Report engine: `report_def`, `report_run`, a render route, Typst PDF.
- Saved views and a Kepler pop-out.
- Excel, GeoJSON, KML and GPX exports.
- Drag-to-select on the month strip.
- Per-chart regrouping without a new query.
- Geo Data cutover to geo2.
- Export and drop of the old `geo` database.

### ABANDONED (do not resume unless asked)
- Embedding a static basemap image in the mockup, after the owner asked "wheres the map??". The reason: the mockup pulls the MapLibre script from unpkg and the Carto style from the internet, and these evidently did not load where he viewed the file. The owner then said to push live, which superseded this.
- The Carto raster `dark_all` tiles return "API KEY REQUIRED" images. The live app uses the vector style `https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json`, which works.

## 4. IMPORTANT REFERENCES

**Repo**
- `E:/AI_Workspace/Projects/Propria`, branch `main`, HEAD about `fff3ad1f2` (other sessions also push).

**Front end**
- `modules/Probata/probata/modules/workbench/web/src/app/unit-workspace/geo/`:
  - `geo-module.tsx`, `geo-scope-bar.tsx`, `geo-view-state.ts`
  - `geo-view-specs.ts` (the 12 current tabs)
  - `geo-map.tsx` (basemaps)
  - `geo-spec-table.tsx` (`MAX_TRACK_DAYS = 4000`)
  - `geo.css`
- Tokens: `../workspace-tokens.css`. Type scale: page 28, card 16, body 14, dense 13, caption 12. Inter is self-hosted at `web/public/fonts/inter/InterVariable.woff2`.

**Design authority**
- `docs/DONORS.md`
- `web/AGENTS.md`
- `docs/design/workspace-system/`
- Reference image: `f:/Users/matts/Downloads/Propria Intelligence Workspace Dashboard.png`
- Vestigia donors: `vestigia/ui/src/components/map/` (`MapControls`, `MapLegend`, `TimeScrubber`)

**Reports design**
- `vestigia/docs/design/2026-11-11-reports-and-analysis.md`: catalogue A–F, run-time options, phases, storage decision.

**ovh-files** (`100.91.190.107`, ssh key `~/.ssh/ovh`)
- Helper `/root/geo2/g2.sh` defines:
  - `sql`: reads stdin, namespace `analysis`, database `geo2`, port `:8479`, timeout variable `T`
  - `show [chars]`
- Run pattern: `scp` the files to `/root/geo2/`, then `ssh … 'bash /root/geo2/x.sh'`.
- The surreal-analysis container has `SURREAL_GENERATION_ALLOCATION_LIMIT=24` (16 MiB). Keep it.

**Deploy**
- Coolify app `rz41wqhpjfh1rj796ixvjhfs` runs on ovh-app (`100.72.169.40`).
- Deploy with `mcp__1da0c02b-…__coolify-write-deploy-application`.
- After deploying, poll `https://workbench.tilapia-skilift.ts.net/api/geo/analyses` until it returns 200. The API hung about 10 minutes at startup on `/mnt/b2-vault-v1` at 21:41–21:53.

**Real mockup data** (from `fn::query` and `fn::homes`)
- May 2024, away only: 213 visits, 72 places, 29 days.
- Home bases:
  - 7416 Roger Thomas Dr (43.1173, −83.6206)
  - 7127 N Dort Hwy (43.1087, −83.6762)
  - 11090 Varna St (43.1652, −83.7311)
  - 3901 N Averill Ave (43.0495, −83.6464)

**Research and reviews**
- Web research and the Artisan design review are both quoted in the transcript.
- Rev 3 folded in the Artisan findings.

## 5. DECISIONS AND RATIONALE

**Owner-approved**
- Rev 3 direction ("right direction"), then "just push it live".
- Per-view Export plus a Reports tab.
- Homes shown by default on the map.
- Person selector.
- Court switch.

**Mine, for the owner to veto**
- Six views: Map, Tables, Charts, Analysis, Review, Reports.
- Button rule: anything that loads data waits for the adjacent button; restyling is instant.
- Tick-boxes for every multi-select.
- "Routes" as the new name for the old place-to-place Trips tab.
- Accuracy sits under Review.
- An hour-of-day heatmap replaces the dot charts.
- Three charts are shown, with the rest under "Add chart".
- The contents of the court switch.
- "3 months" as a period.

**Not adopted**
- Instant layer toggles (the Kepler and Dawarich pattern). It conflicts with the owner's load rule.

**Store steps with a `next` link**
- Chosen instead of raising the allocation limit. The specialist agreed; the owner asked for a "more memory safe" way.

**Detector calibration**
- The owner kept raw Radar detection.
- `fn::slow_repeats` (her own median per repeated route) was added at his request as an extra detector.

## 6. FAILURES AND DO-NOT-REPEAT ITEMS

**Shell and tooling**
- Bash heredocs containing apostrophes, or SurrealQL with `$`, fail with "unexpected EOF". Write such files with the Write tool, then run them.
- The Bash tool collapses `\\`. Build backslashes with `chr(92)`.
- `pkill -f` / `pgrep -f` with a pattern that appears in my own ssh command kills that ssh session (exit 255). Use `[x]` bracket patterns or pids.
- Foreground `sleep N; cmd` is blocked. Use an until-loop with a timeout.

**SurrealDB 4.0.1**
- An index is not used for `WHERE x = $param` inside functions. Use record-id ranges with an inclusive upper bound: `[..., 2147483647, 2147483647]`. An upper bound of `end + 1ms` misses rows.
- `array::windows` over the whole record hits the 16 MiB limit.
- `math::percentile` in `GROUP BY` returns nulls.
- `UPSERT … CONTENT` wipes fields that have a `DEFAULT`. Use `MERGE`.
- `RELATE $t.trip->…` needs a `LET` first.

**How I talk to the owner**
- Do not say "fixed" loosely about data. State that only code or derived tables changed.
- Give coordinates latitude first.
- Do not present trivial observations as findings. The "same spot" was just her home, 11081 Varna St.
- Do not put explanatory text or "example" captions in the UI.
- Do not answer with plans and lettered options when he has asked for a fix.
- Do not claim the app lacks Inter. It is loaded from `workspace-tokens.css`.
- Save a handoff to a file in the repo the moment it is written. On 2026-11-11 23:53 the handoff was left only in the chat and Matt had to paste it back.

**Browser pane**
- The owner declined a navigation to the live Workbench once.
- Timings measured with the pane hidden are skewed.

## 7. DETAILS THAT MUST SURVIVE

**Registry statement shape**
- `RETURN fn::x((object::extend($opts, { from: IF $opts.from != NONE THEN <datetime> $opts.from END, to: … })))`
- Options: `from`, `to`, `ratio`, `limit`, and others.

**Detector output field names**
- Coordinates are now spot objects: `from_spot`/`to_spot`, `fix_spot`, `a_spot`/`b_spot`/`back_spot`, `spot`/`before_spot`/`after_spot`, `spots`, `stay_center`.
- Time fields are `*_et`: `from_et`, `start_et`, `left_et`, `at_et`, `fix_et`, `a_et`.

**Top in-trip gaps, May 2024**

| Last point | Next point | Gap |
|---|---|---|
| 05-01 23:09 | 05-02 16:07 | 16h 58m |
| 05-07 23:34 | 05-08 16:08 | 16h 34m |
| 05-27 22:50 | 05-28 13:35 | 14h 44m |
| 05-24 23:38 | 05-25 10:13 | 10h 35m |
| 05-14 05:02 | 05-14 10:28 | 5h 25m |

**Flagged trips**

| Trip | From → To | Took | Radar |
|---|---|---|---|
| 05-01 23:01 → 05-02 16:34 | 11057 Kasteel Ct → 7127 N Dort Hwy | 17h 32m | 9m |
| 05-07 23:33 → 05-08 16:08 | 11081 Varna St → 3133 W Wilson Rd | 16h 35m | 1m |
| 05-27 22:50 → 05-28 13:42 | 11278 N Jennings Rd → 11375 Colonial Woods Dr | 14h 52m | 2m |

**Live measurements**
- "Chart by" works only after Apply and re-runs the whole query.
- The scope query took 5.9 s (solid). The 31 s and 11 s figures are unreliable.

## 8. UNRESOLVED QUESTIONS

Only the first item blocks anything.

1. **Build agent result.** UNKNOWN; this blocks the deploy. In particular: did it honour the dense-Reports follow-up, and did it produce `016_flags.surql`? That file must be validated and applied on geo2 before the Flagged list works.
2. **Court switch contents.** Not confirmed by the owner. Not blocking.
3. **Where generated reports are stored.** My default is a record in SurrealDB with files in B2 `propria-vault/reports/geo/<date>/`. Not answered. It blocks the report engine only.
4. **Per-view own dates (Q1).** Default is no. Not answered.
5. **Saved views.** Wanted or not: not answered. Left out of the build.
6. **Carried over:**
   - restore `ops/load_geo_enrichment.py` (owner's yes needed);
   - snap-to-road service;
   - geo2 cutover;
   - old `geo` export and drop.
7. **Month-strip brush.** Whether ApexCharts' brush can drive it is NOT VERIFIED. Fallback: visx brush.

## 9. EXACT RESUMPTION PLAN

1. **Wait for the `geo-redesign-build` notification.** Do not poll or read its transcript file. If it stalls or asks a question, answer by SendMessage to `geo-redesign-build`.
2. **Review its branch.**
   - Run `git -C E:/AI_Workspace/Projects/Propria log main..geo-redesign --oneline` and read the diff.
   - Check the owner's rules against the code:
     - no auto-load on the map;
     - Apply and Reset behave as required;
     - smaller controls;
     - no explanatory text;
     - nothing removed;
     - the Reports tab is dense;
     - no fake-working controls.
   - Re-run in the worktree: `npm run lint && npm run build` in web, plus ruff and `pytest tests/test_geo_map.py` in `modules/Probata/probata`.
3. **Apply `016_flags.surql`, if present.** Run `surreal validate`, scp it to `/root/geo2`, apply it with `sql`, and read back 3 flags.
4. **Merge to `main` and push.**
   - `git pull --no-rebase --no-edit`, then `git merge geo-redesign`, then push.
   - Deploy `rz41wqhpjfh1rj796ixvjhfs`.
   - Poll until the API returns 200.
   - Remove the worktree after the merge.
5. **Verify live in the browser at 1900 wide.**
   - A bare URL shows the map with home bases and makes no paths, points or activities requests.
   - Edits send nothing until Apply.
   - Draw map loads the ticked layers.
   - A deep link and "follow a row to its day" still draw.
   - Analysis runs.
   - Flagged shows 3.
   - Send the owner a screenshot.
6. **Write the `LOG.md` entry, commit and push.** Tell the owner what is live and what is disabled (reports generation, extra exports).
7. **Then propose the report engine** (phase 1: daily rundown, render route, per-view "Report (PDF)"). It needs the owner's storage answer.

## 10. LAST USER REQUEST AND RESPONSE STATUS

**Latest substantive requests**
- "just push it live" and "We will make tweaks if I don't like it."
- 23:46: "All of the selectors and everything. Just seem large."
- 23:48: "Definitely need to streamline. Make more dense the. Reporting page… That's just shit. It's busy and sloppy and ugly".

**Status**
- The build was dispatched, with the smaller-controls and dense-Reports instructions.
- Nothing is built, merged or deployed yet.
- The owner has been told what will and won't work at first.
- "wheres the map??" was answered: the mockup's internet map did not load in his viewer. It is moot once the page is live.

## 11. RESUME HERE

- **Objective:** get the rev 3 Geo Data redesign live from `main` and verified on the real page.
- **Key constraint:** nothing loads on the map until Draw map; edits wait for Apply; controls are small and labels plain; nothing looks functional that isn't; her original data is never changed.
- **Next action:** wait for the `geo-redesign-build` agent's report, then review, lint and build, apply `016`, merge, deploy, and check live.
- **Mistake to avoid:** telling the owner it's live or working before loading the deployed page and seeing it; and shipping explanatory text or large, noisy controls again.
