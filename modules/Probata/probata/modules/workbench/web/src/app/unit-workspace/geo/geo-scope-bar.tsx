/** Geo Data filter bar: the dates and filters every view follows. One row holds the period (Day / Week / Month / 3 months /
 * Year / All), the arrows and the period's name, From and To, the Filters button with its count, Compare, Reset and Apply;
 * under it the Filters panel (arrival time, night type, home or away, stay length, places, radius, weekdays, Google visit
 * types), the applied filters as pills with the scope's counts, and the month strip (visits per month for the whole record,
 * the applied range highlighted; a click on a month puts that month in From and To).
 * Rule (owner 2026-11-11 21:54, 12:38): every edit waits for Apply; Apply is grey until something changed and Reset drops the
 * pending edits; only the arrows apply at once (they move the window and take any pending edit with them).
 * Inputs: the applied scope, the record's first and last time, the visited-location choices, the home bases, the scope's
 * query result (counts), the monthly read (month strip), and optional Compare / Stop controls. Output: the bar; Apply and the
 * arrows call onChange with the new scope. Effects: the radius search reads GET /api/geo/address-search; nothing else (the
 * parent writes the scope to the URL).
 * Byline: Claude Code · Opus 5.5 · 2026-11-10; redesign rev 3 (owner-approved mockup 2026-11-11) Claude Code · Opus 5.5 · 2026-11-12.
 */
import { type ReactNode, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { GeoHome, GeoLocationChoice, GeoMonthly, GeoQueryResult } from "@/lib/geo-client";
import { allBuckets, NIGHT_LABELS, VISIT_TYPES, WEEKDAYS, type NightLabel, type ScopeState } from "./geo-scope";

const HOURS = Array.from({ length: 25 }, (_, h) => h);
const pad = (h: number) => `${String(h).padStart(2, "0")}:00`;

type Period = "day" | "week" | "month" | "quarter" | "year";
const PERIODS: Array<[Period | "all", string]> = [["day", "Day"], ["week", "Week"], ["month", "Month"], ["quarter", "3 months"], ["year", "Year"], ["all", "All"]];
/** The series bucket that suits each window (owner 2026-11-11: a week charted by day, not one monthly bar). */
const CHART_FOR: Record<Period, ScopeState["bucket"]> = { day: "day", week: "day", month: "day", quarter: "week", year: "month" };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const iso = (d: Date) => d.toISOString().slice(0, 10);
const utc = (day: string) => new Date(`${day}T00:00:00Z`);
/** First day of the calendar period holding `day`: the day, its Monday, the 1st of its month, quarter or year. */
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
/** A period's name: "May 1, 2024", "Apr 29 – May 5, 2024", "May 2024", "Apr – Jun 2024", "2024". */
function periodLabel(start: string, unit: Period): string {
  const d = utc(start), y = d.getUTCFullYear(), m = d.getUTCMonth();
  if (unit === "day") return `${MONTHS[m]} ${d.getUTCDate()}, ${y}`;
  if (unit === "week") { const e = utc(periodEnd(start, "week")); return `${MONTHS[m]} ${d.getUTCDate()} – ${MONTHS[e.getUTCMonth()]} ${e.getUTCDate()}, ${e.getUTCFullYear()}`; }
  if (unit === "month") return `${MONTHS[m]} ${y}`;
  if (unit === "quarter") return `${MONTHS[m]} – ${MONTHS[m + 2]} ${y}`;
  return String(y);
}

/** A home base's [lng, lat], whichever shape the API sent. */
export function homePoint(home: GeoHome): [number, number] | null {
  const loc = home.location as unknown;
  if (Array.isArray(loc)) return [Number(loc[0]), Number(loc[1])];
  if (loc && typeof loc === "object" && Array.isArray((loc as { coordinates?: unknown }).coordinates)) { const c = (loc as { coordinates: [number, number] }).coordinates; return [Number(c[0]), Number(c[1])]; }
  return null;
}

/** One searchable picker over the visited locations: real address first, Google name beside it, visit count. */
function PlaceSearch({ choices, onPick }: { choices: GeoLocationChoice[]; onPick: (choice: GeoLocationChoice) => void }) {
  const [q, setQ] = useState("");
  const matches = useMemo(() => {
    const needle = q.trim().toLowerCase();
    if (!needle) return [];
    return choices.filter(c => [c.address, c.google_place_name, c.place_name, c.google_address].some(t => t?.toLowerCase().includes(needle))).slice(0, 12);
  }, [q, choices]);
  return <div className="pw-geo-search">
    <input type="search" value={q} placeholder="Search place or address" onChange={e => setQ(e.target.value)} aria-label="Places" />
    {matches.length > 0 && <ul role="listbox">{matches.map(c => <li key={c.loc_key}><button type="button" onClick={() => { onPick(c); setQ(""); }}>
      <strong>{c.address ?? c.google_address ?? c.place_name ?? c.loc_key}</strong>
      <span>{c.google_place_name && c.google_place_name !== c.address ? `${c.google_place_name} · ` : ""}{c.visits} visits</span>
    </button></li>)}</ul>}
  </div>;
}

interface AddressHit { address: string; point?: { coordinates: [number, number] } | null; records?: number; sources?: string[] }
/** The radius centre picker: every address any recorded point, visit spot or Google place resolved to (GET
 * /api/geo/address-search), plus the visited places, so a GPS fix's address can be the centre (owner 2026-11-11). */
function AddressSearch({ choices, onPick }: { choices: GeoLocationChoice[]; onPick: (lat: number, lng: number, label: string) => void }) {
  const [q, setQ] = useState("");
  const needle = q.trim().toLowerCase();
  const search = useQuery({
    queryKey: ["geo", "address-search", needle], enabled: needle.length >= 3, staleTime: 300_000, retry: false,
    queryFn: async ({ signal }) => { const r = await fetch(`/api/geo/address-search?q=${encodeURIComponent(needle)}&limit=12`, { credentials: "same-origin", signal, headers: { Accept: "application/json" } });
      return r.ok ? ((await r.json()) as AddressHit[]) : []; },
  });
  const local = needle.length >= 2 ? choices.filter(c => [c.address, c.google_place_name, c.place_name, c.google_address].some(t => t?.toLowerCase().includes(needle))).slice(0, 6) : [];
  const seen = new Set(local.map(c => (c.address ?? "").toLowerCase()));
  const remote = needle.length >= 3 ? (search.data ?? []).filter(h => h.point && !seen.has(h.address.toLowerCase())) : [];
  return <div className="pw-geo-search pw-geo-grow">
    <input type="search" value={q} placeholder="Address, place or home base" onChange={e => setQ(e.target.value)} aria-label="Radius centre" />
    {(local.length > 0 || remote.length > 0 || search.isFetching) && <ul role="listbox">
      {local.map(c => <li key={c.loc_key}><button type="button" onClick={() => { if (c.lat !== null && c.lat !== undefined && c.lng !== null && c.lng !== undefined) { onPick(c.lat, c.lng, c.address ?? c.google_place_name ?? c.loc_key); setQ(""); } }}>
        <strong>{c.address ?? c.google_address ?? c.place_name ?? c.loc_key}</strong><span>visited place · {c.visits} visits</span></button></li>)}
      {remote.map(h => <li key={h.address}><button type="button" onClick={() => { const [lng, lat] = h.point!.coordinates; onPick(lat, lng, h.address); setQ(""); }}>
        <strong>{h.address}</strong><span>{(h.sources ?? []).includes("google") ? "Google place" : "resolved address"}{h.records ? ` · ${h.records} records` : ""}</span></button></li>)}
      {search.isFetching ? <li><span className="pw-geo-search-busy">Searching…</span></li> : null}
    </ul>}
  </div>;
}

/** The month strip: visits per month over the whole record, the applied range highlighted, a year label at each January.
 * A click on a month puts that month in From and To (it waits for Apply like any other edit). */
function MonthStrip({ monthly, first, last, applied, onPick }: { monthly: GeoMonthly; first: string; last: string; applied: ScopeState; onPick: (month: string) => void }) {
  const months = useMemo(() => allBuckets("month", first, last), [first, last]);
  const counts = useMemo(() => { const m = new Map<string, number>(); for (const r of monthly.visits_by_type) m.set(r.month, (m.get(r.month) ?? 0) + r.n); return m; }, [monthly]);
  const max = Math.max(1, ...months.map(m => counts.get(m) ?? 0));
  const on = (m: string) => m >= applied.start.slice(0, 7) && m <= applied.end.slice(0, 7);
  const name = (m: string) => `${MONTHS[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
  return <div className="pw-geo-strip" role="group" aria-label="Visits per month, whole record">
    <div className="pw-geo-strip-bars">{months.map(m => { const n = counts.get(m) ?? 0; return <button type="button" key={m} className={on(m) ? "is-on" : undefined}
      title={`${name(m)} · ${n.toLocaleString()} visits`} aria-label={`${name(m)}, ${n} visits`} onClick={() => onPick(m)}
      style={{ height: `${n ? Math.max(6, (n / max) * 100) : 0}%` }} />; })}</div>
    <div className="pw-geo-strip-years" aria-hidden="true">{months.map((m, i) => (m.endsWith("-01") || i === 0) && <span key={m} style={{ left: `${(i / months.length) * 100}%` }}>{m.slice(0, 4)}</span>)}</div>
  </div>;
}

/** The cleared filters (dates and series bucket kept). */
const NO_FILTERS: Partial<ScopeState> = { hourFrom: null, hourTo: null, weekdays: [], locKeys: [], near: null, home: "any", types: [], minMin: null, maxMin: null, overnightOnly: false, lateOnly: false, night: "" };

export function GeoScopeBar({ scope: applied, onChange, first, last, choices, homes, counts, fetching = false, monthly, label, compare }: {
  scope: ScopeState; onChange: (next: ScopeState) => void; first: string; last: string; choices: GeoLocationChoice[]; homes: GeoHome[];
  counts?: GeoQueryResult; fetching?: boolean; monthly?: GeoMonthly; label?: string; compare?: ReactNode;
}) {
  const [pending, setPending] = useState<Partial<ScopeState>>({});
  const scope: ScopeState = { ...applied, ...pending };
  const set = (patch: Partial<ScopeState>) => setPending(prev => ({ ...prev, ...patch }));
  const dirty = (Object.keys(pending) as Array<keyof ScopeState>).some(k => JSON.stringify(pending[k]) !== JSON.stringify(applied[k]));
  const apply = () => { if (dirty) onChange(scope); setPending({}); };
  const stepTo = (patch: Partial<ScopeState>) => { onChange({ ...scope, ...patch }); setPending({}); };
  const [unit, setUnit] = useState<Period>("month"); // the arrows' step on a custom range
  const [miles, setMiles] = useState(0.5);
  const [open, setOpen] = useState(false);
  const firstDay = first.slice(0, 10), lastDay = last.slice(0, 10);
  const clampS = (d: string) => (d < firstDay ? firstDay : d), clampE = (d: string) => (d > lastDay ? lastDay : d);
  const goTo = (start: string, u: Period, now = false) => (now ? stepTo : set)({ start: clampS(start), end: clampE(periodEnd(start, u)), bucket: CHART_FOR[u] });
  // What the window is right now: one calendar period (clamped to the record's ends), the whole record, or a custom range.
  const isPeriod = (u: Period) => { const st = periodStart(scope.start, u); return scope.start === clampS(st) && scope.end === clampE(periodEnd(st, u)) && periodStart(scope.end, u) === st; };
  const whole = scope.start === firstDay && scope.end === lastDay;
  const current: Period | null = whole ? null : (["day", "week", "month", "quarter", "year"] as Period[]).find(isPeriod) ?? null;
  const stepUnit = current ?? unit;
  const here = periodStart(scope.start, stepUnit);
  const prevStart = shiftPeriod(here, stepUnit, -1), nextStart = current ? shiftPeriod(here, stepUnit, 1) : here;
  const byKey = useMemo(() => new Map(choices.map(c => [c.loc_key, c])), [choices]);
  const toggle = (list: string[], value: string) => list.includes(value) ? list.filter(v => v !== value) : [...list, value];
  const active = [scope.hourFrom !== null, scope.weekdays.length > 0, scope.locKeys.length > 0, scope.near !== null, scope.home !== "any",
    scope.types.length > 0, scope.minMin !== null || scope.maxMin !== null, scope.overnightOnly, scope.lateOnly, scope.night !== ""].filter(Boolean).length;
  const arrival = scope.hourFrom === null ? "any" : scope.hourFrom === 22 && scope.hourTo === 7 ? "night" : "custom";
  // The filters as pills (the edited state); × removes one, and the change waits for Apply like any other edit.
  const pills: Array<[string, Partial<ScopeState>]> = [
    ...(scope.hourFrom !== null && scope.hourTo !== null ? [[arrival === "night" ? "Night arrivals" : `Arrivals ${pad(scope.hourFrom)}–${pad(scope.hourTo)}`, { hourFrom: null, hourTo: null }] as [string, Partial<ScopeState>]] : []),
    ...(scope.night ? [[NIGHT_LABELS.find(n => n[0] === scope.night)?.[1] ?? scope.night, { night: "" as NightLabel }] as [string, Partial<ScopeState>]] : []),
    ...(scope.home !== "any" ? [[scope.home === "only" ? "Home" : "Away", { home: "any" as const }] as [string, Partial<ScopeState>]] : []),
    ...(scope.minMin !== null || scope.maxMin !== null ? [[`Stay ${scope.minMin ?? 0}–${scope.maxMin ?? "∞"} min`, { minMin: null, maxMin: null }] as [string, Partial<ScopeState>]] : []),
    ...scope.locKeys.map(key => [byKey.get(key)?.address ?? byKey.get(key)?.google_place_name ?? key, { locKeys: scope.locKeys.filter(k => k !== key) }] as [string, Partial<ScopeState>]),
    ...(scope.near ? [[`Within ${scope.near.miles} mi of ${scope.near.label}`, { near: null }] as [string, Partial<ScopeState>]] : []),
    ...(scope.weekdays.length ? [[scope.weekdays.map(d => d.slice(0, 3)).join(", "), { weekdays: [] }] as [string, Partial<ScopeState>]] : []),
    ...(scope.types.length ? [[scope.types.map(t => t.replaceAll("_", " ").toLowerCase()).join(", "), { types: [] }] as [string, Partial<ScopeState>]] : []),
    ...(scope.overnightOnly ? [["Overnights", { overnightOnly: false }] as [string, Partial<ScopeState>]] : []),
    ...(scope.lateOnly ? [["Late nights", { lateOnly: false }] as [string, Partial<ScopeState>]] : []),
  ];
  const c = counts;
  return <section className="pw-geo-card pw-geo-bar" aria-label={label ?? "Date range and filters"} onKeyDown={e => { if (e.key === "Enter" && (e.target as HTMLElement).tagName === "INPUT") { e.preventDefault(); apply(); } }}>
    <div className="pw-geo-row">
      {label ? <strong className="pw-geo-bar-label">{label}</strong> : null}
      <div className="pw-geo-seg" role="group" aria-label="Period">{PERIODS.map(([p, text]) => <button type="button" key={p} aria-pressed={p === "all" ? whole : current === p}
        onClick={() => { if (p === "all") { set({ start: firstDay, end: lastDay, bucket: "month" }); return; } setUnit(p); goTo(periodStart(scope.start, p), p); }}>{text}</button>)}</div>
      <button type="button" className="pw-geo-btn pw-geo-icon" aria-label="Previous period" disabled={whole || periodEnd(prevStart, stepUnit) < firstDay} onClick={() => goTo(prevStart, stepUnit, true)}>‹</button>
      <span className="pw-geo-period-label" aria-live="polite">{whole ? "All dates" : current ? periodLabel(here, current) : "Custom range"}</span>
      <button type="button" className="pw-geo-btn pw-geo-icon" aria-label="Next period" disabled={whole || nextStart > lastDay} onClick={() => goTo(nextStart, stepUnit, true)}>›</button>
      <span className="pw-geo-divider" aria-hidden="true" />
      <input type="date" aria-label="From" value={scope.start} min={firstDay} max={lastDay} onChange={e => e.target.value && set({ start: e.target.value })} />
      <span className="pw-geo-muted">–</span>
      <input type="date" aria-label="To" value={scope.end} min={firstDay} max={lastDay} onChange={e => e.target.value && set({ end: e.target.value })} />
      <span className="pw-geo-divider" aria-hidden="true" />
      <button type="button" className="pw-geo-btn" aria-expanded={open} onClick={() => setOpen(!open)}>Filters{active ? <span className="pw-geo-count">{active}</span> : null}</button>
      {compare}
      <span className="pw-geo-grow" />
      {dirty ? <button type="button" className="pw-geo-btn pw-geo-quiet" onClick={() => setPending({})}>Reset</button> : null}
      <button type="button" className={"pw-geo-btn" + (dirty ? " pw-geo-primary" : "")} disabled={!dirty} onClick={apply}>Apply</button>
    </div>
    {open && <div className="pw-geo-filters">
      <div><span className="pw-geo-label">Arrival time</span>
        <div className="pw-geo-row">
          <select aria-label="Arrival time" value={arrival} onChange={e => { const v = e.target.value; set(v === "any" ? { hourFrom: null, hourTo: null } : v === "night" ? { hourFrom: 22, hourTo: 7 } : { hourFrom: scope.hourFrom ?? 0, hourTo: scope.hourTo ?? 24 }); }}>
            <option value="any">Any time</option><option value="night">Night, 22:00 – 07:00</option><option value="custom">Custom hours</option></select>
          {arrival === "custom" && <>
            <select aria-label="Arrivals from" value={scope.hourFrom ?? 0} onChange={e => set({ hourFrom: Number(e.target.value) })}>{HOURS.slice(0, 24).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select>
            <span className="pw-geo-muted">–</span>
            <select aria-label="Arrivals to" value={scope.hourTo ?? 24} onChange={e => set({ hourTo: Number(e.target.value) })}>{HOURS.slice(1).map(h => <option key={h} value={h}>{pad(h)}</option>)}</select></>}
        </div></div>
      <div><span className="pw-geo-label">Night type</span>
        <select aria-label="Night type" className="pw-geo-full" value={scope.night} onChange={e => set({ night: e.target.value as NightLabel, overnightOnly: false, lateOnly: false })}>
          {NIGHT_LABELS.map(([value, text, rule]) => <option key={value} value={value} title={rule}>{value ? text : "Any"}</option>)}</select></div>
      <div><span className="pw-geo-label">Location</span>
        <div className="pw-geo-seg" role="group" aria-label="Home or away">{([["any", "Any"], ["exclude", "Away"], ["only", "Home"]] as const).map(([v, text]) =>
          <button type="button" key={v} aria-pressed={scope.home === v} onClick={() => set({ home: v })}>{text}</button>)}</div></div>
      <div><span className="pw-geo-label">Length of stay, minutes</span>
        <div className="pw-geo-row">
          <input type="number" min={0} placeholder="Min" aria-label="Minimum minutes" value={scope.minMin ?? ""} onChange={e => set({ minMin: e.target.value === "" ? null : Number(e.target.value) })} />
          <span className="pw-geo-muted">–</span>
          <input type="number" min={0} placeholder="Max" aria-label="Maximum minutes" value={scope.maxMin ?? ""} onChange={e => set({ maxMin: e.target.value === "" ? null : Number(e.target.value) })} />
        </div></div>
      <div><span className="pw-geo-label">Places</span>
        <PlaceSearch choices={choices} onPick={p => set({ locKeys: scope.locKeys.includes(p.loc_key) ? scope.locKeys : [...scope.locKeys, p.loc_key] })} /></div>
      <div><span className="pw-geo-label">Within radius</span>
        {scope.near ? <span className="pw-geo-pill">Within <input type="number" min={0.05} step={0.05} value={scope.near.miles} aria-label="Miles"
            onChange={e => scope.near && set({ near: { ...scope.near, miles: Math.max(0.05, Number(e.target.value) || 0.5) } })} /> mi of {scope.near.label}
            <button type="button" aria-label="Clear radius" onClick={() => set({ near: null })}>×</button></span>
          : <div className="pw-geo-row">
            <input type="number" min={0.05} step={0.05} value={miles} aria-label="Miles" onChange={e => setMiles(Math.max(0.05, Number(e.target.value) || 0.5))} />
            <span className="pw-geo-muted">mi of</span>
            <AddressSearch choices={choices} onPick={(lat, lng, text) => set({ near: { lat, lng, miles, label: text } })} />
            <select aria-label="Home base as the radius centre" value="" onChange={e => { const h = homes.find(x => x.id === e.target.value); const p = h && homePoint(h); if (h && p) set({ near: { lat: p[1], lng: p[0], miles, label: h.address } }); }}>
              <option value="">Home base</option>{homes.map(h => <option key={h.id} value={h.id}>{h.address} ({h.start_date} – {h.end_date ?? "now"})</option>)}</select>
          </div>}</div>
      <div><span className="pw-geo-label">Weekdays</span>
        <div className="pw-geo-checks">{WEEKDAYS.map(d => <label key={d} className="pw-geo-check"><input type="checkbox" checked={scope.weekdays.includes(d)} onChange={() => set({ weekdays: toggle(scope.weekdays, d) })} />{d.slice(0, 3)}</label>)}</div></div>
      <div><span className="pw-geo-label">Google visit type</span>
        <div className="pw-geo-checks">{VISIT_TYPES.map(t => <label key={t} className="pw-geo-check"><input type="checkbox" checked={scope.types.includes(t)} onChange={() => set({ types: toggle(scope.types, t) })} />{t.replaceAll("_", " ").toLowerCase()}</label>)}</div></div>
      <div className="pw-geo-filters-end"><button type="button" className="pw-geo-btn pw-geo-quiet" disabled={!active} onClick={() => set(NO_FILTERS)}>Clear all filters</button></div>
    </div>}
    <div className="pw-geo-row pw-geo-applied">
      {pills.map(([text, undo]) => <span className="pw-geo-pill" key={text}><span>{text}</span><button type="button" aria-label={`Remove filter: ${text}`} onClick={() => set(undo)}>×</button></span>)}
      <span className="pw-geo-muted" role="status">{fetching ? "Reading…" : c ? `${c.total_visits.toLocaleString()} visits · ${c.places.toLocaleString()} places · ${c.days_with_visits.toLocaleString()} days · ${c.total_time_hm} · ${c.overnights} overnights · ${c.late_nights} late nights${c.truncated ? " · first 2,000 listed" : ""}` : ""}</span>
    </div>
    {monthly ? <MonthStrip monthly={monthly} first={firstDay} last={lastDay} applied={applied}
      onPick={m => { const s = `${m}-01`; set({ start: clampS(s), end: clampE(periodEnd(s, "month")), bucket: "day" }); }} /> : null}
  </section>;
}
