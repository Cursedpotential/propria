/** Expanded Geo Data module. One scope bar (time, arrival hours, weekdays, places by real address, radius, home/away, types,
 * stay length, one night label) drives every view. The page holds no state: the whole view is in the URL
 * (geo-view-state.ts, through TanStack Router), and its tabs and tables are drawn from the spec registry
 * (geo-view-specs.ts) by one table component (geo-spec-table.tsx). The map and the two chart sets are named renderers.
 * Every time shown is Eastern.
 * Inputs: none (`geo_source` in the URL picks an export when several are loaded). Effects: reads /api/geo only; opening a
 * Google Maps link opens a new tab; view changes replace the URL.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10; URL state and view specs Claude Code · Fable 5.2 · 2026-11-10.
 * Owner 09:58 / 10:04: configurable context for the map, tables and charts. Owner 15:39: nothing hard-coded per screen.
 */
import { lazy, Suspense, useCallback, useMemo } from "react";
import { useBrowserSearchParams } from "@/lib/router-compat";
import {
  geoErrorText, useGeoEvents, useGeoHomes, useGeoLocationChoices, useGeoPart, useGeoQuery, useGeoSources, useGeoSummary, useGeoWindow,
  type GeoActivity, type GeoGap, type GeoTwin, type GeoPath, type GeoPoint, type GeoQueryRow, type GeoVisit, type GeoWindow,
  type GeoQueryResult,
} from "@/lib/geo-client";
import { SummaryFields, SummaryState } from "../workspace-summary";
import { ACTIVITY_COLOR, ALIGNMENT_COLORS, TYPE_COLORS, type Basemap, type GeoLayers, type GeoSelection } from "./geo-colors";
import { GeoScopeBar } from "./geo-scope-bar";
import { Hint } from "./geo-hint";
import { nearRowFilter, hasFilters, defaultScope, describeScope, spanDays, toApiScope, easternMidnightUtc, addDays, type ScopeState } from "./geo-scope";
import { GeoSpecTable, isNoise as noiseAt, MAX_TRACK_DAYS } from "./geo-spec-table";
import { GEO_TABLE_SPECS, GEO_TAB_SPECS, MAP_TABLES, type TableSpec } from "./geo-view-specs";
import { EVENT_KINDS, useGeoView, type GeoView } from "./geo-view-state";
import "./geo.css";

const GeoMap = lazy(() => import("./geo-map").then(m => ({ default: m.GeoMap })));
const GeoAnomalyCharts = lazy(() => import("./geo-anomaly-charts").then(m => ({ default: m.GeoAnomalyCharts })));
const GeoScopeCharts = lazy(() => import("./geo-scope-charts").then(m => ({ default: m.GeoScopeCharts })));
const GeoAccuracy = lazy(() => import("./geo-accuracy").then(m => ({ default: m.GeoAccuracy })));
const GeoPatterns = lazy(() => import("./geo-patterns").then(m => ({ default: m.GeoPatterns })));

const link = (label: string, href?: string | null) => href ? <a href={href} target="_blank" rel="noopener noreferrer">{label}</a> : "—";
const has = <T,>(v: T | null | undefined): v is T => v !== null && v !== undefined;

/** Inspector for the selected record: every label, both links, method notes. */
function Inspector({ selection, visits, activities, paths, points, dual }: { selection: GeoSelection; visits: GeoQueryRow[]; activities: GeoActivity[]; paths: GeoPath[]; points: GeoPoint[]; dual: boolean }) {
  if (!selection) return <p className="pw-summary-description">Select a visit, path or point on the map or in the table.</p>;
  if (selection.kind === "visit") {
    const v = visits.find(row => row.id === selection.id);
    if (!v) return <p className="pw-summary-description">That visit is outside the scope.</p>;
    return <SummaryFields fields={[["Visit", `${v.start_et} – ${v.end_et} ET`], ["Stay", v.duration_hm], ["Type (Google)", v.type],
      ["Address", v.address ?? "—"], ["Place name", v.place_name ?? "—"], ["Google place", v.google_place_name ?? "—"],
      ["Google place link", link("Open Google place", v.google_place_url)], ["Maps link", link("Open in Google Maps", v.map_link)],
      ["Overnight", v.overnight ? "yes" : "no"], ["Late night", v.late ? "yes" : "no"],
      ["At home", v.at_home ? `yes (${v.home_address})` : v.home_address ? `no — ${v.home_distance_mi} mi from ${v.home_address}` : "no home in effect"],
      ["Method", "Source-supplied visit (Google Timeline); not inferred"], ["Record", v.id]]} />;
  }
  if (selection.kind === "activity") {
    const a = activities.find(row => row.id === selection.id);
    if (!a) return <p className="pw-summary-description">That activity is outside the loaded window.</p>;
    return <SummaryFields fields={[["Activity", `${a.start_et} – ${a.end_et} ET`], ["Duration", a.duration_hm], ["Type (Google)", a.type ?? a.raw_type], ["Miles", has(a.distance_mi) ? String(a.distance_mi) : "—"],
      ["From", a.start_address ?? a.start_place_name ?? "—"], ["From map", link("Open in Google Maps", a.start_map_link)],
      ["To", a.end_address ?? a.end_place_name ?? "—"], ["To map", link("Open in Google Maps", a.end_map_link)],
      ["Note", "Drawn as a straight line between its two ends; Google gives no route for an activity."], ["Record", a.id]]} />;
  }
  if (selection.kind === "path") {
    const p = paths.find(row => row.id === selection.id);
    if (!p) return <p className="pw-summary-description">That path is outside the loaded window.</p>;
    return <SummaryFields fields={[["Path", `${p.start_et} – ${p.end_et} ET`], ["Duration", p.duration_hm], ["Points", String(p.point_count)], ["Miles (point to point)", String(p.distance_mi)],
      ["ID", p.code ?? "—"], ["Noise points", String(p.noise_points ?? 0)], ["Alignment with activities", p.alignment ?? "—"], ["Note", "One Google array; no travel is implied between sparse points."], ["Record", p.id]]} />;
  }
  if (selection.kind === "point") {
    const p = points.find(row => row.id === selection.id);
    if (!p) return <p className="pw-summary-description">That point is outside the loaded window.</p>;
    return <SummaryFields fields={[["Point", `${p.time_et} ET`], ["ID", p.code ?? "—"], ["Noise", p.noise ? p.noise_reason ?? "yes" : "no"],
      ...(dual ? [["Twin (both phones)", has(p.twin_m) ? `${p.twin_m} m from the previous fix` : "no"], ["Flip (other phone)", p.flip ? "yes" : "no"]] as Array<[string, string]> : []), ["Address", p.address ?? "—"], ["Place name", p.place_name ?? "—"], ["Maps link", link("Open in Google Maps", p.map_link)],
      ["Since previous", p.gap_prev_hm ?? "—"], ["Step", has(p.step_mi) ? `${p.step_mi} mi` : "—"], ["Radar match", p.radar_match ?? "—"],
      ["To Radar request", has(p.radar_request_m) ? `${p.radar_request_m} m` : "—"], ["To Radar answer", has(p.radar_answer_m) ? `${p.radar_answer_m} m` : "—"], ["Record", p.id]]} />;
  }
  return <SummaryFields fields={[["Selected", selection.id]]} />;
}

/** The map tab: the scope's visits, plus paths and points when the window is short enough to draw them. Everything it
 * shows comes from the view (the URL); it holds no state of its own. */
function MapTab({ sha, scope, rows, days, error, view, set, onBack }: { sha: string; scope: ScopeState; rows: GeoQueryRow[]; days: GeoQueryResult["days"] | undefined; error: unknown; view: GeoView;
  set: (patch: Partial<GeoView>, options?: { push?: boolean }) => void; onBack: () => void }) {
  const { layers, kinds, basemap, play: playback, selection, noise: hideNoise, radius, table: detail, follow } = view;
  const setSelection = (next: GeoSelection) => set({ selection: next });
  const short = spanDays(scope) <= MAX_TRACK_DAYS;
  const from = easternMidnightUtc(scope.start), to = easternMidnightUtc(addDays(scope.end, 1));
  const paths = useGeoWindow<GeoPath>(sha, "paths", from, to, 10000, short && (layers.paths || playback));
  const points = useGeoWindow<GeoPoint>(sha, "points", from, to, 50000, short && (layers.points || layers.heat || detail === "points"));
  const activities = useGeoWindow<GeoActivity>(sha, "activities", from, to, 10000, short && (layers.activities || detail === "activities"));
  // With any filter beyond the dates on, the movement layers follow the visits: only days with a visit in scope are drawn.
  // From the query's per-day list, which is not capped like the visit table (2,000 rows).
  const scopedDays = useMemo(() => hasFilters(scope) ? new Set((days ?? []).map(d => d.day.slice(0, 10))) : null, [scope, days]);
  const onScopedDay = useCallback((et: string) => !scopedDays || scopedDays.has(et.slice(0, 10)), [scopedDays]);
  // A radius filters every recorded data point by its own coordinates (and its own time for weekdays and hours), not by visit days.
  const near = useMemo(() => nearRowFilter(scope), [scope]);
  const keepRow = useCallback((row: Record<string, unknown>, et: string) => near ? near(row) : onScopedDay(et), [near, onScopedDay]);
  const allActivities = useMemo(() => (activities.data?.rows ?? []).filter(a => keepRow(a as unknown as Record<string, unknown>, a.start_et)), [activities.data, keepRow]);
  const events = useGeoEvents(sha, from, to, 20000, short && detail === "events");
  const allPaths = useMemo(() => (paths.data?.rows ?? []).filter(p => keepRow(p as unknown as Record<string, unknown>, p.start_et)), [paths.data, keepRow]);
  const allPoints = useMemo(() => (points.data?.rows ?? []).filter(p => keepRow(p as unknown as Record<string, unknown>, p.time_et)), [points.data, keepRow]);
  // Noise is a switch with an adjustable radius (owner 2026-11-10): a point is noise when its noise_m (the radius at which
  // it joins its stay; 0 for an exact copy) is within the radius. Hidden, never removed; twins and flips are not noise.
  const isNoise = (m: number | null | undefined, flagged: boolean | undefined) => noiseAt(m, flagged, radius);
  const shownPaths = useMemo(() => !hideNoise ? allPaths : allPaths.map(p => {
    const keep = p.points.map((_, i) => !isNoise(p.point_noise_m?.[i], p.point_noise?.[i]));
    return keep.every(Boolean) ? p : { ...p, points: p.points.filter((_, i) => keep[i]), point_times_et: p.point_times_et.filter((_, i) => keep[i]) };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [allPaths, hideNoise, radius]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const shownPoints = useMemo(() => hideNoise ? allPoints.filter(p => !isNoise(p.noise_m, p.noise)) : allPoints, [allPoints, hideNoise, radius]);
  const noiseCount = allPoints.length ? allPoints.filter(p => isNoise(p.noise_m, p.noise)).length
    : allPaths.reduce((n, p) => n + p.points.filter((_, i) => isNoise(p.point_noise_m?.[i], p.point_noise?.[i])).length, 0);
  const homes = useGeoHomes();
  const visits: GeoVisit[] = useMemo(() => rows.map(r => ({ ...r, level0: true, visit_probability: null, place_probability: null, google_address: null, radar_match: null, radar_request_m: null, radar_answer_m: null })), [rows]);
  // Shown counts are after the scope's filters (radius, or days with a visit); the loaded count follows when they differ.
  const counts = (label: string, w: GeoWindow<unknown> | undefined, shown: number) => !short ? `${label}: off for windows over ${MAX_TRACK_DAYS} days` : w
    ? `${label}: ${shown.toLocaleString()}${shown !== w.rows.length ? ` of ${w.rows.length.toLocaleString()} loaded` : ""}${w.truncated ? ` (cut at ${w.limit})` : ""}` : `${label}: …`;
  const toggle = (key: keyof GeoLayers) => set({ layers: { ...layers, [key]: !layers[key] } });
  const readError = error || paths.error || points.error || homes.error || events.error || activities.error;
  return <div className="pw-geo-maptab">
    {follow && <p className="pw-geo-follow" role="status"><span><strong>Following</strong> {follow.title}. The map and the table below show everything recorded that day; the record is selected on the right.</span>
      <button type="button" className="pw-button" onClick={onBack}>Back to the list</button></p>}
    <div className="pw-geo-controls pw-geo-maprow" role="group" aria-label="Map options">
      <div className="pw-geo-checkline">
        <Hint text="Pins for each home period: where she lived, and when."><label className="pw-geo-check"><input type="checkbox" checked={layers.homes} onChange={() => toggle("homes")} />homes</label></Hint>
        <Hint text="Density of GPS fixes in the window: hot where she spent the most time."><label className="pw-geo-check"><input type="checkbox" checked={layers.heat} onChange={() => toggle("heat")} />heatmap</label></Hint>
        <Hint text="Hide GPS jitter: points within the metres set here of the place she is staying at, and exact copies. Hidden, never deleted."><label className="pw-geo-check"><input type="checkbox" checked={hideNoise} onChange={() => set({ noise: !hideNoise })} />hide noise ({noiseCount.toLocaleString()})</label></Hint>
        <Hint text="Noise radius in metres (used only while Hide noise is on)."><label className="pw-geo-radius">
          <input type="number" min={0} max={500} step={10} value={radius} disabled={!hideNoise} aria-label="Noise radius in metres" onChange={e => set({ radius: Math.max(0, Math.min(500, Number(e.target.value) || 0)) })} />m</label></Hint>
        <Hint text="Show the two-phone signals: twin and flip columns, the twin chart and the draft tests tab."><label className="pw-geo-check"><input type="checkbox" checked={view.dual} onChange={() => set({ dual: !view.dual })} />two phones</label></Hint>
        <Hint text="Replay the window one day at a time: a time control appears on the map and draws each day's visits and paths in turn."><label className="pw-geo-check"><input type="checkbox" checked={playback} disabled={!short} onChange={() => set({ play: !playback })} />replay by day</label></Hint>
      </div>
      <select aria-label="Map style" value={basemap} onChange={e => set({ basemap: e.target.value as Basemap })}><option value="carto-dark">Dark</option><option value="carto-light">Light</option><option value="osm">Streets</option><option value="esri-streets">Streets (Esri)</option><option value="satellite">Satellite</option></select>
    </div>
    <p className="pw-geo-counts" role="status">Visits in scope: {rows.length.toLocaleString()} · {counts("Paths", paths.data, allPaths.length)} · {layers.points || layers.heat ? counts("Points", points.data, allPoints.length) : "Points: off"}{layers.activities ? ` · ${counts("Activities", activities.data, allActivities.length)}` : ""}</p>
    {readError ? <SummaryState title="Geo read failed" error>{geoErrorText(readError)}</SummaryState> : null}
    <div className="pw-geo-split">
      <Suspense fallback={<div className="pw-geo-map"><p className="pw-geo-map-state">Loading map…</p></div>}>
        <GeoMap visits={visits} activities={short && layers.activities ? allActivities : []} paths={short ? shownPaths : []} points={short ? shownPoints : []} homes={homes.data ?? []} locations={[]}
          layers={layers} basemap={basemap} selected={selection} focus={null} onSelect={setSelection} playback={playback && short} />
      </Suspense>
      <aside className="pw-geo-inspector" aria-label="Selected record">
        <h3>Selected</h3>
        <Inspector selection={selection} visits={rows} activities={allActivities} paths={allPaths} points={allPoints} dual={view.dual} />
        <h3>Legend</h3>
        <ul className="pw-geo-legend">{Object.entries(TYPE_COLORS).map(([type, color]) => <li key={type}><i style={{ background: color }} />{type}</li>)}
          <li><i className="pw-geo-line" style={{ background: ACTIVITY_COLOR }} />activity (dashed, start to end)</li><li><i className="pw-geo-ring" />overnight visit (white ring)</li><li><i className="pw-geo-home" />home base</li></ul>
        <ul className="pw-geo-legend">{Object.entries(ALIGNMENT_COLORS).map(([kind, color]) => <li key={kind}><i className="pw-geo-line" style={{ background: color }} />path: {kind.replace("_", " ")}</li>)}</ul>
      </aside>
    </div>
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Table under the map">
      {MAP_TABLES.map(id => <button key={id} type="button" aria-pressed={detail === id} onClick={() => set({ table: id })}>{GEO_TABLE_SPECS[id].button}</button>)}
    </div>
    {detail !== "visits" && !short ? <p className="pw-summary-description">Paths, points and the events table load for windows of {MAX_TRACK_DAYS} days or less.</p> : null}
    {detail === "events" && short && <div className="pw-geo-controls" role="group" aria-label="Kinds of event shown">Show
      {EVENT_KINDS.map(([kind, label]) => <label key={kind} className="pw-geo-check"><input type="checkbox" checked={kinds[kind]} onChange={() => set({ kinds: { ...kinds, [kind]: !kinds[kind] } })} />{label}</label>)}
    </div>}
    <GeoSpecTable table={detail} sha={sha} scope={scope} view={view} set={set} selectable showError={false} />
  </div>;
}

/** Expanded Geo Data module. */
export function GeoModule() {
  const params = useBrowserSearchParams();
  const { view, set, back } = useGeoView();
  const { tab, layers, follow } = view;
  const sources = useGeoSources();
  const sha = params.get("geo_source") || sources.data?.[0]?.sha256 || "";
  const summary = useGeoSummary(sha);
  const choices = useGeoLocationChoices(sha);
  const homes = useGeoHomes();
  const layerChecks = tab === "map" ? <>{(["visits", "activities", "paths", "points"] as Array<keyof GeoLayers>).map(key =>
    <label key={key} className="pw-geo-check"><input type="checkbox" checked={layers[key]} onChange={() => set({ layers: { ...layers, [key]: !layers[key] } })} />{key}</label>)}</> : null;
  const s = summary.data;
  const fallback = useMemo(() => s ? defaultScope(s.first_et, s.last_et) : null, [s]);
  const scopeA = view.scope ?? fallback;
  const scopeB = view.scopeB;
  const write = (prefix: "g_" | "gb_", next: ScopeState | null) => set(prefix === "g_" ? { scope: next } : { scopeB: next });
  const placeNames = useMemo(() => new Map((choices.data ?? []).map(c => [c.loc_key, c.address ?? c.google_place_name ?? c.loc_key])), [choices.data]);
  const queryA = useGeoQuery(sha, scopeA ? toApiScope(scopeA) : null);
  const queryB = useGeoQuery(sha, scopeB && tab === "charts" ? toApiScope(scopeB, { limit: 1 }) : null);
  const dual = useGeoPart<Record<string, number>>(sha, "dual-device", tab === "dual");
  const gaps = useGeoPart<GeoGap[]>(sha, "gaps?which=all&limit=5000", tab === "anomalies");
  const twins = useGeoPart<GeoTwin[]>(sha, "twins?limit=5000", tab === "anomalies");

  if (sources.isPending || summary.isPending) return <SummaryState title="Reading geo data…">Listing the loaded location exports.</SummaryState>;
  if (sources.error || summary.error) return <SummaryState title="Geo database unavailable" error>{geoErrorText(sources.error || summary.error)}</SummaryState>;
  if (!sha || !s || !scopeA) return <SummaryState title="No geo export loaded">No location export has been loaded into the geo database.</SummaryState>;
  const a = queryA.data;
  const spec = GEO_TAB_SPECS.find(t => t.id === tab) ?? GEO_TAB_SPECS[0];
  const here = { backTab: tab, backStart: scopeA.start, backEnd: scopeA.end, backLoc: scopeA.locKeys };
  /** Follow a row (a finding or a visit): one change of view opens its day on the map with the record selected and every
   * event that day listed. The place filter is lifted for that day so everything around the record shows. */
  const followRow = (r: Record<string, unknown>) => {
    const start = String(r.start_et ?? r.depart_et ?? ""), end = String(r.end_et || r.arrive_et || r.start_et || "");
    const what = r.rule ? String(r.rule).replaceAll("_", " ").toLowerCase() : String(r.address ?? r.google_place_name ?? r.place_name ?? (r.to_address ? `trip to ${String(r.to_address)}` : "visit"));
    const picked = r.to_visit ? { kind: "visit" as const, id: String(r.to_visit) }
      : "table" in spec && (GEO_TABLE_SPECS[spec.table] as TableSpec).select === "visit" ? { kind: "visit" as const, id: String(r.id) }
      : r.path ? { kind: "path" as const, id: String(r.path) } : r.activity ? { kind: "activity" as const, id: String(r.activity) } : null;
    set({ follow: { title: `${what} · ${start} – ${end} ET`, ...here }, selection: picked, layers: { ...layers, paths: true, activities: true, points: true },
      scope: { ...scopeA, start: start.slice(0, 10), end: end.slice(0, 10), locKeys: [] }, tab: "map", table: "events" }, { push: true });
  };
  /** List the visits at a place: the scope narrows to that place and the Visits table shows them. */
  const instancesRow = (r: Record<string, unknown>) => set({ follow: { title: `visits at ${String(r.address ?? r.google_place_name ?? r.loc_key)}`, ...here },
    scope: { ...scopeA, locKeys: [String(r.loc_key)] }, tab: "visits" }, { push: true });
  /** List the individual trips behind one row of the trip graph. */
  const legsRow = (r: Record<string, unknown>) => set({ follow: { title: `trips from ${String(r.from_address ?? r.from_place ?? r.from_key)} to ${String(r.to_address ?? r.to_place ?? r.to_key)}`, ...here },
    edge: { from: String(r.from_key), to: String(r.to_key) }, tab: "legs" }, { push: true });
  const goBack = () => { if (follow) back({ scope: { ...scopeA, start: follow.backStart || scopeA.start, end: follow.backEnd || scopeA.end, locKeys: follow.backLoc ?? scopeA.locKeys },
    tab: follow.backTab, table: "visits", selection: null, follow: null, edge: null }); };
  return <div className="pw-module-content pw-geo-module">
    <header className="pw-geo-head">
      <div className="pw-geo-head-title"><strong>{s.subject ?? "Unknown subject"}</strong><span>{s.first_et.slice(0, 10)} to {s.last_et.slice(0, 10)} · Eastern time</span></div>
      <dl className="pw-geo-stats pw-geo-stats--main">
        <div className="pw-geo-stat--visits"><dt>Visits</dt><dd>{s.visits_top_level.toLocaleString()}</dd></div>
        <div className="pw-geo-stat--activities"><dt>Activities</dt><dd>{s.activities.toLocaleString()}</dd></div>
      </dl>
      <dl className="pw-geo-stats">
        <div><dt>Paths</dt><dd>{s.paths.toLocaleString()}</dd></div>
        <div><dt>Points</dt><dd>{s.points.toLocaleString()}</dd></div>
        <div className="pw-geo-wide-only"><dt>Nested visits</dt><dd>{s.visits_nested.toLocaleString()}</dd></div>
        <div className="pw-geo-stat--nights"><dt>Nights away</dt><dd>{queryA.data ? queryA.data.overnights.toLocaleString() : "…"}</dd></div>
      </dl>
      <details className="pw-geo-method"><summary>More</summary><p>{s.visits_nested.toLocaleString()} nested visits (visits inside another visit). {s.visit_method}; times {s.timezone}; {s.crs}</p></details>
    </header>
    {tab !== "accuracy" && <>{/* the Accuracy screen covers the whole record and has its own controls (owner: its own screen and space) */}
    <GeoScopeBar label={scopeB ? "Scope A" : "Scope"} scope={scopeA} onChange={next => write("g_", next)} first={s.first_et} last={s.last_et} choices={choices.data ?? []} homes={homes.data ?? []} extra={layerChecks}
      menu={scopeB ? <button type="button" className="pw-button" onClick={() => write("gb_", null)}>Stop comparing</button>
        : <button type="button" className="pw-button" onClick={() => write("gb_", scopeA)}>Compare with a second scope</button>} />
    <div className="pw-geo-controls">
      <span className="pw-geo-counts" role="status">{queryA.isFetching ? "Reading…" : a ? `${a.total_visits.toLocaleString()} visits at ${a.places} places on ${a.days_with_visits} days · ${a.total_time_hm} · ${a.overnights} overnights · ${a.late_nights} late nights${a.truncated ? " · table shows the first 2,000" : ""}` : ""}</span>
    </div>
    {scopeB && <GeoScopeBar label="Scope B (compared on the charts)" scope={scopeB} onChange={next => write("gb_", next)} first={s.first_et} last={s.last_et} choices={choices.data ?? []} homes={homes.data ?? []} />}
    {queryA.error ? <SummaryState title="Scope read failed" error>{geoErrorText(queryA.error)}</SummaryState> : null}</>}
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Geo Data view">
      {GEO_TAB_SPECS.filter(t => t.id === tab || (!("hidden" in t) && (view.dual || !("dual" in t)))).map(t => <button key={t.id} type="button" aria-pressed={tab === t.id} onClick={() => set({ tab: t.id })}>{t.label}</button>)}
    </div>
    {tab === "map" && <MapTab sha={sha} scope={scopeA} rows={a?.rows ?? []} days={a?.days} error={queryA.error} view={view} set={set}
      onBack={goBack} />}
    {spec.render === "table" && <>{follow ? <p className="pw-geo-follow" role="status"><span><strong>Showing</strong> {follow.title}. Click a row to open that day on the map.</span>
        <button type="button" className="pw-button" onClick={goBack}>Back</button></p>
      : "note" in spec ? <p className="pw-summary-description">{spec.note}</p> : null}
      <GeoSpecTable key={spec.table} table={spec.table} sha={sha} scope={scopeA} view={view} set={set} height={620}
        onRow={"rowAction" in spec ? (spec.rowAction === "instances" ? instancesRow : spec.rowAction === "legs" ? legsRow : followRow) : undefined} /></>}
    {tab === "charts" && (a ? <Suspense fallback={<p className="pw-summary-description">Loading charts…</p>}>
        <GeoScopeCharts a={a} b={scopeB ? queryB.data : undefined} labelA={`Scope A: ${describeScope(scopeA, placeNames)}`} labelB={scopeB ? `Scope B: ${describeScope(scopeB, placeNames)}` : undefined} />
      </Suspense> : <p className="pw-summary-description">Reading the scope…</p>)}
    {tab === "anomalies" && (gaps.error || twins.error ? <SummaryState title="Read failed" error>{geoErrorText(gaps.error || twins.error)}</SummaryState>
      : a && gaps.data && twins.data ? <Suspense fallback={<p className="pw-summary-description">Loading charts…</p>}>
        <GeoAnomalyCharts query={a} gaps={gaps.data.filter(g => g.gap_start_et.slice(0, 10) >= scopeA.start && g.gap_start_et.slice(0, 10) <= scopeA.end)}
          twins={!view.dual ? [] : twins.data.filter(t => t.time_et.slice(0, 10) >= scopeA.start && t.time_et.slice(0, 10) <= scopeA.end)} />
      </Suspense> : <p className="pw-summary-description">Reading gaps and twin fixes…</p>)}
    {tab === "patterns" && <Suspense fallback={<p className="pw-summary-description">Loading the reports…</p>}>
      <GeoPatterns from={easternMidnightUtc(scopeA.start)} to={easternMidnightUtc(addDays(scopeA.end, 1))} label={`${scopeA.start} – ${scopeA.end}`} onDay={followRow} /></Suspense>}
    {tab === "accuracy" && <Suspense fallback={<p className="pw-summary-description">Loading the accuracy check…</p>}><GeoAccuracy /></Suspense>}
    {tab === "dual" && (dual.error ? <SummaryState title="Read failed" error>{geoErrorText(dual.error)}</SummaryState>
      : dual.data ? <div><p className="pw-status">DRAFT — candidate signals, not findings. The dual-device logic is not settled.</p>
        <SummaryFields fields={Object.entries(dual.data).map(([k, v]) => [k.replaceAll("_", " "), String(v)] as [string, string])} /></div>
      : <p className="pw-summary-description">Running the draft tests…</p>)}
  </div>;
}
