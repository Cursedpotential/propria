# Labels and metrics

> _Byline: Claude Code · Fable 5.2 · 2026-11-10. Counts were read from the live database on 2026-11-10 for source
> `6df477c7…7374`, top-level visits unless stated. Every threshold is a `geo_parameter` row (see `parameters.md`)._

All times are Eastern. "Window overlap" means the seconds of the stay that fall inside a daily clock window, summed over
every night the stay covers (`fn::geo_overlap_s`).

## Overnight (away)
- **Definition:** an overnight stay somewhere other than the home base.
- **Formula:** (`present at 03:00` OR overlap with 23:00–06:00 ≥ 4 h) AND `at_home != true`.
- **Source:** `geo_visit_d.overnight`; rule in `fn::geo_night_flags` plus the away step in `fn::geo_apply_night_rules`.
- **Settings:** `overnight_present_hour` (3), `overnight_core_window` (23–6; the owner's), `overnight_core_min_h` (4).
- **Count:** 303. **Caveat:** 145 of them fall on days with no home on file (`home_unknown = true`); they count as away
  only because nothing says otherwise. State which you mean.
- **Try another rule without changing anything:** `fn::geo_overnights_where($src, { present_hour, from, to, min_hours, where })`.

## Overnight at home
- **Formula:** the same time rule AND `at_home = true`. **Source:** `geo_visit_d.overnight_home`. **Count:** 1,076.

## Late night
- **Formula:** overlap with 00:00–04:00 ≥ 20 minutes. **Source:** `late_night`. **Count:** 1,445.
- **Settings:** `late_night_window`, `late_night_min_min`. **Caveat:** includes long stays at home that run past midnight;
  filter `at_home != true` for away only.

## Night event
- **Formula:** any overlap with 22:00–07:00, or the stay crosses local midnight. **Source:** `night_event`. **Count:** 2,141.
- **Setting:** `overnight_window`. This is the original loose "overnight" rule, kept under a new name.

## Late start
- **Formula:** the stay's start hour is 23:00–04:59. **Source:** `late_start`. **Count:** 466.
- **Setting:** `late_start_window`. The only night label that looks at the start alone.

## At home, home unknown
- **At home:** `fn::geo_same_place(visit point, home point)`: within `noise_stay_radius_m` (150 m) of the home base in
  effect on the visit's Eastern day. **Count:** 1,814 at home, 3,749 away.
- **Home unknown:** no home base covers that day. `home`, `at_home`, `home_distance_m` are NONE. **Count:** 1,021.
- **Recompute:** `fn::geo_apply_home($src)`.

## Noise (GPS points)
- **Definition:** a fix that is drift around the place she is staying at, or an exact copy. Hidden on the map; never deleted.
- **Formula:** `noise_m <= radius`, where `noise_m` is 0 for an exact copy, else the point's distance from its stay: the
  visit in progress, or the place just left or about to be reached, or the median of its ±10-minute neighbours.
- **Source:** `geo_point_d.noise` (decided at the saved radius), `noise_reason`, `noise_m`.
- **Counts at 150 m:** stay_jitter_visit 8,630; stay_jitter_edge 5,702; duplicate 3,156; stay_jitter_between 438;
  stay_jitter_cluster 44; kept 22,004.
- **Another radius, read-only:** `fn::geo_noise_points($src, from, to, radius_m)`. April 2024 (1,289 points): 50 m hides
  308, 100 m 387, 150 m 433, 200 m 459.
- **Caveat:** the radius is capped at `dd_far_m` (500 m) so far-off second-phone fixes are never hidden.

## Two-phone signals (DRAFT)
- **Twin:** previous fix in the same array, same minute, 0–20 m away (`twin_max_m`, `twin_window_s`). `twin_of`, `twin_m`. 84.
- **Flip:** impossible speed into and out of a fix, normal speed between its neighbours, jump ≥ 300 m. `flip`, `flip_m`. 2.
- **Other draft tests:** `fn::geo_dd_summary($src)` (points far from the visit in progress, A-B-A flips, same-minute
  jumps, cross-array minutes, flip-flop visits).
- **Caveat:** candidate signals, not findings. The split into two tracks is not built.

## Data gaps
- **Definition:** ≥ 60 minutes between the end of one top-level event and the start of the next.
- **Source:** `geo_gap`; `fn::geo_gaps($src, which, limit)`.
- **Counts:** 1,823 gaps; 601 moved, 1,222 same place; 525 after a night event, of which 160 moved and 365 same place.
- **Settings:** `gap_min_min` (60), `gap_same_place_mi` (0.25).

## Scope totals (what the Workbench shows)
- **Source:** `fn::geo_query($src, $scope)` returns `total_visits`, `places`, `days_with_visits`, `total_time_hm`,
  `overnights`, `late_nights`, `night_events`, `late_starts`, the rows, a per-bucket `series`, `days`, a weekday × hour
  `grid`, stay-length bins, arrival times and `top_places`.
- **Whole record:** 6,584 visits at 573 places on 1,485 days.
