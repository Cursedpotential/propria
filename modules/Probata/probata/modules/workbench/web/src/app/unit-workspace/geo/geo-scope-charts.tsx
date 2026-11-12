/** Geo Data Charts view (redesign rev 3, owner 2026-11-11 22:10: "the Charts page is noisy"): three charts shown (Visits,
 * Hours at places, Arrivals by time of day), every other chart under Add chart (overnights home and away, late-night starts,
 * stay length, weekday by hour, calendar of days, top places, arrival and departure times, and the anomaly charts in
 * geo-anomaly-charts.tsx). Each chart over time has its own Day / Week / Month / Year grouping and a table view; axis labels
 * are thinned so a whole-record month chart labels years. A second scope (Compare) is drawn beside the first.
 * Inputs: the scope's fn::geo_query result (and the compare scope's), the applied scopes, the view (added charts, groupings,
 * two-phone switch) and its writer. Output: the charts. Effects: loads react-apexcharts; Visits and Hours regroup in the
 * browser from the per-day list (no fetch); the overnight, late-night and night-type charts read fn::geo_query at their own
 * grouping (one cached read per grouping, rows left out); the gap and twin charts read /gaps and /twins when added.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10 (charts from the owner's list, ApexCharts); Charts view Claude Code · Opus 5.5 · 2026-11-12.
 */
import { lazy, Suspense, useMemo, useState, type ReactNode } from "react";
import type { ApexOptions } from "apexcharts";
import { useGeoPart, useGeoQuery, type GeoGap, type GeoQueryResult, type GeoTwin } from "@/lib/geo-client";
import { ANOMALY_CHARTS } from "./geo-anomaly-charts";
import { allBuckets, isoWeek, spanDays, toApiScope, WEEKDAYS, type ScopeState } from "./geo-scope";
import type { ChartBucket, GeoView } from "./geo-view-state";

const Chart = lazy(() => import("react-apexcharts"));
const A = "#5AA8F7", B = "#FFB86B";
const base: ApexOptions = {
  chart: { background: "transparent", foreColor: "#9AA1A9", toolbar: { show: true }, animations: { enabled: false }, fontFamily: "inherit", zoom: { enabled: true } },
  theme: { mode: "dark" }, grid: { borderColor: "rgba(255,255,255,0.08)" }, dataLabels: { enabled: false },
  legend: { position: "top", horizontalAlign: "left", fontSize: "12px" }, tooltip: { theme: "dark" }, xaxis: { labels: { rotate: 0, hideOverlappingLabels: true } },
};
const hourLabel = (h: number) => `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;
const GROUPINGS: Array<[ChartBucket, string]> = [["day", "Day"], ["week", "Week"], ["month", "Month"], ["year", "Year"]];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const BANDS = ["00–03", "03–06", "06–09", "09–12", "12–15", "15–18", "18–21", "21–24"];

/** The charts offered under Add chart, in menu order (Visits, Hours at places and Arrivals by time of day are always shown). */
const EXTRA: Array<[string, string]> = [["overnights", "Overnights, home and away"], ["late", "Late-night starts"], ["stay", "Stay length"], ["weekday-hour", "Weekday by hour"],
  ["calendar", "Calendar of days"], ["top-places", "Top places"], ["arrivals", "Arrival times"], ["departures", "Departure times"],
  ...Object.entries(ANOMALY_CHARTS).map(([id, c]) => [id, c.title] as [string, string])];
/** The charts an old "Anomalies" tab link opens with. */
export const ANOMALY_IDS = Object.keys(ANOMALY_CHARTS);

/** The grouping a chart uses when it has none of its own: by day up to two months, by week up to about half a year, else by month. */
export function autoBucket(scope: ScopeState): ChartBucket { const n = spanDays(scope); return n <= 62 ? "day" : n <= 190 ? "week" : "month"; }
/** A day's bucket label at a grouping, matching the server's (day YYYY-MM-DD, week YYYY-Www, month YYYY-MM, year YYYY). */
const bucketOf = (day: string, b: ChartBucket) => b === "day" ? day : b === "week" ? isoWeek(day) : b === "month" ? day.slice(0, 7) : b === "year" ? day.slice(0, 4)
  : `${day.slice(0, 4)}-Q${Math.floor((Number(day.slice(5, 7)) - 1) / 3) + 1}`;
/** The x axis for a list of bucket labels: only some labels are written, so a long axis stays readable (a month axis over
 * years shows each January as its year; a long day axis shows each 1st of the month). The tooltip still names each bucket. */
function thinAxis(categories: string[], b: ChartBucket): ApexOptions["xaxis"] {
  const n = categories.length;
  const show = (label: string, i: number): string => {
    if (b === "day") { const d = Number(label.slice(8, 10)), m = MONTHS[Number(label.slice(5, 7)) - 1];
      return n <= 16 ? `${m} ${d}` : n <= 62 ? (i % 7 === 0 ? `${m} ${d}` : "") : d === 1 ? (label.slice(5, 7) === "01" || i === 0 ? `${m} ${label.slice(0, 4)}` : m) : ""; }
    if (b === "week") return n <= 16 || i % 4 === 0 ? label.slice(5) : "";
    if (b === "month") return n <= 24 ? MONTHS[Number(label.slice(5, 7)) - 1] + (label.endsWith("-01") || i === 0 ? ` ${label.slice(0, 4)}` : "") : label.endsWith("-01") || i === 0 ? label.slice(0, 4) : "";
    return label;
  };
  const shown = new Map(categories.map((c, i) => [c, show(c, i)]));
  return { categories, labels: { rotate: 0, hideOverlappingLabels: false, formatter: (v: string) => shown.get(v) ?? v }, tooltip: { enabled: false } };
}
/** Every bucket label over one or two scopes' dates, in order. */
const span = (b: ChartBucket, scopes: ScopeState[]) => [...new Set(scopes.flatMap(s => allBuckets(b, s.start, s.end)))].sort();

/** One chart card: title (its description as the title's tooltip), its own controls, a table view when given, and a remove button for added charts. */
function ChartCard({ title, description, controls, table, onRemove, wide = false, children }: { title: string; description?: string; controls?: ReactNode;
  table?: { head: string[]; rows: Array<Array<string | number>> }; onRemove?: () => void; wide?: boolean; children: ReactNode }) {
  const [asTable, setAsTable] = useState(false);
  return <section className={"pw-geo-chart" + (wide ? " pw-geo-chart--wide" : "")}>
    <header className="pw-geo-row"><h3 title={description}>{title}</h3><span className="pw-geo-grow" />{controls}
      {table ? <button type="button" className="pw-geo-btn pw-geo-icon" aria-pressed={asTable} aria-label="Show as table" title="Show as table" onClick={() => setAsTable(!asTable)}>▦</button> : null}
      {onRemove ? <button type="button" className="pw-geo-btn pw-geo-icon" aria-label={`Remove ${title}`} title="Remove" onClick={onRemove}>×</button> : null}</header>
    {asTable && table ? <div className="pw-geo-chart-table"><table className="pw-geo-table"><thead><tr>{table.head.map((h, i) => <th key={h} className={i ? "pw-num" : undefined}>{h}</th>)}</tr></thead>
      <tbody>{table.rows.map(r => <tr key={String(r[0])}>{r.map((v, i) => <td key={i} className={i ? "pw-num" : undefined}>{typeof v === "number" ? v.toLocaleString() : v}</td>)}</tr>)}</tbody></table></div>
      : <Suspense fallback={<p className="pw-geo-empty">Loading chart…</p>}>{children}</Suspense>}
  </section>;
}
/** The Day / Week / Month / Year buttons of one chart. */
const Grouping = ({ value, onChange }: { value: ChartBucket; onChange: (b: ChartBucket) => void }) =>
  <div className="pw-geo-seg" role="group" aria-label="Group by">{GROUPINGS.map(([b, text]) => <button type="button" key={b} aria-pressed={value === b} onClick={() => onChange(b)}>{text}</button>)}</div>;

/** Visits or hours per bucket, regrouped in the browser from the per-day list (no new read). */
function DayChart({ id, title, a, b, scopes, bucket, setBucket, pick, unit }: { id: string; title: string; a: GeoQueryResult; b?: GeoQueryResult; scopes: ScopeState[];
  bucket: ChartBucket; setBucket: (b: ChartBucket) => void; pick: (d: GeoQueryResult["days"][number]) => number; unit: string }) {
  const categories = useMemo(() => span(bucket, scopes), [bucket, scopes]);
  const sum = (q: GeoQueryResult) => { const m = new Map<string, number>(); for (const d of q.days) { const k = bucketOf(d.day.slice(0, 10), bucket); m.set(k, (m.get(k) ?? 0) + pick(d)); } return categories.map(k => Math.round((m.get(k) ?? 0) * 10) / 10); };
  const sa = sum(a), sb = b ? sum(b) : [];
  const series = b ? [{ name: `A ${unit}`, data: sa }, { name: `B ${unit}`, data: sb }] : [{ name: unit, data: sa }];
  return <ChartCard key={id} title={title} controls={<Grouping value={bucket} onChange={setBucket} />}
    table={{ head: [bucket[0].toUpperCase() + bucket.slice(1), ...(b ? ["A", "B"] : [unit])], rows: categories.map((c, i) => [c, sa[i], ...(b ? [sb[i]] : [])]) }}>
    <Chart type="bar" height={240} series={series} options={{ ...base, colors: [A, B], legend: { show: !!b, ...base.legend }, xaxis: thinAxis(categories, bucket) }} />
  </ChartCard>;
}

/** Arrivals (or departures) per 3-hour band of the Eastern day, one column per bucket of the range. Departures are counted on
 * the day the visit started (the read gives the hour a visit ended, not its date). */
function ArrivalHeat({ a, scope }: { a: GeoQueryResult; scope: ScopeState }) {
  const [which, setWhich] = useState<"arrive" | "leave">("arrive");
  const bucket = autoBucket(scope);
  const categories = useMemo(() => allBuckets(bucket, scope.start, scope.end), [bucket, scope]);
  const grid = useMemo(() => {
    const g = BANDS.map(() => new Map<string, number>());
    for (const r of a.arrivals) { const h = which === "arrive" ? r.arrive_h : r.leave_h; const band = Math.min(7, Math.floor(h / 3)); const k = bucketOf(r.start_et.slice(0, 10), bucket); g[band].set(k, (g[band].get(k) ?? 0) + 1); }
    return g;
  }, [a.arrivals, which, bucket]);
  const max = Math.max(1, ...grid.flatMap(m => [...m.values()]));
  const series = BANDS.map((band, i) => ({ name: band, data: categories.map(c => ({ x: c, y: grid[i].get(c) ?? 0 })) })).reverse();
  return <ChartCard title="Arrivals by time of day" wide description="Visits per 3-hour band of the Eastern day; darker is more."
    controls={<div className="pw-geo-seg" role="group" aria-label="Arrivals or departures">{([["arrive", "Arrivals"], ["leave", "Departures"]] as const).map(([v, text]) =>
      <button type="button" key={v} aria-pressed={which === v} onClick={() => setWhich(v)}>{text}</button>)}</div>}
    table={{ head: ["Band", ...categories], rows: BANDS.map((band, i) => [band, ...categories.map(c => grid[i].get(c) ?? 0)]) }}>
    <Chart type="heatmap" height={250} series={series} options={{ ...base, colors: [A], legend: { show: false }, xaxis: { ...thinAxis(categories, bucket), type: "category" },
      plotOptions: { heatmap: { radius: 2, enableShades: true, shadeIntensity: 0.6, colorScale: { min: 0, max, ranges: [{ from: 0, to: 0, color: "#1C1F23", name: "none" }] } } },
      stroke: { width: 1, colors: ["#111316"] } }} />
  </ChartCard>;
}

/** A chart over the scope's per-bucket series at its own grouping: one fn::geo_query read per grouping (cached, rows left out). */
function SeriesChart({ sha, scope, bucket, setBucket, a, title, description, onRemove, render, table }: { sha: string; scope: ScopeState; bucket: ChartBucket; setBucket: (b: ChartBucket) => void;
  a: GeoQueryResult; title: string; description: string; onRemove: () => void; render: (q: GeoQueryResult, categories: string[], xaxis: ApexOptions["xaxis"]) => ReactNode;
  table?: (q: GeoQueryResult, categories: string[]) => { head: string[]; rows: Array<Array<string | number>> } }) {
  const own = useGeoQuery(sha, bucket === a.bucket ? null : toApiScope({ ...scope, bucket }, { limit: 1 }));
  const q = bucket === a.bucket ? a : own.data;
  const categories = useMemo(() => span(bucket, [scope]), [bucket, scope]);
  return <ChartCard title={title} description={description} onRemove={onRemove} controls={<Grouping value={bucket} onChange={setBucket} />} table={q && table ? table(q, categories) : undefined}>
    {q ? render(q, categories, thinAxis(categories, bucket)) : <p className="pw-geo-empty">{own.error ? "Read failed" : "Reading…"}</p>}
  </ChartCard>;
}
const at = (q: GeoQueryResult, categories: string[], pick: (r: GeoQueryResult["series"][number]) => number | undefined) => categories.map(k => { const r = q.series.find(x => x.bucket === k); return r ? pick(r) ?? 0 : 0; });

/** Calendar: one cell per day, weeks across, weekdays down; value = visits that day. */
function calendar(q: GeoQueryResult) {
  if (!q.days.length) return [];
  const byDay = new Map(q.days.map(d => [d.day, d]));
  const start = new Date(`${q.days[0].day}T00:00:00Z`); const end = new Date(`${q.days[q.days.length - 1].day}T00:00:00Z`);
  start.setUTCDate(start.getUTCDate() - ((start.getUTCDay() + 6) % 7));
  const weeks: string[] = []; for (let d = new Date(start); d <= end; d.setUTCDate(d.getUTCDate() + 7)) weeks.push(d.toISOString().slice(0, 10));
  if (weeks.length > 160) return [];
  return WEEKDAYS.slice().reverse().map((day, i) => ({ name: day.slice(0, 3), data: weeks.map(w => {
    const d = new Date(`${w}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + (6 - i)); const key = d.toISOString().slice(0, 10);
    return { x: w, y: byDay.get(key)?.visits ?? 0 };
  }) }));
}

/** The Charts view. */
export function GeoCharts({ sha, a, b, scope, scopeB, view, set, charts }: { sha: string; a: GeoQueryResult; b?: GeoQueryResult; scope: ScopeState; scopeB: ScopeState | null;
  view: GeoView; set: (patch: Partial<GeoView>) => void; charts: string[] }) {
  const scopes = useMemo(() => scopeB ? [scope, scopeB] : [scope], [scope, scopeB]);
  const bucketFor = (id: string) => view.chartBy[id] ?? autoBucket(scope);
  const setBucket = (id: string) => (bk: ChartBucket) => set({ chartBy: { ...view.chartBy, [id]: bk } });
  const remove = (id: string) => () => set({ charts: charts.filter(c => c !== id) });
  const needGaps = charts.some(c => ANOMALY_CHARTS[c]?.needs === "gaps"), needTwins = charts.includes("twins") && view.dual;
  const gaps = useGeoPart<GeoGap[]>(sha, "gaps?which=all&limit=5000", needGaps);
  const twins = useGeoPart<GeoTwin[]>(sha, "twins?limit=5000", needTwins);
  const inScope = (et: string) => et.slice(0, 10) >= scope.start && et.slice(0, 10) <= scope.end;
  const scopedGaps = useMemo(() => (gaps.data ?? []).filter(g => inScope(g.gap_start_et)), [gaps.data, scope]); // eslint-disable-line react-hooks/exhaustive-deps
  const scopedTwins = useMemo(() => (twins.data ?? []).filter(t => inScope(t.time_et)), [twins.data, scope]); // eslint-disable-line react-hooks/exhaustive-deps
  const scatter = (q: GeoQueryResult, field: "arrive_h" | "leave_h") => q.arrivals.map(r => ({ x: Date.parse(r.start_et.replace(" ", "T") + "Z"), y: Math.round(r[field] * 100) / 100 }));
  const hourAxis: ApexOptions = { xaxis: { type: "datetime" }, yaxis: { min: 0, max: 24, tickAmount: 8, reversed: true, labels: { formatter: (v: number) => hourLabel(v) } }, tooltip: { theme: "dark", y: { formatter: (v: number) => hourLabel(v) } } };
  const grid = (q: GeoQueryResult) => WEEKDAYS.slice().reverse().map(day => ({ name: day.slice(0, 3), data: Array.from({ length: 24 }, (_, h) => ({ x: String(h).padStart(2, "0"), y: q.grid.find(g => g.weekday === day && g.hour === h)?.n ?? 0 })) }));

  const extra = (id: string): ReactNode => {
    const anomaly = ANOMALY_CHARTS[id];
    if (anomaly?.grouped) return <SeriesChart key={id} sha={sha} scope={scope} a={a} bucket={bucketFor(id)} setBucket={setBucket(id)} title={anomaly.title} description={anomaly.description} onRemove={remove(id)}
      render={(q, categories, xaxis) => anomaly.render({ query: q, gaps: scopedGaps, twins: scopedTwins, categories, xaxis })} />;
    if (anomaly) { const pending = (anomaly.needs === "gaps" && !gaps.data) || (anomaly.needs === "twins" && view.dual && !twins.data);
      return <ChartCard key={id} title={anomaly.title} description={anomaly.description} onRemove={remove(id)} wide={id === "gaps-time"}>
        {pending ? <p className="pw-geo-empty">{gaps.error || twins.error ? "Read failed" : "Reading…"}</p> : anomaly.render({ query: a, gaps: scopedGaps, twins: scopedTwins, categories: [], xaxis: {} })}</ChartCard>; }
    if (id === "overnights") return <SeriesChart key={id} sha={sha} scope={scope} a={a} bucket={bucketFor(id)} setBucket={setBucket(id)} title="Overnights, home and away" onRemove={remove(id)}
      description="Visits touching 22:00–07:00 Eastern or crossing midnight; at home is within the home radius of the home in effect."
      table={(q, c) => ({ head: ["Period", "At home", "Away"], rows: c.map((k, i) => [k, at(q, c, r => r.overnight_home)[i], at(q, c, r => r.overnight_away)[i]]) })}
      render={(q, c, xaxis) => <Chart type="bar" height={240} series={[{ name: "At home", data: at(q, c, r => r.overnight_home) }, { name: "Away", data: at(q, c, r => r.overnight_away) }]}
        options={{ ...base, chart: { ...base.chart, stacked: true }, colors: ["#58D7AF", "#FF8793"], xaxis }} />} />;
    if (id === "late") return <SeriesChart key={id} sha={sha} scope={scope} a={a} bucket={bucketFor(id)} setBucket={setBucket(id)} title="Late-night starts" onRemove={remove(id)}
      description="Visits starting 23:00–04:59 Eastern." table={(q, c) => ({ head: ["Period", "Late nights"], rows: c.map((k, i) => [k, at(q, c, r => r.late_nights)[i]]) })}
      render={(q, c, xaxis) => <Chart type="bar" height={240} series={[{ name: "Late nights", data: at(q, c, r => r.late_nights) }]} options={{ ...base, colors: ["#C6A0FF"], xaxis }} />} />;
    if (id === "stay") return <ChartCard key={id} title="Stay length" description="How long each visit lasted." onRemove={remove(id)}
      table={{ head: ["Stay", ...(b ? ["A", "B"] : ["Visits"])], rows: a.durations.map((d, i) => [d.bin, d.n, ...(b ? [b.durations[i]?.n ?? 0] : [])]) }}>
      <Chart type="bar" height={240} series={[{ name: b ? "A" : "Visits", data: a.durations.map(d => d.n) }, ...(b ? [{ name: "B", data: b.durations.map(d => d.n) }] : [])]} options={{ ...base, colors: [A, B], xaxis: { categories: a.durations.map(d => d.bin) } }} /></ChartCard>;
    if (id === "weekday-hour") return <ChartCard key={id} title="Weekday by hour" description="Visit starts by Eastern weekday and hour; darker is more." onRemove={remove(id)}>
      <Chart type="heatmap" height={240} series={grid(a)} options={{ ...base, colors: [A], plotOptions: { heatmap: { shadeIntensity: 0.6, radius: 2 } } }} /></ChartCard>;
    if (id === "calendar") { const cal = calendar(a); return <ChartCard key={id} title="Calendar of days" description="Each cell a day (weeks across); darker is more visits. Drawn for ranges of three years or less." onRemove={remove(id)} wide>
      {cal.length ? <Chart type="heatmap" height={200} series={cal} options={{ ...base, colors: [A], xaxis: { type: "category", labels: { rotate: 0, hideOverlappingLabels: true } }, plotOptions: { heatmap: { shadeIntensity: 0.7, radius: 1 } } }} /> : <p className="pw-geo-empty">Range over three years</p>}</ChartCard>; }
    if (id === "top-places") return <ChartCard key={id} title="Top places" description="By visits; address first, Google name beside it." onRemove={remove(id)} wide
      table={{ head: ["Place", "Visits", "Time"], rows: a.top_places.map(p => [p.address ?? p.google_place_name ?? p.loc_key, p.visits, p.total_hm]) }}>
      <Chart type="bar" height={Math.max(220, Math.min(a.top_places.length, 20) * 24)} series={[{ name: "Visits", data: a.top_places.slice(0, 20).map(p => p.visits) }]}
        options={{ ...base, colors: [A], plotOptions: { bar: { horizontal: true } }, xaxis: { categories: a.top_places.slice(0, 20).map(p => [p.address ?? "", p.google_place_name && p.google_place_name !== p.address ? `(${p.google_place_name})` : ""].join(" ").trim() || p.loc_key) } }} /></ChartCard>;
    if (id === "arrivals" || id === "departures") { const f = id === "arrivals" ? "arrive_h" : "leave_h"; return <ChartCard key={id} title={id === "arrivals" ? "Arrival times" : "Departure times"} onRemove={remove(id)} wide
      description="Each dot is a visit: date across, Eastern time of day down.">
      <Chart type="scatter" height={300} series={[{ name: b ? "A" : "Visits", data: scatter(a, f) }, ...(b ? [{ name: "B", data: scatter(b, f) }] : [])]} options={{ ...base, colors: [id === "arrivals" ? A : "#58D7AF", B], markers: { size: 3 }, ...hourAxis }} /></ChartCard>; }
    return null;
  };
  const offered = EXTRA.filter(([id]) => !charts.includes(id));
  return <div className="pw-geo-charts">
    <DayChart id="visits" title="Visits" a={a} b={b} scopes={scopes} bucket={bucketFor("visits")} setBucket={setBucket("visits")} pick={d => d.visits} unit="visits" />
    <DayChart id="hours" title="Hours at places" a={a} b={b} scopes={scopes} bucket={bucketFor("hours")} setBucket={setBucket("hours")} pick={d => d.total_s / 3600} unit="hours" />
    <ArrivalHeat a={a} scope={scope} />
    {charts.map(extra)}
    {offered.length ? <details className="pw-geo-menu pw-geo-chart--wide"><summary className="pw-geo-btn">+ Add chart</summary>
      <div className="pw-geo-menu-list" role="menu">{offered.map(([id, title]) => <button type="button" role="menuitem" key={id}
        onClick={e => { (e.currentTarget.closest("details") as HTMLDetailsElement | null)?.removeAttribute("open"); set({ charts: [...charts, id] }); }}>{title}</button>)}</div></details> : null}
  </div>;
}
