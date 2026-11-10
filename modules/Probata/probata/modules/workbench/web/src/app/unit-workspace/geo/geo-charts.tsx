/** Geo Data charts on ApexCharts (from the owner's chart-library list, 2026-09-14; served from the bundle, no CDN):
 * visits per month by Google type, overnights at home vs away, late-night starts, GPS points per month, and visit starts
 * by Eastern weekday and hour. Inputs: the monthly series and the weekday x hour grid from /api/geo. Output: five charts.
 * Effects: loads react-apexcharts on first use (dynamic import); no fetch of its own.
 * Byline: Claude Code · Opus 5.5 · 2026-11-10.
 */
import { lazy, Suspense, useMemo } from "react";
import type { ApexOptions } from "apexcharts";
import type { GeoMonthly } from "@/lib/geo-client";
import { TYPE_COLORS } from "./geo-colors";

const Chart = lazy(() => import("react-apexcharts"));
const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

const base: ApexOptions = {
  chart: { background: "transparent", foreColor: "#9AA1A9", toolbar: { show: true }, animations: { enabled: false }, fontFamily: "inherit" },
  theme: { mode: "dark" }, grid: { borderColor: "rgba(255,255,255,0.08)" }, dataLabels: { enabled: false },
  legend: { position: "top", horizontalAlign: "left" }, tooltip: { theme: "dark" },
  xaxis: { labels: { rotate: -45, hideOverlappingLabels: true } },
};

function months(series: Array<{ month: string }>): string[] {
  return [...new Set(series.map(row => row.month))].filter(Boolean).sort();
}

/** One titled chart panel. */
function Panel({ title, note, children }: { title: string; note?: string; children: React.ReactNode }) {
  return <section className="pw-geo-chart"><header><h3>{title}</h3>{note && <p>{note}</p>}</header>
    <Suspense fallback={<p className="pw-summary-description">Loading chart…</p>}>{children}</Suspense></section>;
}

export function GeoCharts({ monthly, grid }: { monthly: GeoMonthly; grid: Array<{ weekday: string; hour: number; n: number }> }) {
  const visitMonths = useMemo(() => months(monthly.visits_by_type), [monthly]);
  const types = useMemo(() => [...new Set(monthly.visits_by_type.map(row => row.type ?? "UNKNOWN"))], [monthly]);
  const visitSeries = types.map(type => ({ name: type, data: visitMonths.map(m => monthly.visits_by_type.find(r => r.month === m && (r.type ?? "UNKNOWN") === type)?.n ?? 0) }));
  const nightMonths = months(monthly.overnights);
  const lateMonths = months(monthly.late_night);
  const pointMonths = months(monthly.points);
  const heat = WEEKDAYS.slice().reverse().map(day => ({ name: day, data: Array.from({ length: 24 }, (_, hour) => ({ x: String(hour).padStart(2, "0"), y: grid.find(g => g.weekday === day && g.hour === hour)?.n ?? 0 })) }));
  return <div className="pw-geo-charts">
    <Panel title="Visits per month" note="Top-level visits, by the type Google gave each one. Eastern months.">
      <Chart type="bar" height={300} series={visitSeries} options={{ ...base, chart: { ...base.chart, stacked: true }, colors: types.map(t => TYPE_COLORS[t] ?? "#5AA8F7"), xaxis: { ...base.xaxis, categories: visitMonths } }} />
    </Panel>
    <Panel title="Overnights per month" note="Visits touching 22:00–07:00 Eastern or crossing midnight; at home = within the home radius of the home in effect.">
      <Chart type="bar" height={280} series={[{ name: "At home", data: nightMonths.map(m => monthly.overnights.find(r => r.month === m)?.at_home ?? 0) }, { name: "Away", data: nightMonths.map(m => monthly.overnights.find(r => r.month === m)?.away ?? 0) }]}
        options={{ ...base, chart: { ...base.chart, stacked: true }, colors: ["#58D7AF", "#FF8793"], xaxis: { ...base.xaxis, categories: nightMonths } }} />
    </Panel>
    <Panel title="Late-night starts per month" note="Visits starting 23:00–04:59 Eastern.">
      <Chart type="line" height={260} series={[{ name: "Late-night visits", data: lateMonths.map(m => monthly.late_night.find(r => r.month === m)?.n ?? 0) }]}
        options={{ ...base, colors: ["#C6A0FF"], stroke: { width: 2 }, xaxis: { ...base.xaxis, categories: lateMonths } }} />
    </Panel>
    <Panel title="GPS points per month" note="Points the export recorded; a dip can be a phone off, location off or deleted data.">
      <Chart type="area" height={260} series={[{ name: "Points", data: pointMonths.map(m => monthly.points.find(r => r.month === m)?.n ?? 0) }]}
        options={{ ...base, colors: ["#5AA8F7"], stroke: { width: 1.5 }, fill: { opacity: 0.25 }, xaxis: { ...base.xaxis, categories: pointMonths } }} />
    </Panel>
    <Panel title="Visit starts by weekday and hour" note="Eastern time; darker = more visits starting in that hour.">
      <Chart type="heatmap" height={300} series={heat} options={{ ...base, colors: ["#5AA8F7"], xaxis: { labels: { rotate: 0 } }, plotOptions: { heatmap: { shadeIntensity: 0.6, radius: 2 } } }} />
    </Panel>
  </div>;
}
