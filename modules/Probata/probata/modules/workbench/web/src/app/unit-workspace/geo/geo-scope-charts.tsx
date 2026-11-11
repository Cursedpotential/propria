/** Geo Data charts inside the scope bar's scope (and a second scope when comparing): visits and time per bucket,
 * overnights at home vs away, late nights, arrival and departure times, stay length, a calendar of days visited, visits by
 * weekday and hour, and the top places. Inputs: one or two fn::geo_query results with their descriptions. Output: the
 * charts. Effects: loads react-apexcharts on first use; no fetch.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10. Charts from the owner's list (ApexCharts), served from the bundle.
 */
import { lazy, Suspense, type ReactNode } from "react";
import type { ApexOptions } from "apexcharts";
import type { GeoQueryResult } from "@/lib/geo-client";
import { addDays, allBuckets, WEEKDAYS } from "./geo-scope";

const Chart = lazy(() => import("react-apexcharts"));
const A = "#5AA8F7", B = "#FFB86B";
const base: ApexOptions = {
  chart: { background: "transparent", foreColor: "#9AA1A9", toolbar: { show: true }, animations: { enabled: false }, fontFamily: "inherit", zoom: { enabled: true } },
  theme: { mode: "dark" }, grid: { borderColor: "rgba(255,255,255,0.08)" }, dataLabels: { enabled: false },
  legend: { position: "top", horizontalAlign: "left" }, tooltip: { theme: "dark" }, xaxis: { labels: { rotate: -45, hideOverlappingLabels: true } },
};
const hourLabel = (h: number) => `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;

function Panel({ title, note, children, wide = false }: { title: string; note?: string; children: ReactNode; wide?: boolean }) {
  return <section className={"pw-geo-chart" + (wide ? " pw-geo-chart--wide" : "")}><header><h3>{title}</h3>{note && <p>{note}</p>}</header>
    <Suspense fallback={<p className="pw-summary-description">Loading chart…</p>}>{children}</Suspense></section>;
}

/** Per-bucket series of A (and B), aligned on the union of buckets. */
function aligned(a: GeoQueryResult, b: GeoQueryResult | undefined, pick: (row: GeoQueryResult["series"][number]) => number) {
  // Every bucket in the window, empty ones included, plus any the server returned outside it.
  const toDay = a.to_et.slice(11, 16) === "00:00" ? addDays(a.to_et.slice(0, 10), -1) : a.to_et.slice(0, 10);
  const span = a.from_et && a.to_et ? allBuckets(a.bucket, a.from_et.slice(0, 10), toDay) : [];
  const buckets = [...new Set([...span, ...a.series.map(r => r.bucket), ...(b?.series.map(r => r.bucket) ?? [])])].sort();
  const val = (q: GeoQueryResult, k: string) => { const r = q.series.find(x => x.bucket === k); return r ? pick(r) : 0; };
  return { buckets, a: buckets.map(k => val(a, k)), b: b ? buckets.map(k => val(b, k)) : [] };
}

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

export function GeoScopeCharts({ a, b, labelA, labelB }: { a: GeoQueryResult; b?: GeoQueryResult; labelA: string; labelB?: string }) {
  const nameA = b ? "Scope A" : "Visits", nameB = "Scope B";
  const visits = aligned(a, b, r => r.visits);
  const hours = aligned(a, b, r => Math.round(r.total_s / 360) / 10);
  const nightsA = aligned(a, undefined, r => r.overnight_home), awayA = aligned(a, undefined, r => r.overnight_away);
  const late = aligned(a, b, r => r.late_nights);
  const xcat = { ...base.xaxis, categories: visits.buckets };
  const pair = (s: { a: number[]; b: number[] }, label: string) => b ? [{ name: `${nameA} ${label}`, data: s.a }, { name: `${nameB} ${label}`, data: s.b }] : [{ name: label, data: s.a }];
  const scatter = (q: GeoQueryResult, field: "arrive_h" | "leave_h") => q.arrivals.map(r => ({ x: Date.parse(r.start_et.replace(" ", "T") + "Z"), y: Math.round(r[field] * 100) / 100 }));
  const grid = (q: GeoQueryResult) => WEEKDAYS.slice().reverse().map(day => ({ name: day.slice(0, 3), data: Array.from({ length: 24 }, (_, h) => ({ x: String(h).padStart(2, "0"), y: q.grid.find(g => g.weekday === day && g.hour === h)?.n ?? 0 })) }));
  const cal = calendar(a);
  return <div className="pw-geo-charts">
    <p className="pw-geo-scope-summary pw-geo-chart--wide"><strong>{labelA}</strong>: {a.total_visits.toLocaleString()} visits at {a.places} places on {a.days_with_visits} days · {a.total_time_hm} · {a.overnights} overnights · {a.late_nights} late nights
      {b && <><br /><strong>{labelB}</strong>: {b.total_visits.toLocaleString()} visits at {b.places} places on {b.days_with_visits} days · {b.total_time_hm} · {b.overnights} overnights · {b.late_nights} late nights</>}</p>
    <Panel title={`Visits per ${a.bucket}`} note="Top-level visits in the scope; Eastern buckets.">
      <Chart type="bar" height={280} series={pair(visits, "visits")} options={{ ...base, colors: [A, B], xaxis: xcat }} />
    </Panel>
    <Panel title={`Hours spent per ${a.bucket}`} note="Sum of stay lengths in the scope.">
      <Chart type="bar" height={280} series={pair(hours, "hours")} options={{ ...base, colors: [A, B], xaxis: xcat }} />
    </Panel>
    <Panel title={`Overnights per ${a.bucket}${b ? " (scope A)" : ""}`} note="Visits touching 22:00–07:00 ET or crossing midnight; at home = within the home radius of the home in effect.">
      <Chart type="bar" height={280} series={[{ name: "At home", data: nightsA.a }, { name: "Away", data: awayA.a }]} options={{ ...base, chart: { ...base.chart, stacked: true }, colors: ["#58D7AF", "#FF8793"], xaxis: { ...base.xaxis, categories: nightsA.buckets } }} />
    </Panel>
    <Panel title={`Late-night starts per ${a.bucket}`} note="Visits starting 23:00–04:59 ET.">
      <Chart type="line" height={280} series={pair(late, "late nights")} options={{ ...base, colors: ["#C6A0FF", B], stroke: { width: 2 }, xaxis: xcat }} />
    </Panel>
    <Panel title="Arrival times" note="Each dot is a visit: date across, Eastern arrival time down. Clusters show routines; outliers stand out." wide>
      <Chart type="scatter" height={320} series={[{ name: b ? `${nameA} arrivals` : "Arrivals", data: scatter(a, "arrive_h") }, ...(b ? [{ name: `${nameB} arrivals`, data: scatter(b, "arrive_h") }] : [])]}
        options={{ ...base, colors: [A, B], markers: { size: 3 }, xaxis: { type: "datetime" }, yaxis: { min: 0, max: 24, tickAmount: 8, reversed: true, labels: { formatter: (v: number) => hourLabel(v) } }, tooltip: { theme: "dark", y: { formatter: (v: number) => hourLabel(v) } } }} />
    </Panel>
    <Panel title="Departure times" note="Same visits, Eastern departure time." wide>
      <Chart type="scatter" height={300} series={[{ name: b ? `${nameA} departures` : "Departures", data: scatter(a, "leave_h") }, ...(b ? [{ name: `${nameB} departures`, data: scatter(b, "leave_h") }] : [])]}
        options={{ ...base, colors: ["#58D7AF", B], markers: { size: 3 }, xaxis: { type: "datetime" }, yaxis: { min: 0, max: 24, tickAmount: 8, reversed: true, labels: { formatter: (v: number) => hourLabel(v) } }, tooltip: { theme: "dark", y: { formatter: (v: number) => hourLabel(v) } } }} />
    </Panel>
    <Panel title="Stay length" note="How long each visit lasted.">
      <Chart type="bar" height={260} series={[{ name: b ? nameA : "Visits", data: a.durations.map(d => d.n) }, ...(b ? [{ name: nameB, data: b.durations.map(d => d.n) }] : [])]} options={{ ...base, colors: [A, B], xaxis: { categories: a.durations.map(d => d.bin) } }} />
    </Panel>
    <Panel title="Visit starts by weekday and hour" note="Eastern time; darker = more visits starting then.">
      <Chart type="heatmap" height={260} series={grid(a)} options={{ ...base, colors: [A], xaxis: { labels: { rotate: 0 } }, plotOptions: { heatmap: { shadeIntensity: 0.6, radius: 2 } } }} />
    </Panel>
    <Panel title="Calendar of days visited" note={cal.length ? "Each cell a day (weeks across); darker = more visits. Narrow the time window to see more detail." : "Narrow the time window to three years or less to draw the calendar."} wide>
      {cal.length ? <Chart type="heatmap" height={220} series={cal} options={{ ...base, colors: [A], xaxis: { type: "category", labels: { rotate: -45, hideOverlappingLabels: true } }, plotOptions: { heatmap: { shadeIntensity: 0.7, radius: 1 } } }} /> : <p className="pw-summary-description">—</p>}
    </Panel>
    <Panel title="Top places in the scope" note="By visits; address first, Google name beside it." wide>
      <Chart type="bar" height={Math.max(220, Math.min(a.top_places.length, 20) * 26)} series={[{ name: "Visits", data: a.top_places.slice(0, 20).map(p => p.visits) }]}
        options={{ ...base, colors: [A], plotOptions: { bar: { horizontal: true } }, xaxis: { categories: a.top_places.slice(0, 20).map(p => [p.address ?? "", p.google_place_name && p.google_place_name !== p.address ? `(${p.google_place_name})` : ""].join(" ").trim() || p.loc_key) } }} />
    </Panel>
  </div>;
}
