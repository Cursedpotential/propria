/** Geo Data record list beside the map (redesign rev 3, owner 2026-11-11 23:21: "the map with the detailed points beside it").
 * Before anything is drawn it lists the home bases; once records are drawn it lists the chosen kind (Visits, Activities, Paths,
 * Points, All events) grouped by Eastern day, a page at a time, and the open row shows every field the old "Selected"
 * inspector showed, with each coordinate as "lat, lng" text (Google order) and a copy button, and the Google Maps links.
 * Inputs: the kind's rows (already filtered by the scope), the view's selection, the home bases. Output: the list. Effects:
 * a row click writes the selection to the URL (the map flies to it); copy writes the clipboard; links open a new tab.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12. Fields from the Inspector in geo-module.tsx (Claude Code · Opus 5.5 · 2026-11-10).
 */
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { GeoActivity, GeoHome, GeoPath, GeoPoint, GeoQueryRow } from "@/lib/geo-client";
import type { GeoSelection } from "./geo-colors";
import { homePoint } from "./geo-scope";
import { columnValue, GEO_TABLE_SPECS, MAP_TABLES } from "./geo-view-specs";
import { EVENT_KINDS, type EventKind, type GeoTable } from "./geo-view-state";

const PAGE = 100;
const has = <T,>(v: T | null | undefined): v is T => v !== null && v !== undefined && v !== "";
const SELECT_KIND: Record<GeoTable, Exclude<GeoSelection, null>["kind"] | null> = { visits: "visit", activities: "activity", paths: "path", points: "point", events: null };
const LIST_LABEL: Record<GeoTable, string> = { visits: "Visits", activities: "Activities", paths: "Paths", points: "Points", events: "All events" };

/** A coordinate as "lat, lng" text (Google order), with a copy button. Inputs: lat and lng in degrees. */
export function Coords({ lat, lng }: { lat: number; lng: number }) {
  const text = `${lat}, ${lng}`;
  return <span className="pw-geo-coords"><span className="pw-geo-mono">{text}</span>
    <button type="button" className="pw-geo-btn pw-geo-icon pw-geo-icon--small" title="Copy coordinates" aria-label={`Copy ${text}`}
      onClick={e => { e.stopPropagation(); void navigator.clipboard?.writeText(text).catch(() => undefined); }}>⧉</button></span>;
}
/** A link that opens in a new tab, or a dash. */
const link = (label: string, href?: string | null) => href ? <a href={href} target="_blank" rel="noopener noreferrer">{label}</a> : "—";
/** [lng, lat] (the API's order) as a Coords element. */
const lngLat = (c: unknown): ReactNode => Array.isArray(c) && c.length >= 2 ? <Coords lat={Number(c[1])} lng={Number(c[0])} /> : "—";
/** The lat/lng a Google Maps link points at, or null. */
function fromMapLink(href: unknown): [number, number] | null {
  const m = typeof href === "string" ? /query=(-?[\d.]+),(-?[\d.]+)/.exec(href) : null;
  return m ? [Number(m[1]), Number(m[2])] : null;
}

type Fields = Array<[string, ReactNode]>;
/** Every field of one record, by kind (the old inspector's fields, plus coordinates). */
function recordFields(kind: GeoTable, row: Record<string, unknown>, dual: boolean): Fields {
  if (kind === "visits") {
    const v = row as unknown as GeoQueryRow;
    return [["Visit", `${v.start_et} – ${v.end_et} ET`], ["Stay", v.duration_hm], ["Type (Google)", v.type], ["Address", v.address ?? "—"], ["Place name", v.place_name ?? "—"],
      ["Google place", v.google_place_name ?? "—"], ["Coordinates", <Coords lat={v.lat} lng={v.lng} />], ["Google place link", link("Open Google place", v.google_place_url)],
      ["Maps link", link("Google Maps", v.map_link)], ["Overnight", v.overnight ? "yes" : "no"], ["Late night", v.late ? "yes" : "no"],
      ["At home", v.at_home ? `yes (${v.home_address})` : v.home_address ? `no, ${v.home_distance_mi} mi from ${v.home_address}` : "no home in effect"],
      ["Method", "Source-supplied visit (Google Timeline); not inferred"], ["Record", v.id]];
  }
  if (kind === "activities") {
    const a = row as unknown as GeoActivity;
    return [["Activity", `${a.start_et} – ${a.end_et} ET`], ["Duration", a.duration_hm], ["Type (Google)", a.type ?? a.raw_type], ["Miles", has(a.distance_mi) ? String(a.distance_mi) : "—"],
      ["From", a.start_address ?? a.start_place_name ?? "—"], ["From coordinates", lngLat(a.start)], ["From map", link("Google Maps", a.start_map_link)],
      ["To", a.end_address ?? a.end_place_name ?? "—"], ["To coordinates", lngLat(a.end)], ["To map", link("Google Maps", a.end_map_link)],
      ["Note", "Drawn as a straight line between its two ends; Google gives no route for an activity."], ["Record", a.id]];
  }
  if (kind === "paths") {
    const p = row as unknown as GeoPath;
    return [["Path", `${p.start_et} – ${p.end_et} ET`], ["Duration", p.duration_hm], ["Points", String(p.point_count)], ["Miles (point to point)", String(p.distance_mi)],
      ["Start", lngLat(p.points[0])], ["End", lngLat(p.points[p.points.length - 1])], ["ID", p.code ?? "—"], ["Noise points", String(p.noise_points ?? 0)],
      ["Alignment with activities", p.alignment ?? "—"], ["Note", "One Google array; no travel is implied between sparse points."], ["Record", p.id]];
  }
  if (kind === "points") {
    const p = row as unknown as GeoPoint;
    return [["Point", `${p.time_et} ET`], ["ID", p.code ?? "—"], ["Noise", p.noise ? p.noise_reason ?? "yes" : "no"],
      ...(dual ? [["Twin (both phones)", has(p.twin_m) ? `${p.twin_m} m from the previous fix` : "no"], ["Flip (other phone)", p.flip ? "yes" : "no"]] as Fields : []),
      ["Address", p.address ?? "—"], ["Place name", p.place_name ?? "—"], ["Coordinates", <Coords lat={p.lat} lng={p.lng} />], ["Maps link", link("Google Maps", p.map_link)],
      ["Since previous", p.gap_prev_hm ?? "—"], ["Step", has(p.step_mi) ? `${p.step_mi} mi` : "—"], ["Radar match", p.radar_match ?? "—"],
      ["To Radar request", has(p.radar_request_m) ? `${p.radar_request_m} m` : "—"], ["To Radar answer", has(p.radar_answer_m) ? `${p.radar_answer_m} m` : "—"], ["Record", p.id]];
  }
  // An event: every column of the events table that has a value, plus its coordinates from the Maps link.
  const at = fromMapLink(row.map_link);
  const cols = GEO_TABLE_SPECS.events.columns.filter(c => (dual || !("dual" in c && c.dual)) && !("link" in c && c.link));
  return [...cols.map(c => [c.title, columnValue(c, row)] as [string, unknown]).filter(([, v]) => has(v)).map(([k, v]) => [k, String(v)] as [string, ReactNode]),
    ...(at ? [["Coordinates", <Coords lat={at[0]} lng={at[1]} />]] as Fields : []), ["Maps link", link("Google Maps", row.map_link as string | null)]];
}

/** The row's Eastern start text. */
const startOf = (row: Record<string, unknown>) => String(row.start_et ?? row.time_et ?? "");
/** One line for a row: time, name, length and a second line. */
function summary(kind: GeoTable, row: Record<string, unknown>): { time: string; name: string; length: string; sub: string } {
  const s = startOf(row), e = String(row.end_et ?? "");
  const time = e ? `${s.slice(11, 16)} – ${e.slice(11, 16)}` : s.slice(11, 16);
  const addr = String(row.address ?? "");
  if (kind === "visits") { const name = String(row.place_name || row.google_place_name || addr.split(",")[0] || "Visit"); return { time, name, length: String(row.duration_hm ?? ""), sub: name === addr.split(",")[0] ? addr.split(", ").slice(1).join(", ") : addr }; }
  if (kind === "activities") return { time, name: String(row.type ?? row.raw_type ?? "Activity").replaceAll("_", " ").toLowerCase(), length: String(row.duration_hm ?? ""), sub: `${String(row.start_address ?? row.start_place_name ?? "?")} → ${String(row.end_address ?? row.end_place_name ?? "?")}` };
  if (kind === "paths") return { time, name: `${String(row.point_count ?? 0)} points · ${String(row.distance_mi ?? 0)} mi`, length: String(row.duration_hm ?? ""), sub: String(row.code ?? row.alignment ?? "") };
  if (kind === "points") return { time, name: String(row.place_name || addr.split(",")[0] || row.code || "Point"), length: String(row.gap_prev_hm ?? ""), sub: addr };
  return { time, name: `${String(row.kind ?? "")}: ${String(row.place_name || row.address || row.from_address || "")}`, length: String(row.duration_hm ?? ""), sub: String(row.address ?? "") };
}
const DAY_NAME = new Intl.DateTimeFormat("en-US", { weekday: "long", month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

/** The home bases, before anything is drawn: address, dates and "lat, lng"; a click flies the map there. */
function HomeList({ homes, onFocus }: { homes: GeoHome[]; onFocus: (lngLat: [number, number]) => void }) {
  return <>
    <div className="pw-geo-side-head"><h3>Home bases</h3></div>
    <div className="pw-geo-side-list">{homes.map(h => { const p = homePoint(h); return <div key={h.id} className="pw-geo-rec pw-geo-rec--home" role="button" tabIndex={0}
      onClick={() => p && onFocus(p)} onKeyDown={e => { if (e.key === "Enter" && p) onFocus(p); }}>
      <span className="pw-geo-pin" aria-hidden="true">⌂</span><span className="pw-geo-rec-name">{h.address}</span>
      <span className="pw-geo-rec-sub">{h.start_date} – {h.end_date ?? "now"}{p ? <> · <Coords lat={p[1]} lng={p[0]} /></> : null}</span></div>; })}</div>
  </>;
}

/** The record list: home bases until records are drawn, then the chosen kind's rows by day, one page at a time. */
export function GeoRecords({ drawn, homes, table, onTable, rows, loading, selection, onSelect, onFocus, dual, kinds, onKinds }: {
  drawn: boolean; homes: GeoHome[]; table: GeoTable; onTable: (table: GeoTable) => void; rows: Array<Record<string, unknown> & { id: string }>; loading: boolean;
  selection: GeoSelection; onSelect: (selection: GeoSelection) => void; onFocus: (lngLat: [number, number]) => void; dual: boolean;
  kinds: Record<EventKind, boolean>; onKinds: (kinds: Record<EventKind, boolean>) => void;
}) {
  const kind = SELECT_KIND[table];
  const selectedId = kind && selection?.kind === kind ? selection.id : null;
  const [openEvent, setOpenEvent] = useState<string | null>(null);
  const openId = kind ? selectedId : openEvent;
  const [wanted, setPage] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE));
  // A selection made on the map opens the page that holds it (set while rendering, once per selection and row count).
  const selKey = `${selectedId ?? ""}|${rows.length}`;
  const [seenKey, setSeenKey] = useState(selKey);
  if (seenKey !== selKey) { setSeenKey(selKey); const i = selectedId ? rows.findIndex(r => r.id === selectedId) : -1; if (i >= 0) setPage(Math.floor(i / PAGE)); }
  const page = Math.min(wanted, pages - 1);
  useEffect(() => { listRef.current?.querySelector("[aria-expanded='true']")?.scrollIntoView({ block: "nearest" }); }, [openId, page]);
  const shown = rows.slice(page * PAGE, page * PAGE + PAGE);
  const perDay = useMemo(() => { const m = new Map<string, number>(); for (const r of rows) { const d = startOf(r).slice(0, 10); m.set(d, (m.get(d) ?? 0) + 1); } return m; }, [rows]);
  if (!drawn) return <aside className="pw-geo-side" aria-label="Home bases"><HomeList homes={homes} onFocus={onFocus} /></aside>;
  const items: ReactNode[] = [];
  let day = "";
  for (const row of shown) {
    const d = startOf(row).slice(0, 10);
    if (d !== day) { day = d; items.push(<div key={`d-${d}`} className="pw-geo-day">{d ? DAY_NAME.format(new Date(`${d}T12:00:00Z`)) : "—"} · {(perDay.get(d) ?? 0).toLocaleString()}</div>); }
    const s = summary(table, row), open = openId === row.id;
    items.push(<div key={row.id} role="button" tabIndex={0} className="pw-geo-rec" aria-expanded={open}
      onClick={() => kind ? onSelect(open ? null : { kind, id: row.id }) : setOpenEvent(open ? null : row.id)}
      onKeyDown={e => { if (e.key === "Enter") (e.currentTarget as HTMLElement).click(); }}>
      <span className="pw-geo-rec-time">{s.time}</span><span className="pw-geo-rec-name">{s.name}</span><span className="pw-geo-rec-len">{s.length}</span>
      {s.sub ? <span className="pw-geo-rec-sub">{s.sub}</span> : null}</div>);
    if (open) items.push(<dl key={`x-${row.id}`} className="pw-geo-detail">{recordFields(table, row, dual).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>);
  }
  return <aside className="pw-geo-side" aria-label="Records">
    <div className="pw-geo-side-head">
      <div className="pw-geo-row"><h3>Records</h3><span className="pw-geo-grow" />
        <span className="pw-geo-muted">{rows.length ? `${(page * PAGE + 1).toLocaleString()} – ${Math.min(rows.length, page * PAGE + PAGE).toLocaleString()} of ${rows.length.toLocaleString()}` : loading ? "Reading…" : "None"}</span>
        <button type="button" className="pw-geo-btn pw-geo-icon" aria-label="Previous page" disabled={page === 0} onClick={() => setPage(page - 1)}>‹</button>
        <button type="button" className="pw-geo-btn pw-geo-icon" aria-label="Next page" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>›</button></div>
      <div className="pw-geo-seg pw-geo-seg--fill" role="group" aria-label="Records shown">{MAP_TABLES.map(id =>
        <button type="button" key={id} aria-pressed={table === id} onClick={() => { setPage(0); onTable(id); }}>{LIST_LABEL[id]}</button>)}</div>
      {table === "events" && <div className="pw-geo-checks" role="group" aria-label="Kinds of event shown">{EVENT_KINDS.map(([k, text]) =>
        <label key={k} className="pw-geo-check"><input type="checkbox" checked={kinds[k]} onChange={() => onKinds({ ...kinds, [k]: !kinds[k] })} />{text}</label>)}</div>}
    </div>
    <div className="pw-geo-side-list" ref={listRef}>{items.length ? items : <p className="pw-geo-empty">{loading ? "Reading…" : "No records in this range"}</p>}</div>
  </aside>;
}
