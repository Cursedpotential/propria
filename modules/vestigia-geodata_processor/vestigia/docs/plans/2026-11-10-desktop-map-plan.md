# Vestigia desktop map: discovery and plan

> _Byline: Claude Code · Opus 5.5 · 2026-11-10. Owner conversation 2026-11-10 13:26–15:23 EST.
> Status: **plan only, nothing built** (owner: "sketch it, plan it, don't build it yet"). Defaults D1–D6 accepted
> with "good" (15:23)._

## App discovery

### App name (working): Propria Desktop, Map section (Vestigia)

### Purpose
A desktop map for the owner's location history that runs dense, heavy geo analysis a browser can't: full-resolution
points and paths, whole-history clustering, spatial joins, device comparison, and local Timeline exports opened
before ingest.

### Target users
- **Who:** Matt, the only user.
- **Context:** at the desk, on the tailnet, working the case's location record.
- **Skill level:** the owner directs the work and isn't a GIS specialist, so SQL and GIS are optional power tools.

### Platform and type
- **Type:** desktop app (Tauri 2, Windows first; installer and portable builds per standing order).
- **Data:** SurrealDB `analysis.geo` through the Platform API `/api/geo/*`. The local copy is disposable; nothing
  writes back without an explicit action. PostgreSQL holds no geo data.

### Owner rulings this plan rests on (2026-11-10)
- Keep the Container Studio bridge and make it multi-functional; the map is its second surface (13:26, 15:14).
- Desktop apps may run dense analysis with native desktop libraries, for functions only those libraries provide;
  **inference still runs from an API** (15:18–15:19; recorded in `~/.claude/AGENTS.md`).
- DuckDB, plus Kepler or a GIS app (15:20).
- PostgreSQL holds no geo data (15:15).

### Decisions taken (defaults, accepted 15:23)

| # | Decision | Choice |
|---|---|---|
| D1 | One or two desktop apps | One Propria desktop app: Map section + Container Studio section on one bridge |
| D2 | Reusing the existing map code | Workbench Geo Data module stays the source; the desktop bundles it from a second build entry |
| D3 | Old Next.js `ui/` (reads PostgreSQL) | Archive it |
| D4 | Desktop heavy analysis | Allowed with native libraries; inference stays behind an API |
| D5 | Map inside the app | Kepler.gl |
| D6 | GIS companion | QGIS, fed by export (QDuckDB plugin / GeoParquet) |

## Sketch

```text
┌──────────────────────────── Propria Desktop (Tauri 2) ───────────────────────────────┐
│  Webview (React)                                                                     │
│   ├─ Map section: Kepler.gl (deck.gl layers, filters, time playback, SQL panel)      │
│   │     + Workbench Geo Data panels (scope bar, charts, review lists) reused          │
│   └─ Container Studio section (existing UI)                                          │
│                       │ Tauri commands only (no URLs, no credentials in the page)    │
│  Rust core            ▼                                                              │
│   ├─ bridge: per-surface route lists  studio → /api/studio/*   geo → /api/geo/*      │
│   ├─ geo engine: native DuckDB 2.0 + spatial (local working copy, jobs with          │
│   │     progress/cancel, results to the page as Arrow)                               │
│   ├─ local files: open Timeline export → explode_timeline_duckdb.sql → working copy  │
│   └─ export: DuckDB file / GeoParquet (v1 geometry encoding) for QGIS                │
└───────────────────────────────┬──────────────────────────────────────────────────────┘
                                │ HTTPS over the tailnet
               Platform API (/api/geo, /api/studio) → SurrealDB analysis.geo
                                │
        QGIS + QDuckDB (separate desktop app, opens the exports)
```

## Features

### Must-have (MVP)
1. **Pull and hold a working copy:** fetch one geo source through `/api/geo/*` into local DuckDB, show what was
   pulled and when, rebuild on demand. Every analysis runs on this copy.
2. **Kepler map of the full record:** points, paths and visits at full resolution, time playback, filters, and the
   owner's six home bases as a layer.
3. **Heavy jobs in native DuckDB:** whole-history dwell/co-location clustering, spatial joins against homes and
   places, device-A vs device-B comparison. They run off the UI thread with progress and cancel, and results draw
   in Kepler.

### Next (after MVP)
4. Open a local Timeline export (Rust file dialog → the existing `ops/explode_timeline_duckdb.sql`) and view it
   before ingest.
5. Export to DuckDB file and GeoParquet for QGIS; one-click "open in QGIS" when it's installed.
6. Workbench Geo Data panels (review flags, gaps, twins, noise, location choices) inside the desktop.
7. Saved analyses: named SQL and Kepler map configs kept in the repo's query library
   (`db/surreal/queries/` has the Surreal equivalents).

### Later
- Model-backed features (place naming, anomaly explanations) through the LiteLLM API, never local inference.
- Self-hosted Michigan PMTiles basemap for offline use.
- Writing a reviewed result back to SurrealDB, as an explicit owner action.

### Prioritization

| Feature | Value | Effort | Priority |
|---|---|---|---|
| Working copy from `/api/geo` | High | Medium | Must |
| Kepler full-resolution map | High | Medium | Must |
| Native DuckDB heavy jobs | High | Medium | Must |
| Local Timeline export | High | Low (SQL exists) | Next |
| QGIS export | Medium | Low | Next |
| Workbench panels in desktop | Medium | Medium | Next |
| Saved analyses | Medium | Low | Next |

## Plan (phases)

Each phase ends with a live check against the real Platform API and real `analysis.geo` data; test copies are
purged afterwards.

**P0 — Checks before code (half a day).** Confirm each of these and record the result here before P1:
- Kepler.gl 3.1's React and Redux versions are compatible with the Workbench web build.
- Native DuckDB 2.0 from Rust (`duckdb` crate, bundled) can load the spatial extension on Windows without a
  runtime download, or the extension can be shipped in the installer.
- `/api/geo/*` can return a whole source's points in pages fast enough for a full pull. If not, add one bulk
  export route (Arrow or GeoParquet) to the Platform API; that route is the only server change in this plan.
- The basemap hosts (Carto, Esri) are allowed by the desktop CSP, or PMTiles are used.

**P1 — Shared shell and bridge.** Move the Container Studio Tauri shell to a module-neutral home
(proposed `modules/desktop/`), turn `bridge.rs` into per-surface route lists (`studio`, `geo`), keep its live test.
Container Studio keeps working exactly as today.

**P2 — Working copy.** Rust command: pull one geo source into a local DuckDB file in the app data folder; manifest of
source, time and counts; rebuild; size and progress.

**P3 — Kepler map.** Second Vite build entry in `workbench/web` for the desktop Map section; Kepler.gl reads Arrow
from the Rust engine; homes layer; time playback.

**P4 — Heavy jobs.** Clustering, spatial joins, device comparison as SQL in a tracked folder, run by Rust with
progress and cancel. Results shown in Kepler and listed with their SQL and run time.

**P5 — Local exports and QGIS.** Timeline export open; DuckDB/GeoParquet export; QGIS hand-off.

**P6 — Archive and docs.** Archive the old Next.js `ui/` (D3) under `to_be_deleted/` or the module's archive folder;
update Vestigia `AGENTS.md`, this plan and the Consignatio/Probata logs.

## Success measures
- A full source (every point) draws and scrubs smoothly in Kepler, which the Workbench Geo Data card can't do.
- A whole-history clustering job finishes on the desktop with progress shown, and the UI stays usable.
- A local Timeline export can be viewed without touching the server.
- No local model runs; no geo data goes to PostgreSQL; the server stays the source of truth.

## Risks and open items
- **Kepler fit:** Kepler brings its own Redux store and styling; if P0 shows a conflict, fall back to D5-B
  (MapLibre + deck.gl from the Workbench module).
- **Spatial extension packaging** on Windows (P0).
- **Pull size:** a full point history may need the bulk export route (P0).
- **One desktop app vs this plan's naming:** "Propria Desktop" is a working name; the owner hasn't named it.
- The archived Container Studio sidecar is not coming back; the desktop never runs a Python backend.
