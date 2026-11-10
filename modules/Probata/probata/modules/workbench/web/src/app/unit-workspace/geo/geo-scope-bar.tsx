/** Geo Data scope bar: time (presets, dates, shift, chart bucket), Eastern arrival hours, weekdays, places by their real
 * address (multi-select), a radius around an address or home base, home / away, Google visit types, stay length, and
 * overnight or late-night only. Inputs: the scope, the visited-location choices and home bases. Output: the bar; every
 * change calls onChange with a new scope. Effects: none (the parent writes it to the URL).
 * Layout (owner 2026-11-10 11:23): a compact two-line bar with the common settings (dates, shift, year, home/away, place search;
 * then the caller's layer checkboxes, overnights, late nights and the picked places) and a "More options" arrow that opens the full panel, grouped under plain headings.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10; collapsible layout Claude Code · Fable 5.2 · 2026-11-10.
 */
import { useMemo, useState, type ReactNode } from "react";
import type { GeoHome, GeoLocationChoice } from "@/lib/geo-client";
import { addDays, spanDays, VISIT_TYPES, WEEKDAYS, type ScopeState } from "./geo-scope";

const HOURS = Array.from({ length: 25 }, (_, h) => h);
const pad = (h: number) => `${String(h).padStart(2, "0")}:00`;

function homePoint(home: GeoHome): [number, number] | null {
  const loc = home.location as unknown;
  if (Array.isArray(loc)) return [Number(loc[0]), Number(loc[1])];
  if (loc && typeof loc === "object" && Array.isArray((loc as { coordinates?: unknown }).coordinates)) { const c = (loc as { coordinates: [number, number] }).coordinates; return [Number(c[0]), Number(c[1])]; }
  return null;
}

/** One searchable picker over the visited locations: real address first, Google name beside it, visit count. */
function PlaceSearch({ choices, onPick, placeholder }: { choices: GeoLocationChoice[]; onPick: (choice: GeoLocationChoice) => void; placeholder: string }) {
  const [q, setQ] = useState("");
  const matches = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return [];
    return choices.filter(c => [c.address, c.google_place_name, c.place_name, c.google_address].some(t => t?.toLowerCase().includes(needle))).slice(0, 12);
  }, [q, choices]);
  return <div className="pw-geo-search">
    <input type="search" value={q} placeholder={placeholder} onChange={e => setQ(e.target.value)} aria-label={placeholder} />
    {matches.length > 0 && <ul role="listbox">{matches.map(c => <li key={c.loc_key}><button type="button" onClick={() => { onPick(c); setQ(""); }}>
      <strong>{c.address ?? c.google_address ?? c.place_name ?? c.loc_key}</strong>
      <span>{c.google_place_name && c.google_place_name !== c.address ? `${c.google_place_name} · ` : ""}{c.visits} visits</span>
    </button></li>)}</ul>}
  </div>;
}

export function GeoScopeBar({ scope, onChange, first, last, choices, homes, label, extra }: {
  scope: ScopeState; onChange: (next: ScopeState) => void; first: string; last: string; choices: GeoLocationChoice[]; homes: GeoHome[]; label: string; extra?: ReactNode;
}) {
  const set = (patch: Partial<ScopeState>) => onChange({ ...scope, ...patch });
  const firstDay = first.slice(0, 10), lastDay = last.slice(0, 10);
  const years = useMemo(() => { const out: number[] = []; for (let y = Number(firstDay.slice(0, 4)); y <= Number(lastDay.slice(0, 4)); y++) out.push(y); return out; }, [firstDay, lastDay]);
  const byKey = useMemo(() => new Map(choices.map(c => [c.loc_key, c])), [choices]);
  const shift = (direction: number) => { const n = spanDays(scope) * direction; set({ start: addDays(scope.start, n), end: addDays(scope.end, n) }); };
  const toggle = (list: string[], value: string) => list.includes(value) ? list.filter(v => v !== value) : [...list, value];
  const [open, setOpen] = useState(false);
  const active = [scope.hourFrom !== null, scope.weekdays.length > 0, scope.locKeys.length > 0, scope.near !== null, scope.home !== "any",
    scope.types.length > 0, scope.minMin !== null || scope.maxMin !== null, scope.overnightOnly, scope.lateOnly].filter(Boolean).length;
  const clear = () => onChange({ ...scope, hourFrom: null, hourTo: null, weekdays: [], locKeys: [], near: null, home: "any", types: [], minMin: null, maxMin: null, overnightOnly: false, lateOnly: false });
  return <section className="pw-geo-scope" aria-label={label}>
    <div className="pw-geo-scope-bar">
      <strong className="pw-geo-scope-title">{label}</strong>
      <label>From <input type="date" value={scope.start} min={firstDay} max={lastDay} onChange={e => e.target.value && set({ start: e.target.value })} /></label>
      <label>To <input type="date" value={scope.end} min={firstDay} max={lastDay} onChange={e => e.target.value && set({ end: e.target.value })} /></label>
      <span className="pw-geo-scope-pair">
        <button type="button" className="pw-button" onClick={() => shift(-1)} title="Move the window back by its own length" aria-label="Earlier">◀</button>
        <button type="button" className="pw-button" onClick={() => shift(1)} title="Move the window forward by its own length" aria-label="Later">▶</button>
      </span>
      <select aria-label="Year" value="" onChange={e => e.target.value && set({ start: `${e.target.value}-01-01`, end: `${e.target.value}-12-31` })}>
        <option value="">Year…</option>{years.map(y => <option key={y} value={y}>{y}</option>)}</select>
      <select aria-label="Home or away" value={scope.home} onChange={e => set({ home: e.target.value as ScopeState["home"] })}>
        <option value="any">Home and away</option><option value="exclude">Away only</option><option value="only">Home only</option></select>
      <span className="pw-geo-scope-place"><PlaceSearch choices={choices} placeholder="Place or address…" onPick={c => set({ locKeys: scope.locKeys.includes(c.loc_key) ? scope.locKeys : [...scope.locKeys, c.loc_key] })} /></span>
    </div>
    <div className="pw-geo-scope-bar pw-geo-scope-bar--second">
      {extra}
      {extra ? <span className="pw-geo-sep" aria-hidden="true" /> : null}
      <label className="pw-geo-check"><input type="checkbox" checked={scope.overnightOnly} onChange={() => set({ overnightOnly: !scope.overnightOnly })} />overnights</label>
      <label className="pw-geo-check"><input type="checkbox" checked={scope.lateOnly} onChange={() => set({ lateOnly: !scope.lateOnly })} />late nights</label>
      {scope.locKeys.map(key => { const c = byKey.get(key); return <span className="pw-geo-chip" key={key} title={c?.google_place_name ?? undefined}>{c?.address ?? c?.google_place_name ?? key}
        <button type="button" aria-label="Remove place" onClick={() => set({ locKeys: scope.locKeys.filter(k => k !== key) })}>×</button></span>; })}
      <span className="pw-geo-scope-note">{spanDays(scope)} days</span>
      <button type="button" className="pw-button pw-geo-scope-more" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Fewer options ▴" : `More options${active ? ` (${active} on)` : ""} ▾`}</button>
    </div>
    {open && <div className="pw-geo-scope-panel">
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Time</span>
        <div className="pw-geo-scope-row">
          <button type="button" className="pw-button" onClick={() => set({ start: firstDay, end: lastDay })}>Whole record</button>
          <button type="button" className="pw-button" onClick={() => set({ start: addDays(lastDay, -89), end: lastDay })}>Last 90 days</button>
          <button type="button" className="pw-button" onClick={() => set({ start: addDays(lastDay, -29), end: lastDay })}>Last 30 days</button>
          <label>Chart by <select value={scope.bucket} onChange={e => set({ bucket: e.target.value as ScopeState["bucket"] })}>
            <option value="day">day</option><option value="week">week</option><option value="month">month</option><option value="year">year</option></select></label>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Arrival time (Eastern)</span>
        <div className="pw-geo-scope-row">
          <label>From <select value={scope.hourFrom ?? ""} onChange={e => set({ hourFrom: e.target.value === "" ? null : Number(e.target.value), hourTo: e.target.value === "" ? null : scope.hourTo ?? 24 })}>
            <option value="">any time</option>{HOURS.slice(0, 24).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></label>
          <label>to <select value={scope.hourTo ?? ""} disabled={scope.hourFrom === null} onChange={e => set({ hourTo: Number(e.target.value) })}>
            {HOURS.slice(1).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></label>
          <button type="button" className="pw-button" onClick={() => set({ hourFrom: 22, hourTo: 7 })}>Night 22–07</button>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Weekdays</span>
        <span className="pw-geo-chips" role="group" aria-label="Weekdays">{WEEKDAYS.map(d => <button type="button" key={d} aria-pressed={scope.weekdays.includes(d)} onClick={() => set({ weekdays: toggle(scope.weekdays, d) })}>{d.slice(0, 3)}</button>)}</span>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Within a radius</span>
        {scope.near ? <span className="pw-geo-chip">within <input type="number" min={0.05} step={0.05} value={scope.near.miles} aria-label="Miles"
            onChange={e => scope.near && set({ near: { ...scope.near, miles: Math.max(0.05, Number(e.target.value) || 0.5) } })} /> mi of {scope.near.label}
            <button type="button" aria-label="Clear radius" onClick={() => set({ near: null })}>×</button></span>
          : <>
            <PlaceSearch choices={choices} placeholder="Radius around an address…" onPick={c => c.lat !== null && c.lat !== undefined && c.lng !== null && c.lng !== undefined && set({ near: { lat: c.lat, lng: c.lng, miles: 0.5, label: c.address ?? c.google_place_name ?? c.loc_key } })} />
            <select aria-label="Radius around a home base" value="" onChange={e => { const h = homes.find(x => x.id === e.target.value); const p = h && homePoint(h); if (h && p) set({ near: { lat: p[1], lng: p[0], miles: 0.25, label: `${h.address} (home ${h.start_date}–${h.end_date ?? "now"})` } }); }}>
              <option value="">…or a home base</option>{homes.map(h => <option key={h.id} value={h.id}>{h.address} ({h.start_date} – {h.end_date ?? "now"})</option>)}</select>
          </>}
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Google visit type</span>
        <span className="pw-geo-chips" role="group" aria-label="Google visit types">{VISIT_TYPES.map(t => <button type="button" key={t} aria-pressed={scope.types.includes(t)} onClick={() => set({ types: toggle(scope.types, t) })}>{t.replace("_", " ").toLowerCase()}</button>)}</span>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Length of stay (minutes)</span>
        <div className="pw-geo-scope-row">
          <label>From <input type="number" min={0} placeholder="0" value={scope.minMin ?? ""} onChange={e => set({ minMin: e.target.value === "" ? null : Number(e.target.value) })} /></label>
          <label>to <input type="number" min={0} placeholder="any" value={scope.maxMin ?? ""} onChange={e => set({ maxMin: e.target.value === "" ? null : Number(e.target.value) })} /></label>
        </div>
      </div>
      <div className="pw-geo-scope-group pw-geo-scope-group--end">
        <button type="button" className="pw-button" disabled={!active} onClick={clear}>Clear filters</button>
      </div>
    </div>}
  </section>;
}
