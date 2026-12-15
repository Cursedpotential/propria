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

## Paired reading review (TASK-29)

The Second device switch applies immediately. `geo-device-review.mjs` scans the selected export's recorded UTC point window before noise, visit filters or corrections. `geo-device-review-bar.tsx` groups possible signals and opens source point IDs. MapLibre uses an independent source. These flags are derived when the window loads and never assign a person, device, or location. The group filter changes review navigation only. Map rings continue to show all signals.

Pair matching uses a two-minute maximum difference and 150 m maximum separation with no minimum separation. Exact time-and-coordinate duplicates cannot add support. The nearest timestamp match wins and a fix participates in at most one close pair. Three distinct paired bursts spanning five minutes within a run with gaps of at most 30 minutes earn the repeated label. A burst means two simultaneous readings or adjacent readings closer together in time than either surrounding gap. Test with `node --test smoke/geo-device-review.test.mjs` from the web root. These are screening defaults, not calibrated probabilities. Path timestamps can be rounded and exports can omit samples entirely.

## State today

- URL (TanStack Router): source, scope, tabs, map state, selection, playback flag. Reload and Back restore them.
- `localStorage`: `GeoGrid` column/layout preferences; the chart workspace in `geo-scope-charts.tsx`, seeded from `g_charts` and `g_cb`.
- Component-local, lost on reload: `GeoPatterns` thresholds, report template forms, `GeoLocationExplorer` camera and basemap, analysis results.
- Recorded and Verified both keep every record; unassigned records use the recorded location. Place IDs come from the
  API, never from display labels or rounded coordinates.

## Before calling a change done

Run lint and build on the VPS devbox, then use the deployed app (headless browser on the VPS) for the flow you changed,
and check IDs and content through the API. Update these tables when files or integration points change.
