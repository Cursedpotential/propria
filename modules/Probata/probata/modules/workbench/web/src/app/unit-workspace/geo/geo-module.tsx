/** Expanded Geo Data module. One scope bar (time, arrival hours, weekdays, places by real address, radius, home/away, types,
 * stay length, overnight or late-night only) drives every view: the map with its inspector and visit table, the visits,
 * places-in-scope, overnight and late-night tables, and the charts; a second scope can be compared on the charts.
 * The scope lives in the URL (g_* for A, gb_* for B), so a view can be bookmarked. Every time shown is Eastern.
 * Inputs: none (`geo_source` in the URL picks an export when several are loaded). Effects: reads /api/geo only; opening a
 * Google Maps link opens a new tab.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Owner 09:58 / 10:04: configurable context for the map, tables and charts.
 */
import { lazy, Suspense, useMemo, useState } from "react";
import { useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import {
  geoErrorText, useGeoEvents, useGeoHomes, useGeoLocationChoices, useGeoLocations, useGeoPart, useGeoQuery, useGeoSources, useGeoSummary, useGeoWindow,
  type GeoActivity, type GeoEvent, type GeoGap, type GeoTwin, type GeoLocationStat, type GeoPath, type GeoPoint, type GeoQueryRow, type GeoVisit, type GeoWindow,
} from "@/lib/geo-client";
import { SummaryFields, SummaryState } from "../workspace-summary";
import { GeoGrid, type GeoColumn } from "./geo-grid";
import { ACTIVITY_COLOR, ALIGNMENT_COLORS, TYPE_COLORS, type Basemap, type GeoLayers, type GeoSelection } from "./geo-colors";
import { GeoScopeBar } from "./geo-scope-bar";
import { defaultScope, describeScope, scopeFromParams, scopeToParams, spanDays, toApiScope, easternMidnightUtc, addDays, type ScopeState } from "./geo-scope";
import "./geo.css";

const GeoMap = lazy(() => import("./geo-map").then(m => ({ default: m.GeoMap })));
const GeoAnomalyCharts = lazy(() => import("./geo-anomaly-charts").then(m => ({ default: m.GeoAnomalyCharts })));
const GeoScopeCharts = lazy(() => import("./geo-scope-charts").then(m => ({ default: m.GeoScopeCharts })));

type Tab = "map" | "visits" | "places" | "overnights" | "late" | "locations" | "charts" | "anomalies" | "review" | "dual";
const TABS: Array<[Tab, string]> = [["map", "Map"], ["visits", "Visits"], ["places", "Places in scope"], ["overnights", "Overnights"], ["late", "Late night"],
  ["charts", "Charts"], ["anomalies", "Anomalies"], ["locations", "All visited locations"], ["review", "Review"], ["dual", "Dual-device (DRAFT)"]];
const MAX_TRACK_DAYS = 92;

const link = (label: string, href?: string | null) => href ? <a href={href} target="_blank" rel="noopener noreferrer">{label}</a> : "—";
const has = <T,>(v: T | null | undefined): v is T => v !== null && v !== undefined;

const visitColumns: GeoColumn<GeoQueryRow>[] = [
  { id: "start", title: "Start (ET)", width: 160, value: v => v.start_et }, { id: "end", title: "End (ET)", width: 160, value: v => v.end_et },
  { id: "dur", title: "Stay", width: 85, value: v => v.duration_hm }, { id: "wd", title: "Weekday", width: 95, value: v => v.weekday },
  { id: "addr", title: "Address", width: 260, grow: 1, value: v => v.address }, { id: "gname", title: "Google place", width: 200, value: v => v.google_place_name },
  { id: "pname", title: "Place name", width: 160, value: v => v.place_name }, { id: "type", title: "Type", width: 120, value: v => v.type },
  { id: "night", title: "Overnight", width: 85, value: v => v.overnight ? "yes" : "" }, { id: "late", title: "Late night", width: 85, value: v => v.late ? "yes" : "" },
  { id: "nevent", title: "Night event", width: 95, value: v => v.night_event ? "yes" : "" }, { id: "lstart", title: "Late start", width: 85, value: v => v.late_start ? "yes" : "" },
  { id: "home", title: "At home", width: 75, value: v => v.at_home ? "yes" : "" }, { id: "homemi", title: "Home mi", width: 75, value: v => v.home_distance_mi },
  { id: "gmap", title: "Google place link", width: 130, value: () => "Google place", link: v => v.google_place_url },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: v => v.map_link },
];
const yes = (v?: boolean | null) => v ? "yes" : "";
const activityColumns: GeoColumn<GeoActivity>[] = [
  { id: "start", title: "Start (ET)", width: 160, value: a => a.start_et }, { id: "end", title: "End (ET)", width: 160, value: a => a.end_et },
  { id: "dur", title: "Duration", width: 90, value: a => a.duration_hm }, { id: "type", title: "Type", width: 150, value: a => a.type ?? a.raw_type },
  { id: "mi", title: "Miles", width: 70, value: a => a.distance_mi },
  { id: "fplace", title: "From place", width: 170, value: a => a.start_place_name }, { id: "faddr", title: "From address", width: 250, grow: 1, value: a => a.start_address },
  { id: "tplace", title: "To place", width: 170, value: a => a.end_place_name }, { id: "taddr", title: "To address", width: 250, grow: 1, value: a => a.end_address },
  { id: "pts", title: "Route points", width: 100, value: a => a.route_points }, { id: "night", title: "Overnight", width: 85, value: a => yes(a.overnight) },
  { id: "fmap", title: "From map", width: 95, value: () => "Open map", link: a => a.start_map_link }, { id: "tmap", title: "To map", width: 95, value: () => "Open map", link: a => a.end_map_link },
];
const pathColumns: GeoColumn<GeoPath>[] = [
  { id: "code", title: "ID", width: 150, value: p => p.code }, { id: "start", title: "Start (ET)", width: 160, value: p => p.start_et },
  { id: "end", title: "End (ET)", width: 160, value: p => p.end_et }, { id: "dur", title: "Duration", width: 90, value: p => p.duration_hm },
  { id: "pts", title: "Points", width: 70, value: p => p.point_count }, { id: "noise", title: "Noise points", width: 100, value: p => p.noise_points },
  { id: "mi", title: "Miles (point to point)", width: 150, value: p => p.distance_mi }, { id: "align", title: "Alignment with activities", width: 180, grow: 1, value: p => p.alignment },
];
const pointColumns: GeoColumn<GeoPoint>[] = [
  { id: "code", title: "ID", width: 170, value: p => p.code }, { id: "time", title: "Time (ET)", width: 160, value: p => p.time_et },
  { id: "addr", title: "Address", width: 260, grow: 1, value: p => p.address }, { id: "pname", title: "Place name", width: 170, value: p => p.place_name },
  { id: "gap", title: "Since previous", width: 110, value: p => p.gap_prev_hm }, { id: "step", title: "Step mi", width: 80, value: p => p.step_mi },
  { id: "noise", title: "Noise", width: 150, value: p => p.noise_reason ?? "" }, { id: "twin", title: "Twin m", width: 75, value: p => p.twin_m },
  { id: "flip", title: "Flip", width: 60, value: p => yes(p.flip) }, { id: "lat", title: "Lat", width: 95, value: p => p.lat }, { id: "lng", title: "Lng", width: 95, value: p => p.lng },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: p => p.map_link },
];
const eventColumns: GeoColumn<GeoEvent>[] = [
  { id: "code", title: "ID", width: 150, value: e => e.code ?? e.id }, { id: "kind", title: "Kind", width: 75, value: e => e.kind },
  { id: "date", title: "Date", width: 100, value: e => e.date_local }, { id: "wd", title: "Weekday", width: 95, value: e => e.weekday },
  { id: "start", title: "Start (ET)", width: 160, value: e => e.start_et }, { id: "end", title: "End (ET)", width: 160, value: e => e.end_et },
  { id: "dur", title: "Duration", width: 90, value: e => e.duration_hm },
  { id: "fplace", title: "From place", width: 170, value: e => e.from_place }, { id: "faddr", title: "From address", width: 240, value: e => e.from_address },
  { id: "place", title: "Place", width: 170, value: e => e.place_name }, { id: "addr", title: "Address", width: 260, grow: 1, value: e => e.address },
  { id: "gname", title: "Google place", width: 190, value: e => e.google_place }, { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: e => e.map_link },
  { id: "mi", title: "Miles", width: 70, value: e => e.distance_mi }, { id: "type", title: "Type", width: 130, value: e => e.type },
  { id: "home", title: "At home", width: 75, value: e => yes(e.at_home) }, { id: "nevent", title: "Night event", width: 95, value: e => yes(e.night_event) },
  { id: "night", title: "Overnight", width: 85, value: e => yes(e.overnight) }, { id: "late", title: "Late night", width: 85, value: e => yes(e.late_night) },
  { id: "lstart", title: "Late start", width: 85, value: e => yes(e.late_start) }, { id: "gapnext", title: "Gap to next", width: 100, value: e => e.gap_to_next_hm },
  { id: "next", title: "Next event", width: 150, value: e => e.next_event }, { id: "moved", title: "Gap moved", width: 90, value: e => yes(e.gap_moved) },
  { id: "pts", title: "Points", width: 70, value: e => e.points }, { id: "twins", title: "Twin points", width: 95, value: e => e.twin_points },
  { id: "flips", title: "Flip points", width: 90, value: e => e.flip_points }, { id: "noisep", title: "Noise points", width: 100, value: e => e.noise_points },
];
type Detail = "visits" | "activities" | "paths" | "points" | "events";
type EventKind = GeoEvent["kind"];
const EVENT_KINDS: Array<[EventKind, string]> = [["visit", "visits"], ["activity", "activities"], ["path", "paths"], ["gap", "gaps"]];
const DETAILS: Array<[Detail, string]> = [["visits", "Visits"], ["activities", "Activities"], ["paths", "Paths"], ["points", "Points"], ["events", "All events"]];

type PlaceRow = { id: string; loc_key: string; visits: number; total_hm: string; overnights: number; late_nights: number; address?: string | null; google_place_name?: string | null; map_link?: string | null };
const placeColumns: GeoColumn<PlaceRow>[] = [
  { id: "addr", title: "Address", width: 300, grow: 1, value: p => p.address }, { id: "gname", title: "Google place", width: 220, value: p => p.google_place_name },
  { id: "visits", title: "Visits", width: 80, value: p => p.visits }, { id: "time", title: "Time", width: 100, value: p => p.total_hm },
  { id: "on", title: "Overnights", width: 95, value: p => p.overnights }, { id: "ln", title: "Late nights", width: 95, value: p => p.late_nights },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: p => p.map_link },
];
const locationColumns: GeoColumn<GeoLocationStat>[] = [
  { id: "addr", title: "Address", width: 250, grow: 1, value: l => l.address }, { id: "gname", title: "Google place", width: 210, value: l => l.google_place_name },
  { id: "type", title: "Type", width: 110, value: l => l.top_type }, { id: "visits", title: "Visits", width: 70, value: l => l.visits }, { id: "days", title: "Days", width: 65, value: l => l.days },
  { id: "first", title: "First visit (ET)", width: 160, value: l => l.first_visit }, { id: "last", title: "Last visit (ET)", width: 160, value: l => l.last_visit },
  { id: "gap", title: "Longest gap days", width: 120, value: l => l.longest_gap_days }, { id: "total", title: "Total time", width: 100, value: l => l.total_hm },
  { id: "avg", title: "Avg stay", width: 85, value: l => l.avg_hm }, { id: "median", title: "Median stay", width: 95, value: l => l.median_hm },
  { id: "longest", title: "Longest", width: 85, value: l => l.longest_hm }, { id: "longon", title: "Longest on (ET)", width: 160, value: l => l.longest_on },
  { id: "shortest", title: "Shortest", width: 80, value: l => l.shortest_hm }, { id: "on", title: "Overnights", width: 90, value: l => l.overnights },
  { id: "onp", title: "Overnight %", width: 95, value: l => l.overnight_pct }, { id: "ln", title: "Late nights", width: 90, value: l => l.late_nights },
  { id: "lnp", title: "Late-night %", width: 100, value: l => l.late_night_pct }, { id: "wk", title: "Weekend %", width: 90, value: l => l.weekend_pct },
  { id: "hp", title: "At home %", width: 85, value: l => l.at_home_pct }, { id: "hmi", title: "Avg home mi", width: 95, value: l => l.avg_home_mi },
  { id: "ea", title: "Earliest arrival", width: 115, value: l => l.earliest_arrival }, { id: "la", title: "Latest arrival", width: 105, value: l => l.latest_arrival },
  { id: "ph", title: "Peak hour", width: 80, value: l => l.peak_hour }, { id: "tw", title: "Top weekday", width: 105, value: l => l.top_weekday },
  { id: "dd", title: "DRAFT off-visit points", width: 150, value: l => l.dd_off_visit_points },
  { id: "gmap", title: "Google place link", width: 130, value: () => "Google place", link: l => l.google_place_url },
  { id: "map", title: "Maps link", width: 100, value: () => "Open map", link: l => l.map_link },
];

/** Inspector for the selected record: every label, both links, method notes. */
function Inspector({ selection, visits, activities, paths, points }: { selection: GeoSelection; visits: GeoQueryRow[]; activities: GeoActivity[]; paths: GeoPath[]; points: GeoPoint[] }) {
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
      ["Twin (both phones)", has(p.twin_m) ? `${p.twin_m} m from the previous fix` : "no"], ["Flip (other phone)", p.flip ? "yes" : "no"], ["Address", p.address ?? "—"], ["Place name", p.place_name ?? "—"], ["Maps link", link("Open in Google Maps", p.map_link)],
      ["Since previous", p.gap_prev_hm ?? "—"], ["Step", has(p.step_mi) ? `${p.step_mi} mi` : "—"], ["Radar match", p.radar_match ?? "—"],
      ["To Radar request", has(p.radar_request_m) ? `${p.radar_request_m} m` : "—"], ["To Radar answer", has(p.radar_answer_m) ? `${p.radar_answer_m} m` : "—"], ["Record", p.id]]} />;
  }
  return <SummaryFields fields={[["Selected", selection.id]]} />;
}

/** The map tab: the scope's visits, plus paths and points when the window is short enough to draw them. */
/** A finding being followed: the work surface opens on its day with the record selected and every event around it listed. */
interface Follow { key: string; title: string; selection: GeoSelection; back: { tab: Tab; scope: ScopeState } }

function MapTab({ sha, scope, rows, error, layers, setLayers, follow, onBack }: { sha: string; scope: ScopeState; rows: GeoQueryRow[]; error: unknown; layers: GeoLayers;
  setLayers: (update: (current: GeoLayers) => GeoLayers) => void; follow: Follow | null; onBack: () => void }) {
  const [kinds, setKinds] = useState<Record<EventKind, boolean>>({ visit: true, activity: true, path: true, gap: true });
  const [basemap, setBasemap] = useState<Basemap>("carto-dark");
  const [playback, setPlayback] = useState(false);
  const [selection, setSelection] = useState<GeoSelection>(follow?.selection ?? null);
  const [hideNoise, setHideNoise] = useState(true);
  const [radius, setRadius] = useState(150);
  const [detail, setDetail] = useState<Detail>(follow ? "events" : "visits");
  const short = spanDays(scope) <= MAX_TRACK_DAYS;
  const from = easternMidnightUtc(scope.start), to = easternMidnightUtc(addDays(scope.end, 1));
  const paths = useGeoWindow<GeoPath>(sha, "paths", from, to, 2000, short && (layers.paths || playback));
  const points = useGeoWindow<GeoPoint>(sha, "points", from, to, 5000, short && (layers.points || layers.heat || detail === "points"));
  const activities = useGeoWindow<GeoActivity>(sha, "activities", from, to, 2000, short && (layers.activities || detail === "activities"));
  const allActivities = useMemo(() => activities.data?.rows ?? [], [activities.data]);
  const events = useGeoEvents(sha, from, to, 5000, short && detail === "events");
  const allPaths = useMemo(() => paths.data?.rows ?? [], [paths.data]);
  const allPoints = useMemo(() => points.data?.rows ?? [], [points.data]);
  // Noise is a switch with an adjustable radius (owner 2026-11-10): a point is noise when its noise_m (the radius at which
  // it joins its stay; 0 for an exact copy) is within the radius. Hidden, never removed; twins and flips are not noise.
  const isNoise = (m: number | null | undefined, flagged: boolean | undefined) => m === undefined ? !!flagged : m !== null && m <= radius;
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
  const counts = (label: string, w?: GeoWindow<unknown>) => !short ? `${label}: off for windows over ${MAX_TRACK_DAYS} days` : w ? `${label}: ${w.rows.length.toLocaleString()}${w.truncated ? ` of ${w.total_in_window.toLocaleString()} (cut at ${w.limit})` : ""}` : `${label}: …`;
  const toggle = (key: keyof GeoLayers) => setLayers(current => ({ ...current, [key]: !current[key] }));
  const readError = error || paths.error || points.error || homes.error || events.error || activities.error;
  const shownEvents = useMemo(() => (events.data ?? []).filter(e => kinds[e.kind]), [events.data, kinds]);
  return <div className="pw-geo-maptab">
    {follow && <p className="pw-geo-follow" role="status"><span><strong>Following</strong> {follow.title}. The map and the table below show everything recorded that day; the record is selected on the right.</span>
      <button type="button" className="pw-button" onClick={onBack}>Back to the list</button></p>}
    <div className="pw-geo-controls pw-geo-maprow" role="group" aria-label="Map options">
      <div className="pw-geo-checkline">
        <label className="pw-geo-check"><input type="checkbox" checked={layers.homes} onChange={() => toggle("homes")} />homes</label>
        <label className="pw-geo-check"><input type="checkbox" checked={layers.heat} onChange={() => toggle("heat")} />heatmap</label>
        <label className="pw-geo-check" title="Hide GPS jitter: points within the radius of the place she is staying at, and exact copies"><input type="checkbox" checked={hideNoise} onChange={() => setHideNoise(!hideNoise)} />noise ({noiseCount.toLocaleString()})</label>
        <label className="pw-geo-check"><input type="checkbox" checked={playback} disabled={!short} onChange={() => setPlayback(!playback)} />play</label>
      </div>
      <label className="pw-geo-radius" title="Noise radius in metres: a point this close to the place she is staying at is hidden as jitter (your setting is 150)">
        <input type="number" min={0} max={500} step={10} value={radius} disabled={!hideNoise} aria-label="Noise radius in metres" onChange={e => setRadius(Math.max(0, Math.min(500, Number(e.target.value) || 0)))} />m</label>
      <select aria-label="Map style" value={basemap} onChange={e => setBasemap(e.target.value as Basemap)}><option value="carto-dark">Dark</option><option value="carto-light">Light</option><option value="osm">Streets</option><option value="esri-streets">Streets (Esri)</option><option value="satellite">Satellite</option></select>
    </div>
    <p className="pw-geo-counts" role="status">Visits in scope: {rows.length.toLocaleString()} · {counts("Paths", paths.data)} · {layers.points || layers.heat ? counts("Points", points.data) : "Points: off"}</p>
    {readError ? <SummaryState title="Geo read failed" error>{geoErrorText(readError)}</SummaryState> : null}
    <div className="pw-geo-split">
      <Suspense fallback={<div className="pw-geo-map"><p className="pw-geo-map-state">Loading map…</p></div>}>
        <GeoMap visits={visits} activities={short && layers.activities ? allActivities : []} paths={short ? shownPaths : []} points={short ? shownPoints : []} homes={homes.data ?? []} locations={[]}
          layers={layers} basemap={basemap} selected={selection} focus={null} onSelect={setSelection} playback={playback && short} />
      </Suspense>
      <aside className="pw-geo-inspector" aria-label="Selected record">
        <h3>Selected</h3>
        <Inspector selection={selection} visits={rows} activities={allActivities} paths={allPaths} points={allPoints} />
        <h3>Legend</h3>
        <ul className="pw-geo-legend">{Object.entries(TYPE_COLORS).map(([type, color]) => <li key={type}><i style={{ background: color }} />{type}</li>)}
          <li><i className="pw-geo-line" style={{ background: ACTIVITY_COLOR }} />activity (dashed, start to end)</li><li><i className="pw-geo-ring" />overnight visit (white ring)</li><li><i className="pw-geo-home" />home base</li></ul>
        <ul className="pw-geo-legend">{Object.entries(ALIGNMENT_COLORS).map(([kind, color]) => <li key={kind}><i className="pw-geo-line" style={{ background: color }} />path: {kind.replace("_", " ")}</li>)}</ul>
      </aside>
    </div>
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Table under the map">
      {DETAILS.map(([id, label]) => <button key={id} type="button" aria-pressed={detail === id} onClick={() => setDetail(id)}>{label}</button>)}
    </div>
    {detail !== "visits" && !short ? <p className="pw-summary-description">Paths, points and the events table load for windows of {MAX_TRACK_DAYS} days or less.</p> : null}
    {detail === "visits" && <GeoGrid label="visits in scope" fileName={`visits-${scope.start}-${scope.end}.csv`} rows={rows} columns={visitColumns}
      selectedId={selection?.kind === "visit" ? selection.id : null} onSelect={row => setSelection({ kind: "visit", id: row.id })} />}
    {detail === "activities" && short && <GeoGrid label="activities in this window" fileName={`activities-${scope.start}-${scope.end}.csv`} rows={allActivities} columns={activityColumns}
      selectedId={selection?.kind === "activity" ? selection.id : null} onSelect={row => setSelection({ kind: "activity", id: row.id })} />}
    {detail === "paths" && short && <GeoGrid label="paths in this window" fileName={`paths-${scope.start}-${scope.end}.csv`} rows={allPaths} columns={pathColumns}
      selectedId={selection?.kind === "path" ? selection.id : null} onSelect={row => setSelection({ kind: "path", id: row.id })} />}
    {detail === "points" && short && <GeoGrid label={hideNoise ? "points in this window (noise hidden)" : "points in this window"} fileName={`points-${scope.start}-${scope.end}.csv`} rows={shownPoints} columns={pointColumns}
      selectedId={selection?.kind === "point" ? selection.id : null} onSelect={row => setSelection({ kind: "point", id: row.id })} />}
    {detail === "events" && short && <>
      <div className="pw-geo-controls" role="group" aria-label="Kinds of event shown">Show
        {EVENT_KINDS.map(([kind, label]) => <label key={kind} className="pw-geo-check"><input type="checkbox" checked={kinds[kind]} onChange={() => setKinds(current => ({ ...current, [kind]: !current[kind] }))} />{label}</label>)}
      </div>
      <GeoGrid label="events in this window, in time order" fileName={`events-${scope.start}-${scope.end}.csv`} rows={shownEvents} columns={eventColumns} />
    </>}
  </div>;
}

/** Expanded Geo Data module. */
export function GeoModule() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const pathname = useCurrentPath();
  const sources = useGeoSources();
  const sha = params.get("geo_source") || sources.data?.[0]?.sha256 || "";
  const summary = useGeoSummary(sha);
  const choices = useGeoLocationChoices(sha);
  const homes = useGeoHomes();
  const [tab, setTab] = useState<Tab>("map");
  const [follow, setFollow] = useState<Follow | null>(null);
  const [layers, setLayers] = useState<GeoLayers>({ visits: true, activities: false, paths: true, points: false, homes: true, heat: false });
  const layerChecks = tab === "map" ? <>{(["visits", "activities", "paths", "points"] as Array<keyof GeoLayers>).map(key =>
    <label key={key} className="pw-geo-check"><input type="checkbox" checked={layers[key]} onChange={() => setLayers(current => ({ ...current, [key]: !current[key] }))} />{key}</label>)}</> : null;
  const s = summary.data;
  const fallback = useMemo(() => s ? defaultScope(s.first_et, s.last_et) : null, [s]);
  const scopeA = fallback ? scopeFromParams(params, "g_", fallback) ?? fallback : null;
  const scopeB = fallback ? scopeFromParams(params, "gb_", fallback) : null;
  const write = (prefix: string, next: ScopeState | null) => void navigate.replace(`${pathname}?${scopeToParams(params, prefix, next).toString()}`);
  const placeNames = useMemo(() => new Map((choices.data ?? []).map(c => [c.loc_key, c.address ?? c.google_place_name ?? c.loc_key])), [choices.data]);
  const queryA = useGeoQuery(sha, scopeA ? toApiScope(scopeA) : null);
  const queryB = useGeoQuery(sha, scopeB && tab === "charts" ? toApiScope(scopeB, { limit: 1 }) : null);
  const overnights = useGeoQuery(sha, scopeA && tab === "overnights" ? toApiScope(scopeA, { overnight_only: true, limit: 5000 }) : null);
  const late = useGeoQuery(sha, scopeA && tab === "late" ? toApiScope(scopeA, { late_only: true, limit: 5000 }) : null);
  const locations = useGeoLocations(sha, "visits");
  const review = useGeoPart<Array<{ id: string; rule: string; start_et: string; end_et: string; duration_hm: string; detail?: unknown; path?: string | null; activity?: string | null }>>(sha, "review", tab === "review");
  const dual = useGeoPart<Record<string, number>>(sha, "dual-device", tab === "dual");
  const gaps = useGeoPart<GeoGap[]>(sha, "gaps?which=all&limit=5000", tab === "anomalies");
  const twins = useGeoPart<GeoTwin[]>(sha, "twins?limit=5000", tab === "anomalies");

  if (sources.isPending || summary.isPending) return <SummaryState title="Reading geo data…">Listing the loaded location exports.</SummaryState>;
  if (sources.error || summary.error) return <SummaryState title="Geo database unavailable" error>{geoErrorText(sources.error || summary.error)}</SummaryState>;
  if (!sha || !s || !scopeA) return <SummaryState title="No geo export loaded">No location export has been loaded into the geo database.</SummaryState>;
  const a = queryA.data;
  const places: PlaceRow[] = (a?.top_places ?? []).map(p => ({ ...p, id: p.loc_key }));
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
    <GeoScopeBar label={scopeB ? "Scope A" : "Scope"} scope={scopeA} onChange={next => write("g_", next)} first={s.first_et} last={s.last_et} choices={choices.data ?? []} homes={homes.data ?? []} extra={layerChecks}
      menu={scopeB ? <button type="button" className="pw-button" onClick={() => write("gb_", null)}>Stop comparing</button>
        : <button type="button" className="pw-button" onClick={() => write("gb_", scopeA)}>Compare with a second scope</button>} />
    <div className="pw-geo-controls">
      <span className="pw-geo-counts" role="status">{queryA.isFetching ? "Reading…" : a ? `${a.total_visits.toLocaleString()} visits at ${a.places} places on ${a.days_with_visits} days · ${a.total_time_hm} · ${a.overnights} overnights · ${a.late_nights} late nights${a.truncated ? " · table shows the first 2,000" : ""}` : ""}</span>
    </div>
    {scopeB && <GeoScopeBar label="Scope B (compared on the charts)" scope={scopeB} onChange={next => write("gb_", next)} first={s.first_et} last={s.last_et} choices={choices.data ?? []} homes={homes.data ?? []} />}
    {queryA.error ? <SummaryState title="Scope read failed" error>{geoErrorText(queryA.error)}</SummaryState> : null}
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="Geo Data view">
      {TABS.map(([id, label]) => <button key={id} type="button" aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}
    </div>
    {tab === "map" && <MapTab key={follow?.key ?? "map"} sha={sha} scope={scopeA} rows={a?.rows ?? []} error={queryA.error} layers={layers} setLayers={setLayers} follow={follow}
      onBack={() => { if (follow) { write("g_", follow.back.scope); setTab(follow.back.tab); } setFollow(null); }} />}
    {tab === "visits" && <GeoGrid label="visits in scope" fileName={`visits-${scopeA.start}-${scopeA.end}.csv`} rows={a?.rows ?? []} columns={visitColumns} height={620} />}
    {tab === "places" && <GeoGrid label="places in scope (top 50 by visits)" fileName={`places-${scopeA.start}-${scopeA.end}.csv`} rows={places} columns={placeColumns} height={620} />}
    {tab === "overnights" && (overnights.error ? <SummaryState title="Read failed" error>{geoErrorText(overnights.error)}</SummaryState>
      : <GeoGrid label="overnight visits in scope" fileName="overnights.csv" rows={overnights.data?.rows ?? []} columns={visitColumns} height={620} />)}
    {tab === "late" && (late.error ? <SummaryState title="Read failed" error>{geoErrorText(late.error)}</SummaryState>
      : <GeoGrid label="late-night visits in scope (starting 23:00–04:59 ET)" fileName="late-night.csv" rows={late.data?.rows ?? []} columns={visitColumns} height={620} />)}
    {tab === "charts" && (a ? <Suspense fallback={<p className="pw-summary-description">Loading charts…</p>}>
        <GeoScopeCharts a={a} b={scopeB ? queryB.data : undefined} labelA={`Scope A: ${describeScope(scopeA, placeNames)}`} labelB={scopeB ? `Scope B: ${describeScope(scopeB, placeNames)}` : undefined} />
      </Suspense> : <p className="pw-summary-description">Reading the scope…</p>)}
    {tab === "anomalies" && (gaps.error || twins.error ? <SummaryState title="Read failed" error>{geoErrorText(gaps.error || twins.error)}</SummaryState>
      : a && gaps.data && twins.data ? <Suspense fallback={<p className="pw-summary-description">Loading charts…</p>}>
        <GeoAnomalyCharts query={a} gaps={gaps.data.filter(g => g.gap_start_et.slice(0, 10) >= scopeA.start && g.gap_start_et.slice(0, 10) <= scopeA.end)}
          twins={twins.data.filter(t => t.time_et.slice(0, 10) >= scopeA.start && t.time_et.slice(0, 10) <= scopeA.end)} />
      </Suspense> : <p className="pw-summary-description">Reading gaps and twin fixes…</p>)}
    {tab === "locations" && <><p className="pw-summary-description">Every visited location over the whole record (stored table geo_location_stats); the scope bar does not filter this table.</p>
      {locations.error ? <SummaryState title="Read failed" error>{geoErrorText(locations.error)}</SummaryState>
        : <GeoGrid label="visited locations, whole record" fileName="visited-locations.csv" rows={locations.data ?? []} columns={locationColumns} height={620} />}</>}
    {tab === "review" && (review.error ? <SummaryState title="Read failed" error>{geoErrorText(review.error)}</SummaryState>
      : <><p className="pw-summary-description">Click a finding to open that day on the map with the record selected and everything around it listed.</p>
      <GeoGrid label="open review findings" fileName="review.csv" rows={review.data ?? []} height={620}
        onSelect={r => {
          setFollow({ key: r.id, title: `${r.rule.replaceAll("_", " ").toLowerCase()} · ${r.start_et} – ${r.end_et} ET`,
            selection: r.path ? { kind: "path", id: r.path } : r.activity ? { kind: "activity", id: r.activity } : null, back: { tab: "review", scope: scopeA } });
          setLayers(current => ({ ...current, paths: true, activities: true, points: true }));
          write("g_", { ...scopeA, start: r.start_et.slice(0, 10), end: (r.end_et || r.start_et).slice(0, 10) });
          setTab("map");
        }} columns={[
        { id: "rule", title: "Rule", width: 200, value: r => r.rule }, { id: "start", title: "Start (ET)", width: 160, value: r => r.start_et },
        { id: "end", title: "End (ET)", width: 160, value: r => r.end_et }, { id: "dur", title: "Duration", width: 90, value: r => r.duration_hm },
        { id: "detail", title: "Detail", width: 400, grow: 1, value: r => r.detail ? JSON.stringify(r.detail) : "" }]} /></>)}
    {tab === "dual" && (dual.error ? <SummaryState title="Read failed" error>{geoErrorText(dual.error)}</SummaryState>
      : dual.data ? <div><p className="pw-status">DRAFT — candidate signals, not findings. The dual-device logic is not settled.</p>
        <SummaryFields fields={Object.entries(dual.data).map(([k, v]) => [k.replaceAll("_", " "), String(v)] as [string, string])} /></div>
      : <p className="pw-summary-description">Running the draft tests…</p>)}
  </div>;
}
