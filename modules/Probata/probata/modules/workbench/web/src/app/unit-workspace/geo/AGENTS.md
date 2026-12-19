**NO HARDCODING.** All deployment-, environment-, tenant-, namespace-, database-, endpoint-, and credential-specific values must resolve from one authoritative runtime configuration; never embed fixed targets, duplicate configuration, or restrict reusable tools/plugins to a hard-coded scope in code, schemas, or generated artifacts. The existing anti-hardcoding checks and real multi-target runtime tests must pass before release.

# Geo browser layer: components and state

> _Byline: Codex · 2026-11-13 (first draft); rewritten to what main holds by Claude Code · Opus 5.5 · 2026-11-16._
> _Checked 2026-11-16 against main. Claims about saved analysis runs, `g_analysis` and an `analysis-run` query key
> described unbuilt work and were removed; that design is in Engram `conv_KOQxygGvtNJYRR4XNwRF_`._

Read the web module `AGENTS.md` and the server side, `server/geo/AGENTS.md`, first.

## Libraries in use

| Library          | Where                                                                                                                                                                                                                                                                                  |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| TanStack Router  | `geo-view-state.ts`: validated URL search for source, scope, tabs, map state (`g_play` for playback), selection and parent navigation.                                                                                                                                                 |
| TanStack Query   | `src/lib/geo-client.ts`: source-, scope- and basis-keyed queries, typed errors, report-run polling. The QueryClient is a session cache, never storage.                                                                                                                                 |
| Glide Data Grid  | `geo-grid.tsx` (`GeoGrid`): large tables, sorting, configurable columns, selection, copy, Open actions and CSV; theme from `useWorkspaceGridTheme`.                                                                                                                                    |
| MapLibre GL      | `geo-map.tsx` (main map) and `geo-location-explorer.tsx` (map beside a location report).                                                                                                                                                                                               |
| MapLibre plugins | Loaded by `geo-map.tsx`: `@maplibre/maplibre-gl-geocoder` (searches loaded visited places, no remote provider), `@watergis/maplibre-gl-export`, `@nazka/map-gl-js-spiderfy`, `maplibre-gl-temporal-control` (its active frame resets when the control is recreated), `maplibre-theme`. |
| ApexCharts       | `geo-scope-charts.tsx`, `geo-anomaly-charts.tsx` (`ANOMALY_CHARTS` registry), `geo-patterns.tsx`.                                                                                                                                                                                      |
| Tooltip          | `Hint` in `geo-hint.tsx` brings its own `TooltipProvider`, because `/workspace` is outside `AppShell`.                                                                                                                                                                                 |
| Styling          | `--pw-*` workspace tokens and the component CSS files beside each view.                                                                                                                                                                                                                |

## Domain components

| File                                      | Owns                                                                                                                                                                                                                                |
| ----------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `geo-module.tsx`                          | Source and basis context, view composition, drill-down and parent navigation; passes `useGeoLocationChoices(sha)` to the map search.                                                                                                |
| `geo-scope.ts`, `geo-scope-bar.tsx`       | Eastern date scope, draft versus applied filters, Home/Away/unknown, Apply/Discard.                                                                                                                                                 |
| `geo-view-specs.ts`, `geo-spec-table.tsx` | Registered view definitions and their tables.                                                                                                                                                                                       |
| `geo-records.tsx`                         | Record detail, a path's ordered points, provider detail entry and back links.                                                                                                                                                       |
| `geo-provider-details.tsx`                | Retained source/provider comparison; provider claims stay apart from Verified assignments.                                                                                                                                          |
| `geo-verified-location.tsx`               | Verified assignment: selected record by default, bulk preview, destination choice, history and undo.                                                                                                                                |
| `geo-analysis.tsx`                        | `GeoAnalysisView`: runs analyses on demand (`POST /api/geo/analyses/run`) and shows results in `ResultGrid`. Results live only in the QueryClient for the session; the run API takes dates and ratio, so results cover all exports. |
| `geo-reports.tsx`                         | Report templates and saved report runs; a report renders its stored result.                                                                                                                                                         |
| `geo-review.tsx`, `geo-accuracy.tsx`      | Findings, and provider-accuracy diagnostics (verdicts are not location assignments).                                                                                                                                                |
| `geo-stalls.tsx`                          | Review → Flagged → Stalls. Filter recorded GPS gaps by duration, resumption distance class and saved flags. Show both fixes and save notes through the Geo API.                                                                     |
| `geo-colors.ts`                           | Shared geometry/selection types and colours.                                                                                                                                                                                        |

## Timeline and optional review (TASK-29)

- `geo-chronology.mjs` projects loaded intervals to start and end rows with a shared ID, ordered with the original fixes before pagination. Eastern wall times without UTC cannot distinguish the repeated fall-back hour. A clipped source read can omit earlier intervals. Long spacing compares a fix to the previous loaded fix in that path, before display noise filtering. Highlight over three times the lower median with at least four positive intervals. This is a sampling comparison only.
- `geo-track-timeline.tsx` keeps the clock column, selection, keyboard stepping and Follow path in the list. Details opens `geo-records.tsx` for correction and provider tools. `geo-pane.tsx` saves layout dimensions only. The table/day splitter is independent of the timeline/map splitter. `g_focus` narrows loaded Map and Tables data by calendar month or by the ISO date of a Monday.
- Layers → Review anomalies opens `geo-device-review-bar.tsx` inside the side pane. The old g_dual link cannot open it automatically. Layers → Map anomalies draws all current review candidates from recorded observations, independently of ordinary markers and noise visibility. Opening a ring focuses its episode. `geo-device-review.mjs` screens original UTC fixes in this source and date window, independent of ordinary map filters. The adjustable defaults group isolated bursts by spatial continuity, alternating returns by relative separation, and incompatible legs by a straight-line speed screen with one minute of rounding allowance. Exact duplicates add no support. A single outlier can explain two adjacent incompatible legs. No device assignments or changes to evidence.
- From web, run `node --test smoke/geo-device-review.test.mjs smoke/geo-timeline-render.test.mjs` and the full Workbench checks. Live acceptance includes selecting a later page, noise toggles, a narrow map, dragging and keyboard resizing, same-day and cross-year drafts, month focus and clearing it, then returning from Details to the selected point.

## State today

- URL (TanStack Router): source, scope, tabs, map state, selection, playback flag. Reload and Back restore them.
- `localStorage`: `GeoGrid` column/layout preferences; the chart workspace in `geo-scope-charts.tsx`, seeded from `g_charts` and `g_cb`.
- Component-local, lost on reload: `GeoPatterns` thresholds, report template forms, `GeoLocationExplorer` camera and basemap, analysis results.
- Recorded and Verified both keep every record; unassigned records use the recorded location. Place IDs come from the
  API, never from display labels or rounded coordinates.

## Before calling a change done

Run lint and build on the VPS devbox, then use the deployed app (headless browser on the VPS) for the flow you changed,
and check IDs and content through the API. Update these tables when files or integration points change.

### GPS opening and annotation review
- Source timestamps and verification load alongside the map assets. Summary totals can arrive later. Load range commits draft dates and filters. The chart groups the loaded daily visit counts only. Month, Week and Full range change focus locally.
- Timeline, layer toggles and counts reuse geo-mark.tsx. P numbers are source segment indices. Break timestamp ties by closing gaps before new paths and opening gaps after final points and path ends. Preserve name, address and the exact endpoint.
- Ctrl/Cmd-click or Select toggles each source ID, including both edges of a path or visit. Shift-click to a point includes only points. Draft notes use session storage keyed by the selected source records and clear on Save or Cancel. geo-annotation-editor.tsx saves one grouped review item and lists it under Saved and Review → Flagged. Evidence review is a queue, person is a user-supplied association. No automatic publication or identity merge.
- Default Device 1 is a display convention. The latest explicit point assignment overrides it. Adjacent points on different devices within the configured pairing window share one visual row. Compute spacing within a path and device. Manual annotations never change source rows or the recorded anomaly input.

### Clock precision and derived device views
- Read original visit/activity timestamps first. Sort by instant, including sub-millisecond digits. At a true tie close a visit before opening an activity. Keep point timestamps at the precision held by geo_point.time_utc.
- In Tables, use a half-open Eastern day, initially 04:00 to the next 04:00. The user can choose midnight, 02:00 or 06:00. A calendar date remains the date of the actual reading.
- Text selection, copy time, copy record, copy coordinates and an explicit Google Maps link are independent from picking a timeline row. Map links open on request only. `geo-display.mjs` formats clocks and builds links exclusively from recorded positions. `geo-point-actions.tsx` shares copy and open buttons. Before / after reads both nearest GPS fixes through the source time index on demand, independent of the visible page.
- Rebuild each explicitly split source path from the two sets of original point IDs, UTC and coordinates. Use a 50 m radius and five minutes for a suggested visit unless changed in Layers. Break at the review pause threshold. Isolated readings stay points. Use the same result to label the timeline and draw map lines or visit rings. Grouping is calculated in the loaded window and does not write visits back to the export.

### Map controls and evidence selection
- `geo-map-tools.tsx` controls the map and its layer presets. Group only the style layers detected in `geo-basemap-features.ts`. Preserve MapLibre's camera and the evidence overlays. Raster labels may be inseparable from the image.
- `geo-area-select.tsx` projects loaded point or visit centers to a screen rectangle. Recheck exact IDs in `geo-track-timeline.tsx` before opening the existing batch editor. Keep current drafts. Only the editor can submit the review.
- `geo-point-replay.tsx` and `geo-explore-model.ts` use the ordered inspector rows. Preview moves the cursor locally. Keep point commits the selection. Close restores the prior selection. Pause before long intervals and never interpolate observations.
- Run `node --test smoke/geo-*.test.mjs` from web. Check partial data, hidden noise, a clustered visit, a switch to a device with an empty path and a narrow timeline. See [the comparison and handoff](../../../../../../../../../../docs/handoffs/HANDOFF-2026-12-16-gps-dawarich.md).
