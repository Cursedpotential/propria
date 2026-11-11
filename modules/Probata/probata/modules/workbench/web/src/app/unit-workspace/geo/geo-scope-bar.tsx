/** Geo Data scope bar: time (presets, dates, shift, chart bucket), Eastern arrival hours, weekdays, places by their real
 * address (multi-select), a radius around an address or home base, home / away, Google visit types, stay length, and
 * overnight or late-night only. Inputs: the scope, the visited-location choices and home bases. Output: the bar; every
 * change calls onChange with a new scope. Effects: none (the parent writes it to the URL).
 * Layout (owner 2026-11-10 11:23; scope-vs-filters 2026-11-11 10:36-10:38): scope is date-based — the compact bar keeps dates,
 * year and the caller's record-type checkboxes; home/away and the place search are filters and live in the "More options" panel
 * with the rest. Picked-place chips stay visible on the bar so applied filters are never hidden.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10; collapsible layout Claude Code · Fable 5.2 · 2026-11-10; date-based scope Claude Code · Fable 5 · 2026-11-11.
 */
import { type ReactNode, useMemo, useState } from "react";
import type { GeoHome, GeoLocationChoice } from "@/lib/geo-client";
import { NIGHT_LABELS, spanDays, VISIT_TYPES, WEEKDAYS, type NightLabel, type ScopeState } from "./geo-scope";

const HOURS = Array.from({ length: 25 }, (_, h) => h);
const pad = (h: number) => `${String(h).padStart(2, "0")}:00`;

/** Shift an ISO day by one unit (day/week/month/year) in either direction; absolute dates only (owner 2026-11-11: no relative ranges). */
function shiftDay(day: string, unit: ScopeState["bucket"], dir: 1 | -1): string {
  const d = new Date(`${day}T00:00:00Z`);
  if (unit === "day") d.setUTCDate(d.getUTCDate() + dir);
  else if (unit === "week") d.setUTCDate(d.getUTCDate() + 7 * dir);
  else if (unit === "month") d.setUTCMonth(d.getUTCMonth() + dir);
  else if (unit === "quarter") d.setUTCMonth(d.getUTCMonth() + 3 * dir);
  else d.setUTCFullYear(d.getUTCFullYear() + dir);
  return d.toISOString().slice(0, 10);
}
const clampDay = (day: string, lo: string, hi: string) => (day < lo ? lo : day > hi ? hi : day);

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

export function GeoScopeBar({ scope: applied, onChange, first, last, choices, homes, label, extra, menu }: {
  scope: ScopeState; onChange: (next: ScopeState) => void; first: string; last: string; choices: GeoLocationChoice[]; homes: GeoHome[]; label: string; extra?: ReactNode; menu?: ReactNode;
}) {
  // Edits are held here until Apply or Enter (owner 2026-11-11: an apply button, so one change does not refetch everything).
  const [scope, setDraft] = useState<ScopeState>(applied);
  const [base, setBase] = useState<ScopeState>(applied);
  if (applied !== base) { setBase(applied); setDraft(applied); } // a new applied scope (URL change, Clear) resets the draft
  const set = (patch: Partial<ScopeState>) => setDraft(prev => ({ ...prev, ...patch }));
  const dirty = JSON.stringify(scope) !== JSON.stringify(applied);
  const apply = () => { if (dirty) onChange(scope); };
  // ◀ ▶ shift the whole window by one selected unit and apply at once (navigation, not a draft edit).
  const step = (dir: 1 | -1) => {
    const next = { ...scope, start: clampDay(shiftDay(scope.start, scope.bucket, dir), firstDay, lastDay), end: clampDay(shiftDay(scope.end, scope.bucket, dir), firstDay, lastDay) };
    setDraft(next); onChange(next);
  };
  const firstDay = first.slice(0, 10), lastDay = last.slice(0, 10);
  const years = useMemo(() => { const out: number[] = []; for (let y = Number(firstDay.slice(0, 4)); y <= Number(lastDay.slice(0, 4)); y++) out.push(y); return out; }, [firstDay, lastDay]);
  const byKey = useMemo(() => new Map(choices.map(c => [c.loc_key, c])), [choices]);
  const toggle = (list: string[], value: string) => list.includes(value) ? list.filter(v => v !== value) : [...list, value];
  // Desktop has the room, so the full options start open there; a phone starts with the compact bar (owner 14:32).
  const [open, setOpen] = useState(() => typeof window !== "undefined" && window.matchMedia("(min-width: 1000px)").matches);
  const active = [scope.hourFrom !== null, scope.weekdays.length > 0, scope.locKeys.length > 0, scope.near !== null, scope.home !== "any",
    scope.types.length > 0, scope.minMin !== null || scope.maxMin !== null, scope.overnightOnly, scope.lateOnly, scope.night !== ""].filter(Boolean).length;
  const clear = () => onChange({ ...applied, hourFrom: null, hourTo: null, weekdays: [], locKeys: [], near: null, home: "any", types: [], minMin: null, maxMin: null, overnightOnly: false, lateOnly: false, night: "" });
  return <section className="pw-geo-scope" aria-label={label} onKeyDown={e => { if (e.key === "Enter" && (e.target as HTMLElement).tagName !== "BUTTON") { e.preventDefault(); apply(); } }}>
    <div className="pw-geo-scope-head">
      <strong className="pw-geo-scope-title">{label}</strong>
      <span className="pw-geo-scope-note">{spanDays(scope).toLocaleString()} days · Eastern</span>
    </div>
    <div className="pw-geo-scope-fields">
      <label className="pw-geo-field"><input type="date" aria-label="From date" title="From" value={scope.start} min={firstDay} max={lastDay} onChange={e => e.target.value && set({ start: e.target.value })} /></label>
      <label className="pw-geo-field"><input type="date" aria-label="To date" title="To" value={scope.end} min={firstDay} max={lastDay} onChange={e => e.target.value && set({ end: e.target.value })} /></label>
      <label className="pw-geo-field"><select aria-label="Year" value="" onChange={e => e.target.value && set({ start: `${e.target.value}-01-01`, end: `${e.target.value}-12-31` })}>
        <option value="">Year…</option>{years.map(y => <option key={y} value={y}>{y}</option>)}</select></label>
      <label className="pw-geo-field"><select aria-label="Step and chart unit" title="The unit the ◀ ▶ buttons step by; the chart buckets by it too" value={scope.bucket} onChange={e => set({ bucket: e.target.value as ScopeState["bucket"] })}>
        <option value="day">day</option><option value="week">week</option><option value="month">month</option><option value="quarter">3 months</option><option value="year">year</option></select></label>
      <button type="button" className="pw-button" aria-label="Previous period" title={`Back one ${scope.bucket}`} onClick={() => step(-1)}>◀</button>
      <button type="button" className="pw-button" aria-label="Next period" title={`Forward one ${scope.bucket}`} onClick={() => step(1)}>▶</button>
    </div>
    {scope.locKeys.length > 0 && <div className="pw-geo-scope-picked">{scope.locKeys.map(key => { const c = byKey.get(key); return <span className="pw-geo-chip" key={key} title={c?.google_place_name ?? undefined}><span>{c?.address ?? c?.google_place_name ?? key}</span>
      <button type="button" aria-label="Remove place" onClick={() => set({ locKeys: scope.locKeys.filter(k => k !== key) })}>×</button></span>; })}</div>}
    <div className="pw-geo-scope-checks">
      <div className="pw-geo-checkline">
        {extra}
        <select className="pw-geo-night" aria-label="Narrow to one night label" title={NIGHT_LABELS.find(n => n[0] === scope.night)?.[2]} value={scope.night}
          onChange={e => set({ night: e.target.value as NightLabel, overnightOnly: false, lateOnly: false })}>
          {NIGHT_LABELS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select>
      </div>
      <button type="button" className="pw-button pw-geo-scope-more" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Fewer options ▴" : `More options${active ? ` (${active} on)` : ""} ▾`}</button>
    </div>
    {open && <div className="pw-geo-scope-panel">
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Time</span>
        <div className="pw-geo-scope-row">
          <button type="button" className="pw-button" title="Every day the export covers" onClick={() => set({ start: firstDay, end: lastDay })}>Whole record</button>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Arrival time (Eastern)</span>
        <div className="pw-geo-scope-row">
          <label>From <select value={scope.hourFrom ?? ""} onChange={e => set({ hourFrom: e.target.value === "" ? null : Number(e.target.value), hourTo: e.target.value === "" ? null : scope.hourTo ?? 24 })}>
            <option value="">any time</option>{HOURS.slice(0, 24).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></label>
          <label>to <select value={scope.hourTo ?? ""} disabled={scope.hourFrom === null} onChange={e => set({ hourTo: Number(e.target.value) })}>
            {HOURS.slice(1).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></label>
          <button type="button" className="pw-button" title="Visits that start between 22:00 and 07:00 Eastern" onClick={() => set({ hourFrom: 22, hourTo: 7 })}>Night 22–07</button>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Places</span>
        <div className="pw-geo-scope-row">
          <div className="pw-geo-field pw-geo-field--wide"><PlaceSearch choices={choices} placeholder="Search a place or address…" onPick={c => set({ locKeys: scope.locKeys.includes(c.loc_key) ? scope.locKeys : [...scope.locKeys, c.loc_key] })} /></div>
          <label><select aria-label="Home or away" value={scope.home} onChange={e => set({ home: e.target.value as ScopeState["home"] })}>
            <option value="any">Home and away</option><option value="exclude">Away only</option><option value="only">Home only</option></select></label>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label">Weekdays</span>
        <span className="pw-geo-chips" role="group" aria-label="Weekdays" title="Keep only visits that start on these weekdays (none ticked = all)">{WEEKDAYS.map(d => <button type="button" key={d} aria-pressed={scope.weekdays.includes(d)} onClick={() => set({ weekdays: toggle(scope.weekdays, d) })}>{d.slice(0, 3)}</button>)}</span>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label" title="Keep visits within this many miles of one address or home; pick the place first, then edit the miles">Within a radius</span>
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
        <span className="pw-geo-chips" role="group" aria-label="Google visit types" title="Google's own label for the visit: home, work, inferred, a searched address, or unknown">{VISIT_TYPES.map(t => <button type="button" key={t} aria-pressed={scope.types.includes(t)} onClick={() => set({ types: toggle(scope.types, t) })}>{t.replace("_", " ").toLowerCase()}</button>)}</span>
      </div>
      <div className="pw-geo-scope-group">
        <span className="pw-geo-scope-label" title="Keep visits whose stay is between these lengths">Length of stay (minutes)</span>
        <div className="pw-geo-scope-row">
          <label>From <input type="number" min={0} placeholder="0" value={scope.minMin ?? ""} onChange={e => set({ minMin: e.target.value === "" ? null : Number(e.target.value) })} /></label>
          <label>to <input type="number" min={0} placeholder="any" value={scope.maxMin ?? ""} onChange={e => set({ maxMin: e.target.value === "" ? null : Number(e.target.value) })} /></label>
        </div>
      </div>
      <div className="pw-geo-scope-group pw-geo-scope-group--end">
        {menu}
        <button type="button" className="pw-button pw-primary" disabled={!dirty} onClick={apply} title="Apply the changes above (Enter does too)">Apply</button>
        <button type="button" className="pw-button" disabled={!active && !dirty} onClick={clear}>Clear filters</button>
      </div>
    </div>}
  </section>;
}
