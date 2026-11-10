/** Expanded Geo Data module: map with synchronized table and inspector, visited-location analytics, overnights, late
 * night, charts, review findings and the DRAFT dual-device tests, over one loaded export.
 * Inputs: none (the export comes from /api/geo/sources; `geo_source` in the URL picks one when several are loaded).
 * Output: the module. Effects: reads /api/geo only; opening a Google Maps link opens a new tab. Every time is Eastern.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Design: docs/design/workspace-system/03-interactions.md (Geo Data):
 * points, paths and visits defined; map and table selection synchronized; counts distinguish the window from the total.
 */
import { lazy, Suspense, useMemo, useState } from "react";
import { useBrowserSearchParams } from "@/lib/router-compat";
import {
  geoErrorText, useGeoHomes, useGeoLocations, useGeoPart, useGeoSources, useGeoSummary, useGeoWindow,
  type GeoLocationOrder, type GeoLocationStat, type GeoMonthly, type GeoPath, type GeoPoint, type GeoVisit, type GeoWindow,
} from "@/lib/geo-client";
import { SummaryFields, SummaryState } from "../workspace-summary";
import { GeoGrid, type GeoColumn } from "./geo-grid";
import { ALIGNMENT_COLORS, TYPE_COLORS, type Basemap, type GeoLayers, type GeoSelection } from "./geo-colors";
import "./geo.css";

const GeoMap = lazy(() => import("./geo-map").then(m => ({ default: m.GeoMap })));
const GeoCharts = lazy(() => import("./geo-charts").then(m => ({ default: m.GeoCharts })));

type Tab = "map" | "locations" | "overnights" | "late" | "charts" | "review" | "dual";
const TABS: Array<[Tab, string]> = [["map", "Map"], ["locations", "Visited locations"], ["overnights", "Overnights"], ["late", "Late night"], ["charts", "Charts"], ["review", "Review"], ["dual", "Dual-device (DRAFT)"]];
type Span = "day" | "week" | "month";

/** Eastern "YYYY-MM-DD" -> the UTC instant of that Eastern midnight is not needed: windows are sent as UTC days with a
 * 5-hour pad so an Eastern day is never cut; rows are labelled with their own Eastern times. */
function addDays(day: string, n: number): string {
  const d = new Date(`${day}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10);
}
function spanDays(span: Span): number { return span === "day" ? 1 : span === "week" ? 7 : 31; }
function toUtcWindow(start: string, span: Span): [string, string] {
  return [`${start}T05:00:00Z`, `${addDays(start, spanDays(span))}T05:00:00Z`];
}

const link = (label: string, href?: string | null) => href ? <a href={href} target="_blank" rel="noopener noreferrer">{label}</a> : "—";

const visitColumns: GeoColumn<GeoVisit>[] = [
  { id: "start", title: "Start (ET)", width: 160, value: v => v.start_et }, { id: "end", title: "End (ET)", width: 160, value: v => v.end_et },
  { id: "dur", title: "Duration", width: 90, value: v => v.duration_hm }, { id: "type", title: "Type", width: 120, value: v => v.type },
  { id: "gname", title: "Google place", width: 200, value: v => v.google_place_name }, { id: "addr", title: "Address", width: 260, grow: 1, value: v => v.address },
  { id: "pname", title: "Place name", width: 170, value: v => v.place_name }, { id: "night", title: "Overnight", width: 85, value: v => v.overnight ? "yes" : "" },
  { id: "home", title: "At home", width: 75, value: v => v.at_home ? "yes" : "" }, { id: "homemi", title: "Home mi", width: 75, value: v => v.home_distance_mi },
  { id: "gmap", title: "Google place link", width: 130, value: () => "Google place", link: v => v.google_place_url },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: v => v.map_link },
];
const locationColumns: GeoColumn<GeoLocationStat>[] = [
  { id: "gname", title: "Google place", width: 210, value: l => l.google_place_name }, { id: "addr", title: "Address", width: 250, grow: 1, value: l => l.address },
  { id: "pname", title: "Place name", width: 160, value: l => l.place_name }, { id: "type", title: "Type", width: 110, value: l => l.top_type },
  { id: "visits", title: "Visits", width: 70, value: l => l.visits }, { id: "days", title: "Days", width: 65, value: l => l.days },
  { id: "first", title: "First visit (ET)", width: 160, value: l => l.first_visit }, { id: "last", title: "Last visit (ET)", width: 160, value: l => l.last_visit },
  { id: "span", title: "Span days", width: 85, value: l => l.span_days }, { id: "gap", title: "Longest gap days", width: 120, value: l => l.longest_gap_days },
  { id: "total", title: "Total time", width: 100, value: l => l.total_hm }, { id: "avg", title: "Avg stay", width: 85, value: l => l.avg_hm },
  { id: "median", title: "Median stay", width: 95, value: l => l.median_hm }, { id: "longest", title: "Longest", width: 85, value: l => l.longest_hm },
  { id: "longon", title: "Longest on (ET)", width: 160, value: l => l.longest_on }, { id: "shortest", title: "Shortest", width: 80, value: l => l.shortest_hm },
  { id: "on", title: "Overnights", width: 90, value: l => l.overnights }, { id: "onp", title: "Overnight %", width: 95, value: l => l.overnight_pct },
  { id: "ln", title: "Late nights", width: 90, value: l => l.late_nights }, { id: "lnp", title: "Late-night %", width: 100, value: l => l.late_night_pct },
  { id: "wk", title: "Weekend %", width: 90, value: l => l.weekend_pct }, { id: "hp", title: "At home %", width: 85, value: l => l.at_home_pct },
  { id: "hmi", title: "Avg home mi", width: 95, value: l => l.avg_home_mi }, { id: "ea", title: "Earliest arrival", width: 115, value: l => l.earliest_arrival },
  { id: "la", title: "Latest arrival", width: 105, value: l => l.latest_arrival }, { id: "ed", title: "Earliest departure", width: 130, value: l => l.earliest_departure },
  { id: "ld", title: "Latest departure", width: 120, value: l => l.latest_departure }, { id: "ph", title: "Peak hour", width: 80, value: l => l.peak_hour },
  { id: "tw", title: "Top weekday", width: 105, value: l => l.top_weekday }, { id: "months", title: "Months active", width: 105, value: l => l.months_active },
  { id: "dd", title: "DRAFT off-visit points", width: 150, value: l => l.dd_off_visit_points },
  { id: "gmap", title: "Google place link", width: 130, value: () => "Google place", link: l => l.google_place_url },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: l => l.map_link },
];

type Night = { id?: string; start_et: string; end_et: string; duration_hm: string; type?: string; address?: string; place_name?: string; google_place_name?: string; google_place_url?: string; map_link?: string; home_address?: string; home_distance_mi?: number; at_home?: boolean; of: string };
const nightColumns: GeoColumn<Night & { id: string }>[] = [
  { id: "start", title: "Start (ET)", width: 160, value: r => r.start_et }, { id: "end", title: "End (ET)", width: 160, value: r => r.end_et },
  { id: "dur", title: "Duration", width: 90, value: r => r.duration_hm }, { id: "type", title: "Type", width: 120, value: r => r.type },
  { id: "gname", title: "Google place", width: 200, value: r => r.google_place_name }, { id: "addr", title: "Address", width: 260, grow: 1, value: r => r.address },
  { id: "home", title: "At home", width: 75, value: r => r.at_home ? "yes" : "" }, { id: "homemi", title: "Home mi", width: 75, value: r => r.home_distance_mi },
  { id: "homeaddr", title: "Home in effect", width: 230, value: r => r.home_address },
  { id: "gmap", title: "Google place link", width: 130, value: () => "Google place", link: r => r.google_place_url },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: r => r.map_link },
];

/** Inspector for the selected record: every label, both links, method notes. */
function Inspector({ selection, visits, paths, points }: { selection: GeoSelection; visits: GeoVisit[]; paths: GeoPath[]; points: GeoPoint[] }) {
  if (!selection) return <p className="pw-summary-description">Select a visit, path or point on the map or in the table.</p>;
  if (selection.kind === "visit") {
    const v = visits.find(row => row.id === selection.id);
    if (!v) return <p className="pw-summary-description">That visit is outside the loaded window.</p>;
    return <SummaryFields fields={[["Visit", `${v.start_et} – ${v.end_et} ET`], ["Duration", v.duration_hm], ["Type (Google)", v.type ?? "—"],
      ["Address", v.address ?? "—"], ["Place name", v.place_name ?? "—"], ["Google place", v.google_place_name ?? "—"], ["Google address", v.google_address ?? "—"],
      ["Google place link", link("Open Google place", v.google_place_url)], ["Maps link", link("Open in Google Maps", v.map_link)],
      ["Overnight", v.overnight ? "yes" : "no"], ["At home", v.at_home ? `yes (${v.home_address})` : v.home_address ? `no — ${v.home_distance_mi} mi from ${v.home_address}` : "no home in effect"],
      ["Radar match", v.radar_match ?? "—"], ["To Radar request", (v.radar_request_m !== null && v.radar_request_m !== undefined) ? `${v.radar_request_m} m` : "—"], ["To Radar answer", (v.radar_answer_m !== null && v.radar_answer_m !== undefined) ? `${v.radar_answer_m} m` : "—"],
      ["Method", "Source-supplied visit (Google Timeline); not inferred"], ["Record", v.id]]} />;
  }
  if (selection.kind === "path") {
    const p = paths.find(row => row.id === selection.id);
    if (!p) return <p className="pw-summary-description">That path is outside the loaded window.</p>;
    return <SummaryFields fields={[["Path", `${p.start_et} – ${p.end_et} ET`], ["Duration", p.duration_hm], ["Points", String(p.point_count)], ["Miles (point to point)", String(p.distance_mi)],
      ["Alignment with activities", p.alignment ?? "—"], ["Note", "One Google array; no travel is implied between sparse points."], ["Record", p.id]]} />;
  }
  if (selection.kind === "point") {
    const p = points.find(row => row.id === selection.id);
    if (!p) return <p className="pw-summary-description">That point is outside the loaded window.</p>;
    return <SummaryFields fields={[["Point", `${p.time_et} ET`], ["Address", p.address ?? "—"], ["Place name", p.place_name ?? "—"], ["Maps link", link("Open in Google Maps", p.map_link)],
      ["Since previous", p.gap_prev_hm ?? "—"], ["Step", (p.step_mi !== null && p.step_mi !== undefined) ? `${p.step_mi} mi` : "—"], ["Radar match", p.radar_match ?? "—"],
      ["To Radar request", (p.radar_request_m !== null && p.radar_request_m !== undefined) ? `${p.radar_request_m} m` : "—"], ["To Radar answer", (p.radar_answer_m !== null && p.radar_answer_m !== undefined) ? `${p.radar_answer_m} m` : "—"], ["Record", p.id]]} />;
  }
  return <SummaryFields fields={[["Selected", selection.id]]} />;
}

/** The map tab: window controls, layer switches, map, inspector and the visits table, all on one selection. */
function MapTab({ sha, first, last, locations }: { sha: string; first: string; last: string; locations: GeoLocationStat[] }) {
  const [start, setStart] = useState(() => addDays(last.slice(0, 10), -30));
  const [span, setSpan] = useState<Span>("month");
  const [from, to] = toUtcWindow(start, span);
  const [layers, setLayers] = useState<GeoLayers>({ visits: true, paths: true, points: false, homes: true, heat: false });
  const [basemap, setBasemap] = useState<Basemap>("carto-dark");
  const [playback, setPlayback] = useState(false);
  const [selection, setSelection] = useState<GeoSelection>(null);
  const visits = useGeoWindow<GeoVisit>(sha, "visits", from, to, 2000);
  const paths = useGeoWindow<GeoPath>(sha, "paths", from, to, 1000, layers.paths || playback);
  const points = useGeoWindow<GeoPoint>(sha, "points", from, to, 5000, layers.points || layers.heat);
  const homes = useGeoHomes();
  const counts = (label: string, w?: GeoWindow<unknown>) => w ? `${label}: ${w.rows.length.toLocaleString()}${w.truncated ? ` of ${w.total_in_window.toLocaleString()} (cut at ${w.limit})` : ""}` : `${label}: …`;
  const toggle = (key: keyof GeoLayers) => setLayers(current => ({ ...current, [key]: !current[key] }));
  const error = visits.error || paths.error || points.error || homes.error;
  return <div className="pw-geo-maptab">
    <div className="pw-geo-controls" role="group" aria-label="Map window and layers">
      <label>From (ET) <input type="date" value={start} min={first.slice(0, 10)} max={last.slice(0, 10)} onChange={e => e.target.value && setStart(e.target.value)} /></label>
      <div className="pw-summary-tabs" role="group" aria-label="Window length">{(["day", "week", "month"] as Span[]).map(s => <button key={s} type="button" aria-pressed={span === s} onClick={() => setSpan(s)}>{s}</button>)}</div>
      <button type="button" className="pw-button" onClick={() => setStart(addDays(start, -spanDays(span)))}>◀ Earlier</button>
      <button type="button" className="pw-button" onClick={() => setStart(addDays(start, spanDays(span)))}>Later ▶</button>
      <span className="pw-geo-sep" />
      {(["visits", "paths", "points", "homes", "heat"] as Array<keyof GeoLayers>).map(key => <label key={key} className="pw-geo-check"><input type="checkbox" checked={layers[key]} onChange={() => toggle(key)} />{key === "heat" ? "heatmap" : key}</label>)}
      <label className="pw-geo-check"><input type="checkbox" checked={playback} onChange={() => setPlayback(!playback)} />play by day</label>
      <label>Basemap <select value={basemap} onChange={e => setBasemap(e.target.value as Basemap)}><option value="carto-dark">Carto dark</option><option value="carto-light">Carto light</option></select></label>
    </div>
    <p className="pw-geo-counts" role="status">{counts("Visits", visits.data)} · {counts("Paths", paths.data)} · {layers.points || layers.heat ? counts("Points", points.data) : "Points: off"} · window {start} + {span} (Eastern)</p>
    {error && <SummaryState title="Geo read failed" error>{geoErrorText(error)}</SummaryState>}
    <div className="pw-geo-split">
      <Suspense fallback={<div className="pw-geo-map"><p className="pw-geo-map-state">Loading map…</p></div>}>
        <GeoMap visits={visits.data?.rows ?? []} paths={paths.data?.rows ?? []} points={points.data?.rows ?? []} homes={homes.data ?? []} locations={locations}
          layers={layers} basemap={basemap} selected={selection} focus={null} onSelect={setSelection} playback={playback} />
      </Suspense>
      <aside className="pw-geo-inspector" aria-label="Selected record">
        <h3>Selected</h3>
        <Inspector selection={selection} visits={visits.data?.rows ?? []} paths={paths.data?.rows ?? []} points={points.data?.rows ?? []} />
        <h3>Legend</h3>
        <ul className="pw-geo-legend">{Object.entries(TYPE_COLORS).map(([type, color]) => <li key={type}><i style={{ background: color }} />{type}</li>)}
          <li><i className="pw-geo-ring" />overnight visit (white ring)</li><li><i className="pw-geo-home" />home base</li></ul>
        <ul className="pw-geo-legend">{Object.entries(ALIGNMENT_COLORS).map(([kind, color]) => <li key={kind}><i className="pw-geo-line" style={{ background: color }} />path: {kind.replace("_", " ")}</li>)}</ul>
      </aside>
    </div>
    <GeoGrid label="visits in this window" fileName={`visits-${start}-${span}.csv`} rows={visits.data?.rows ?? []} columns={visitColumns}
      selectedId={selection?.kind === "visit" ? selection.id : null} onSelect={row => setSelection({ kind: "visit", id: row.id })} />
  </div>;
}

/** Expanded Geo Data module. */
export function GeoModule() {
  const params = useBrowserSearchParams();
  const sources = useGeoSources();
  const sha = params.get("geo_source") || sources.data?.[0]?.sha256 || "";
  const summary = useGeoSummary(sha);
  const [tab, setTab] = useState<Tab>("map");
  const [order, setOrder] = useState<GeoLocationOrder>("visits");
  const locations = useGeoLocations(sha, order);
  const monthly = useGeoPart<GeoMonthly>(sha, "monthly", tab === "charts");
  const grid = useGeoPart<Array<{ weekday: string; hour: number; n: number }>>(sha, "hour-grid", tab === "charts");
  const overnights = useGeoPart<Night[]>(sha, "overnights", tab === "overnights");
  const late = useGeoPart<Array<Night & { kind: string }>>(sha, "late-night", tab === "late");
  const review = useGeoPart<Array<{ id: string; rule: string; start_et: string; end_et: string; duration_hm: string; detail?: unknown }>>(sha, "review", tab === "review");
  const dual = useGeoPart<Record<string, number>>(sha, "dual-device", tab === "dual");
  const withIds = useMemo(() => (rows?: Night[]) => (rows ?? []).map((r, i) => ({ ...r, id: r.of ?? String(i) })), []);

  if (sources.isPending) return <SummaryState title="Reading geo exports…">Listing the loaded location exports.</SummaryState>;
  if (sources.error) return <SummaryState title="Geo database unavailable" error>{geoErrorText(sources.error)}</SummaryState>;
  if (!sha) return <SummaryState title="No geo export loaded">No location export has been loaded into the geo database.</SummaryState>;
  const s = summary.data;
  return <div className="pw-module-content pw-geo-module">
    {s && <SummaryFields fields={[["Export", `${s.subject ?? "Unknown subject"} · ${s.first_et} – ${s.last_et} ET`],
      ["Points · paths · visits", `${s.points.toLocaleString()} points · ${s.paths.toLocaleString()} paths · ${s.visits_top_level.toLocaleString()} visits (+${s.visits_nested} nested) · ${s.activities.toLocaleString()} activities`],
      ["Enrichment", `${s.visits_with_address.toLocaleString()} visits with an address · ${s.visits_with_google_place.toLocaleString()} with a Google place · ${s.points_with_address.toLocaleString()} points with an address`],
      ["Method", s.visit_method], ["Times", s.timezone], ["Coordinates", s.crs]]} />}
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Geo Data view">
      {TABS.map(([id, label]) => <button key={id} type="button" aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}
    </div>
    {tab === "map" && s && <MapTab sha={sha} first={s.first_et} last={s.last_et} locations={locations.data ?? []} />}
    {tab === "locations" && <>
      <div className="pw-geo-controls"><label>Order by <select value={order} onChange={e => setOrder(e.target.value as GeoLocationOrder)}>
        <option value="visits">most visits</option><option value="overnights">most overnights</option><option value="late_nights">most late nights</option>
        <option value="time">most time</option><option value="recent">most recent</option></select></label>
        <span className="pw-summary-description">One row per visited location (Google place, else Radar address); top-level visits; stored table geo_location_stats.</span></div>
      {locations.error ? <SummaryState title="Read failed" error>{geoErrorText(locations.error)}</SummaryState>
        : <GeoGrid label="visited locations" fileName={`visited-locations-${order}.csv`} rows={locations.data ?? []} columns={locationColumns} height={620} />}
    </>}
    {tab === "overnights" && (overnights.error ? <SummaryState title="Read failed" error>{geoErrorText(overnights.error)}</SummaryState>
      : <GeoGrid label="overnight visits" fileName="overnights.csv" rows={withIds(overnights.data)} columns={nightColumns} height={620} />)}
    {tab === "late" && (late.error ? <SummaryState title="Read failed" error>{geoErrorText(late.error)}</SummaryState>
      : <GeoGrid label="late-night visits and activities (23:00–04:59 ET)" fileName="late-night.csv" rows={withIds(late.data)} columns={nightColumns} height={620} />)}
    {tab === "charts" && (monthly.data && grid.data ? <Suspense fallback={<p className="pw-summary-description">Loading charts…</p>}><GeoCharts monthly={monthly.data} grid={grid.data} /></Suspense>
      : monthly.error || grid.error ? <SummaryState title="Read failed" error>{geoErrorText(monthly.error || grid.error)}</SummaryState>
      : <p className="pw-summary-description">Loading monthly series…</p>)}
    {tab === "review" && (review.error ? <SummaryState title="Read failed" error>{geoErrorText(review.error)}</SummaryState>
      : <GeoGrid label="open review findings" fileName="review.csv" rows={review.data ?? []} height={620} columns={[
        { id: "rule", title: "Rule", width: 200, value: r => r.rule }, { id: "start", title: "Start (ET)", width: 160, value: r => r.start_et },
        { id: "end", title: "End (ET)", width: 160, value: r => r.end_et }, { id: "dur", title: "Duration", width: 90, value: r => r.duration_hm },
        { id: "detail", title: "Detail", width: 400, grow: 1, value: r => r.detail ? JSON.stringify(r.detail) : "" }]} />)}
    {tab === "dual" && (dual.error ? <SummaryState title="Read failed" error>{geoErrorText(dual.error)}</SummaryState>
      : dual.data ? <div><p className="pw-status">DRAFT — candidate signals, not findings. The dual-device logic is not settled.</p>
        <SummaryFields fields={Object.entries(dual.data).map(([k, v]) => [k.replaceAll("_", " "), String(v)] as [string, string])} /></div>
      : <p className="pw-summary-description">Running the draft tests…</p>)}
  </div>;
}
