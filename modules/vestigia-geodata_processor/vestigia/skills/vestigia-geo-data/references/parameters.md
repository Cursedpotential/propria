# Adjustable settings (`geo_parameter`)

> _Generated from the live database (INFO FOR DB) on 2026-11-10 by regenerate_references.py. The database is the authority._

Every threshold the rules use is a row here. Change one with `UPDATE geo_parameter:<id> SET value = …;` and then refresh the caches (see SKILL.md, "After changing a setting"), or pass the value to a `_where` function to try it without changing anything.

| Setting | Value | What it controls |
|---|---|---|
| `cluster_radius_m` | `200` | Radius for home-base / frequent-place candidate clustering |
| `dd_edge_min` | `2` | DRAFT dual-device: minutes from a visit start/end within which a point is labelled at_edge (T1) |
| `dd_far_m` | `500` | DRAFT dual-device: a point this far from its visit place counts as far (T1, T5) |
| `dd_flip_leg_m` | `1000` | DRAFT dual-device: minimum length of each leg of an A-B-A flip (T2) |
| `dd_flip_return_m` | `200` | DRAFT dual-device: the third point is back within this distance of the first (T2) |
| `dd_flip_window_s` | `600` | DRAFT dual-device: an A-B-A flip completes within this many seconds (T2) |
| `dd_jump_m` | `1500` | DRAFT dual-device: consecutive points in the same minute this far apart (T3) |
| `dd_near_m` | `100` | DRAFT dual-device: a point this close to its visit place counts as near (T5) |
| `dwell_threshold_min` | `15` | Min minutes with nothing recorded, or stationary inside a path, worth flagging |
| `gap_min_min` | `60` | A gap is at least this many minutes with no event between two events |
| `gap_same_place_mi` | `0.25` | The next event within this many miles of where the last one ended counts as the same place |
| `impossible_speed_mph` | `120` | Speed above which travel is impossible (not computed until snap-to-road validation) |
| `late_night_min_min` | `20` | Late night: minutes of the stay inside late_night_window |
| `late_night_window` | `{"from": 0, "to": 4}` | Late night: Eastern window the stay must reach into |
| `late_start_window` | `{"from": 23, "to": 5}` | Late start: Eastern start-hour window (the old late-night rule) |
| `multi_device_min_m` | `100` | Min metres between same-time points to call them physically impossible for one device |
| `noise_spike_min_m` | `300` | Flip: the jump to and from the point must be at least this many metres |
| `noise_stay_min_points` | `3` | Stationary jitter outside visits: points needed in the window to call it a stay |
| `noise_stay_radius_m` | `150` | Stationary jitter: points within this many metres of the stay are drift (owner 2026-11-10: 150 m, adjustable) |
| `noise_stay_window_min` | `10` | Stationary jitter outside visits: minutes either side a point is compared with |
| `overnight_core_min_h` | `4` | Overnight: hours of the stay inside overnight_core_window |
| `overnight_core_window` | `{"from": 23, "to": 6}` | Overnight: Eastern window the stay must cover for overnight_core_min_h hours (owner 2026-11-10: 11 and 6) |
| `overnight_present_hour` | `3` | Overnight: present at this Eastern hour (whole hour) |
| `overnight_window` | `{"end": "07:00", "start": "22:00"}` | Night event (the old overnight rule): Eastern window a stay must touch, or cross midnight |
| `path_align_tolerance_min` | `10` | A path is aligned when one activity starts and ends within this many minutes of its first and last point |
| `path_anchor_tolerance_min` | `5` | Max minutes to attach a path to a neighbouring activity when their windows do not overlap |
| `radar_copy_agree_m` | `5` | Two Radar copies of one request agree when their points are within this many metres (and the address matches) |
| `twin_max_m` | `20` | Twin (both phones on her): the previous fix within this many metres (owner 2026-11-10: 15-20 m) |
| `twin_window_s` | `0` | Twin: seconds between the two fixes (0 = the same minute; the export records minutes) |
