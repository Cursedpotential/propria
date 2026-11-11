/** Geo Data scope bar: time (presets, dates, shift, chart bucket), Eastern arrival hours, weekdays, places by their real
 * address (multi-select), a radius around an address or home base, home / away, Google visit types, stay length, and
 * overnight or late-night only. Inputs: the scope, the visited-location choices and home bases. Output: the bar; every
 * change calls onChange with a new scope. Effects: none (the parent writes it to the URL).
 * Layout (owner 2026-11-10 11:23; scope-vs-filters 2026-11-11 10:36-10:38): scope is date-based — the compact bar keeps dates,
 * year and the caller's record-type checkboxes; home/away and the place search are filters and live in the "More options" panel
 * with the rest. Picked-place chips stay visible on the bar so applied filters are never hidden.
 * Time navigation (dates, year, period stepper, chart unit) applies at once; the filters in the options panel are held until
 * Apply or Enter (owner 2026-11-11: "apply button for some of the view changes"; dynamic queries for navigation, batched
 * edits for filters). The stepper's unit is its own control beside the dates; "Chart by" stays in Time as it was (owner
 * 2026-11-11 10:50: "the by month week year was good ... that didnt need changed"). Floating hints on every control.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10; collapsible layout Claude Code · Fable 5.2 · 2026-11-10; date-based scope Claude Code · Fable 5 · 2026-11-11;
 * instant time navigation, period stepper, hints Claude Code · Opus 5.5 · 2026-11-11.
 */
import { type ReactNode, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { GeoHome, GeoLocationChoice } from "@/lib/geo-client";
import { Hint } from "./geo-hint";
import { describeScope, NIGHT_LABELS, spanDays, VISIT_TYPES, WEEKDAYS, type NightLabel, type ScopeState } from "./geo-scope";

const HOURS = Array.from({ length: 25 }, (_, h) => h);
const pad = (h: number) => `${String(h).padStart(2, "0")}:00`;

type Period = "day" | "week" | "month" | "quarter" | "year";
const PERIODS: Array<[Period, string]> = [["day", "One day"], ["week", "One week"], ["month", "One month"], ["quarter", "3 months"], ["year", "One year"]];
/** The chart unit that suits each window (owner 2026-11-11 "FIX IT": a week charted by day, not one monthly bar). */
const CHART_FOR: Record<Period, ScopeState["bucket"]> = { day: "day", week: "day", month: "day", quarter: "week", year: "month" };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const iso = (d: Date) => d.toISOString().slice(0, 10);
const utc = (day: string) => new Date(`${day}T00:00:00Z`);
/** First day of the calendar period holding `day`: the day, its Monday, the 1st of its month, quarter or year. Absolute dates only. */
function periodStart(day: string, unit: Period): string {
  const d = utc(day);
  if (unit === "week") d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
  else if (unit === "month") d.setUTCDate(1);
  else if (unit === "quarter") { d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() - (d.getUTCMonth() % 3)); }
  else if (unit === "year") { d.setUTCDate(1); d.setUTCMonth(0); }
  return iso(d);
}
/** The start moved by `n` whole periods. */
function shiftPeriod(start: string, unit: Period, n: number): string {
  const d = utc(start);
  if (unit === "day") d.setUTCDate(d.getUTCDate() + n);
  else if (unit === "week") d.setUTCDate(d.getUTCDate() + 7 * n);
  else if (unit === "month") d.setUTCMonth(d.getUTCMonth() + n);
  else if (unit === "quarter") d.setUTCMonth(d.getUTCMonth() + 3 * n);
  else d.setUTCFullYear(d.getUTCFullYear() + n);
  return iso(d);
}
const periodEnd = (start: string, unit: Period) => { const d = utc(shiftPeriod(start, unit, 1)); d.setUTCDate(d.getUTCDate() - 1); return iso(d); };
/** The period in words, so the stepper always says where you are. */
function periodLabel(start: string, unit: Period): string {
  const d = utc(start), y = d.getUTCFullYear(), m = d.getUTCMonth();
  if (unit === "day") return `${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[m]} ${y}`;
  if (unit === "week") return `Week of ${d.getUTCDate()} ${MONTHS[m]} ${y}`;
  if (unit === "month") return `${MONTHS[m]} ${y}`;
  if (unit === "quarter") return `Q${Math.floor(m / 3) + 1} ${y} (${MONTHS[m]}–${MONTHS[m + 2]})`;
  return String(y);
}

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

interface AddressHit { address: string; point?: { coordinates: [number, number] } | null; records?: number; sources?: string[] }
/** The radius picker: every address any recorded point, visit spot or Google place resolved to (GET /api/geo/address-search),
 * plus the visited places, so a GPS fix's address can be the centre (owner 2026-11-11). */
function AddressSearch({ choices, onPick }: { choices: GeoLocationChoice[]; onPick: (lat: number, lng: number, label: string) => void }) {
  const [q, setQ] = useState("");
  const needle = q.trim().toLowerCase();
  const search = useQuery({
    queryKey: ["geo", "address-search", needle], enabled: needle.length >= 3, staleTime: 300_000, retry: false,
    queryFn: async ({ signal }) => { const r = await fetch(`/api/geo/address-search?q=${encodeURIComponent(needle)}&limit=12`, { credentials: "same-origin", signal, headers: { Accept: "application/json" } });
      return r.ok ? ((await r.json()) as AddressHit[]) : []; },
  });
  const hits = search.data ?? [];
  const busy = search.isFetching;
  const local = needle.length >= 2 ? choices.filter(c => [c.address, c.google_place_name, c.place_name, c.google_address].some(t => t?.toLowerCase().includes(needle))).slice(0, 6) : [];
  const seen = new Set(local.map(c => (c.address ?? "").toLowerCase()));
  const remote = needle.length >= 3 ? hits.filter(h => h.point && !seen.has(h.address.toLowerCase())) : [];
  return <div className="pw-geo-search">
    <input type="search" value={q} placeholder="an address or place…" onChange={e => setQ(e.target.value)} aria-label="Address or place for the radius" />
    {(local.length > 0 || remote.length > 0 || busy) && <ul role="listbox">
      {local.map(c => <li key={c.loc_key}><button type="button" onClick={() => { if (c.lat !== null && c.lat !== undefined && c.lng !== null && c.lng !== undefined) { onPick(c.lat, c.lng, c.address ?? c.google_place_name ?? c.loc_key); setQ(""); } }}>
        <strong>{c.address ?? c.google_address ?? c.place_name ?? c.loc_key}</strong><span>visited place · {c.visits} visits</span></button></li>)}
      {remote.map(h => <li key={h.address}><button type="button" onClick={() => { const [lng, lat] = h.point!.coordinates; onPick(lat, lng, h.address); setQ(""); }}>
        <strong>{h.address}</strong><span>{(h.sources ?? []).includes("google") ? "Google place" : "resolved address"}{h.records ? ` · ${h.records} records` : ""}</span></button></li>)}
      {busy ? <li><span className="pw-geo-search-busy">Searching every resolved address…</span></li> : null}
    </ul>}
  </div>;
}

export function GeoScopeBar({ scope: applied, onChange, first, last, choices, homes, label, extra, menu }: {
  scope: ScopeState; onChange: (next: ScopeState) => void; first: string; last: string; choices: GeoLocationChoice[]; homes: GeoHome[]; label: string; extra?: ReactNode; menu?: ReactNode;
}) {
  // Filter edits wait for Apply or Enter; time navigation applies at once and never discards a pending filter edit.
  const [pending, setPending] = useState<Partial<ScopeState>>({});
  const scope: ScopeState = { ...applied, ...pending };
  const set = (patch: Partial<ScopeState>) => setPending(prev => ({ ...prev, ...patch }));
  // Every field waits for Apply (owner 2026-11-11 12:38). Only the arrows apply at once: they move the window, applying pending edits with it.
  const setNow = (patch: Partial<ScopeState>) => set(patch);
  const stepTo = (patch: Partial<ScopeState>) => { onChange({ ...scope, ...patch }); setPending({}); };
  const dirty = (Object.keys(pending) as Array<keyof ScopeState>).some(k => JSON.stringify(pending[k]) !== JSON.stringify(applied[k]));
  const apply = () => { if (dirty) onChange(scope); setPending({}); };
  const [unit, setUnit] = useState<Period>("month"); // the arrows' step when the window is the whole record or a custom range
  const [miles, setMiles] = useState(0.5);
  const firstDay = first.slice(0, 10), lastDay = last.slice(0, 10);
  const goTo = (start: string, u: Period, now = false) => { const end = periodEnd(start, u); (now ? stepTo : setNow)({ start: start < firstDay ? firstDay : start, end: end > lastDay ? lastDay : end, bucket: CHART_FOR[u] }); };
  // On a single period the arrows move to its neighbours; on any other window (the whole record, a custom range) ▶ first
  // lands on the period that holds the From date and ◀ on the one before it, and the label says so.
  // What the window is right now: one calendar period (clamped to the record's ends), the whole record, or a custom range.
  // The box shows this, never a remembered choice that no longer matches (owner 2026-11-11: "on load it's at one month but shows everything").
  const clampS = (d: string) => (d < firstDay ? firstDay : d), clampE = (d: string) => (d > lastDay ? lastDay : d);
  const isPeriod = (u: Period) => { const st = periodStart(scope.start, u); return scope.start === clampS(st) && scope.end === clampE(periodEnd(st, u)) && periodStart(scope.end, u) === st; };
  const current: Period | null = (["day", "week", "month", "quarter", "year"] as Period[]).find(isPeriod) ?? null;
  const whole = scope.start === firstDay && scope.end === lastDay;
  const stepUnit = current ?? unit;
  const here = periodStart(scope.start, stepUnit);
  const onPeriod = current !== null;
  const prevStart = shiftPeriod(here, stepUnit, -1), nextStart = onPeriod ? shiftPeriod(here, stepUnit, 1) : here;
  const years: number[] = []; for (let y = Number(firstDay.slice(0, 4)); y <= Number(lastDay.slice(0, 4)); y++) years.push(y);
  const byKey = useMemo(() => new Map(choices.map(c => [c.loc_key, c])), [choices]);
  const names = useMemo(() => new Map(choices.map(c => [c.loc_key, c.address ?? c.google_place_name ?? c.loc_key])), [choices]);
  const toggle = (list: string[], value: string) => list.includes(value) ? list.filter(v => v !== value) : [...list, value];
  // Desktop has the room, so the full options start open there; a phone starts with the compact bar (owner 14:32).
  const [open, setOpen] = useState(() => typeof window !== "undefined" && window.matchMedia("(min-width: 1000px)").matches);
  const active = [scope.hourFrom !== null, scope.weekdays.length > 0, scope.locKeys.length > 0, scope.near !== null, scope.home !== "any",
    scope.types.length > 0, scope.minMin !== null || scope.maxMin !== null, scope.overnightOnly, scope.lateOnly, scope.night !== ""].filter(Boolean).length;
  const clear = () => { setPending({}); onChange({ ...applied, hourFrom: null, hourTo: null, weekdays: [], locKeys: [], near: null, home: "any", types: [], minMin: null, maxMin: null, overnightOnly: false, lateOnly: false, night: "" }); };
  return <section className="pw-geo-scope" aria-label={label} onKeyDown={e => { if (e.key === "Enter" && (e.target as HTMLElement).tagName !== "BUTTON") { e.preventDefault(); apply(); } }}>
    <div className="pw-geo-scope-head">
      <strong className="pw-geo-scope-title">{label}</strong>
      <span className="pw-geo-scope-note">{spanDays(scope).toLocaleString()} days · Eastern</span>
    </div>
    <div className="pw-geo-scope-fields">
      <Hint text="First day of the window (Eastern). Press Apply to use it."><label className="pw-geo-field"><input type="date" aria-label="From date" value={scope.start} min={firstDay} max={lastDay} onChange={e => e.target.value && setNow({ start: e.target.value })} /></label></Hint>
      <Hint text="Last day of the window (Eastern). Press Apply to use it."><label className="pw-geo-field"><input type="date" aria-label="To date" value={scope.end} min={firstDay} max={lastDay} onChange={e => e.target.value && setNow({ end: e.target.value })} /></label></Hint>
      <Hint text="Jump to one calendar year."><label className="pw-geo-field"><select aria-label="Year" value="" onChange={e => { const y = e.target.value; if (y) setNow({ start: `${y}-01-01` < firstDay ? firstDay : `${y}-01-01`, end: `${y}-12-31` > lastDay ? lastDay : `${y}-12-31`, bucket: "month" }); }}>
        <option value="">Year…</option>{years.map(y => <option key={y} value={y}>{y}</option>)}</select></label></Hint>
      <div className="pw-geo-period" role="group" aria-label="Step through the record">
        <Hint text="What the window is. Pick a period to show the whole day, week, month, quarter or year that holds the From date; the arrows then step by it."><select aria-label="Period" value={current ?? (whole ? "all" : "custom")} onChange={e => { const v = e.target.value; if (v === "all") { setNow({ start: firstDay, end: lastDay, bucket: "month" }); return; } if (v === "custom") return; const u = v as Period; setUnit(u); goTo(periodStart(scope.start, u), u); }}>
          <option value="all">Whole record</option>
          {PERIODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          {!current && !whole ? <option value="custom">Custom range</option> : null}</select></Hint>
        <Hint text={periodEnd(prevStart, stepUnit) < firstDay ? "This is the first period of the record." : `Previous: ${periodLabel(prevStart, stepUnit)}`} wrap><button type="button" className="pw-button" aria-label="Previous period" disabled={periodEnd(prevStart, stepUnit) < firstDay} onClick={() => goTo(prevStart, stepUnit, true)}>◀</button></Hint>
        <span className="pw-geo-period-label" aria-live="polite">{onPeriod ? periodLabel(here, stepUnit) : `${spanDays(scope).toLocaleString()} days`}</span>
        <Hint text={nextStart > lastDay ? "This is the last period of the record." : `${onPeriod ? "Next" : "Go to"}: ${periodLabel(nextStart, stepUnit)}`} wrap><button type="button" className="pw-button" aria-label="Next period" disabled={nextStart > lastDay} onClick={() => goTo(nextStart, stepUnit, true)}>▶</button></Hint>
      </div>
      <Hint text={dirty ? "Apply every change in the scope (Enter does too)." : "Nothing changed yet. Edit the dates or any filter, then Apply. The arrows apply at once."}><button type="button" className={"pw-button" + (dirty ? " pw-primary" : "")} onClick={apply}>{dirty ? "Apply changes" : "Apply"}</button></Hint>
    </div>
    {(active > 0 || dirty) && <p className="pw-geo-scope-active" role="status">{dirty ? <strong>Not applied yet · </strong> : null}Filters on: {describeScope(scope, names).split(" · ").slice(1).join(" · ") || "none"}</p>}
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
          <Hint text="Every day the export covers. Press Apply to use it."><button type="button" className="pw-button" onClick={() => setNow({ start: firstDay, end: lastDay, bucket: "month" })}>Whole record</button></Hint>
          <Hint text="How the charts group the window. It follows the period you step through (a week or month by day, 3 months by week, a year by month); change it here to override."><label>Chart by <select value={scope.bucket} onChange={e => setNow({ bucket: e.target.value as ScopeState["bucket"] })}>
            <option value="day">day</option><option value="week">week</option><option value="month">month</option><option value="quarter">3 months</option><option value="year">year</option></select></label></Hint>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <Hint text="Keep visits that start inside these hours, Eastern time."><span className="pw-geo-scope-label">Arrival time (Eastern)</span></Hint>
        <div className="pw-geo-scope-row">
          <label>From <select value={scope.hourFrom ?? ""} onChange={e => set({ hourFrom: e.target.value === "" ? null : Number(e.target.value), hourTo: e.target.value === "" ? null : scope.hourTo ?? 24 })}>
            <option value="">any time</option>{HOURS.slice(0, 24).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></label>
          <label>to <select value={scope.hourTo ?? ""} disabled={scope.hourFrom === null} onChange={e => set({ hourTo: Number(e.target.value) })}>
            {HOURS.slice(1).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></label>
          <Hint text="Visits that start between 22:00 and 07:00 Eastern."><button type="button" className="pw-button" onClick={() => set({ hourFrom: 22, hourTo: 7 })}>Night 22–07</button></Hint>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <Hint text="Keep visits at the places you pick (search by address or name), and choose home, away or both."><span className="pw-geo-scope-label">Places</span></Hint>
        <div className="pw-geo-scope-row">
          <div className="pw-geo-field pw-geo-field--wide"><PlaceSearch choices={choices} placeholder="Search a place or address…" onPick={c => set({ locKeys: scope.locKeys.includes(c.loc_key) ? scope.locKeys : [...scope.locKeys, c.loc_key] })} /></div>
          <label><select aria-label="Home or away" value={scope.home} onChange={e => set({ home: e.target.value as ScopeState["home"] })}>
            <option value="any">Home and away</option><option value="exclude">Away only</option><option value="only">Home only</option></select></label>
        </div>
      </div>
      <div className="pw-geo-scope-group">
        <Hint text="Keep visits that start on the ticked weekdays. None ticked means every day."><span className="pw-geo-scope-label">Weekdays</span></Hint>
        <span className="pw-geo-chips" role="group" aria-label="Weekdays">{WEEKDAYS.map(d => <button type="button" key={d} aria-pressed={scope.weekdays.includes(d)} onClick={() => set({ weekdays: toggle(scope.weekdays, d) })}>{d.slice(0, 3)}</button>)}</span>
      </div>
      <div className="pw-geo-scope-group">
        <Hint text="Keep visits within this many miles of one address or home. Set the miles, then pick the place."><span className="pw-geo-scope-label">Within a radius</span></Hint>
        {scope.near ? <span className="pw-geo-chip">within <input type="number" min={0.05} step={0.05} value={scope.near.miles} aria-label="Miles"
            onChange={e => scope.near && set({ near: { ...scope.near, miles: Math.max(0.05, Number(e.target.value) || 0.5) } })} /> mi of {scope.near.label}
            <button type="button" aria-label="Clear radius" onClick={() => set({ near: null })}>×</button></span>
          : <div className="pw-geo-scope-row">
            <label>Within <input type="number" min={0.05} step={0.05} value={miles} aria-label="Miles" onChange={e => setMiles(Math.max(0.05, Number(e.target.value) || 0.5))} /> mi of the place you pick:</label>
            <AddressSearch choices={choices} onPick={(lat, lng, label) => set({ near: { lat, lng, miles, label } })} />
            <select aria-label="Radius around a home base" value="" onChange={e => { const h = homes.find(x => x.id === e.target.value); const p = h && homePoint(h); if (h && p) set({ near: { lat: p[1], lng: p[0], miles, label: `${h.address} (home ${h.start_date}–${h.end_date ?? "now"})` } }); }}>
              <option value="">…or a home</option>{homes.map(h => <option key={h.id} value={h.id}>{h.address} ({h.start_date} – {h.end_date ?? "now"})</option>)}</select>
          </div>}
      </div>
      <div className="pw-geo-scope-group">
        <Hint text="Google's own label on each visit: home, work, inferred, a searched address, or unknown. None ticked means all."><span className="pw-geo-scope-label">Google visit type</span></Hint>
        <span className="pw-geo-chips" role="group" aria-label="Google visit types">{VISIT_TYPES.map(t => <button type="button" key={t} aria-pressed={scope.types.includes(t)} onClick={() => set({ types: toggle(scope.types, t) })}>{t.replace("_", " ").toLowerCase()}</button>)}</span>
      </div>
      <div className="pw-geo-scope-group">
        <Hint text="Keep visits whose stay is between these lengths, in minutes. Leave a box empty for no limit."><span className="pw-geo-scope-label">Length of stay (minutes)</span></Hint>
        <div className="pw-geo-scope-row">
          <label>From <input type="number" min={0} placeholder="0" value={scope.minMin ?? ""} onChange={e => set({ minMin: e.target.value === "" ? null : Number(e.target.value) })} /></label>
          <label>to <input type="number" min={0} placeholder="any" value={scope.maxMin ?? ""} onChange={e => set({ maxMin: e.target.value === "" ? null : Number(e.target.value) })} /></label>
        </div>
      </div>
      <div className="pw-geo-scope-group pw-geo-scope-group--end">
        {menu}
        <Hint text={dirty ? "Apply the filter changes above (Enter does too)." : "Applies the filters above. Dates, Year, Whole record and the period arrows apply at once, so they need no Apply."}><button type="button" className="pw-button pw-primary" onClick={apply}>Apply{dirty ? " changes" : ""}</button></Hint>
        <Hint text="Remove every filter and keep the dates." wrap><button type="button" className="pw-button" disabled={!active && !dirty} onClick={clear}>Clear filters</button></Hint>
      </div>
    </div>}
  </section>;
}
