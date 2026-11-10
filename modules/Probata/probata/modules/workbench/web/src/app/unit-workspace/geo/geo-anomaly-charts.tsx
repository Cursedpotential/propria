/** Geo Data anomaly charts: the night labels per period, data gaps (date against length, per month, by start hour), and
 * the two-phone signal (twin fixes per month). Inputs: the scope's fn::geo_query result, and the gap rows (geo_gap) and
 * twin rows already limited to the scope's dates. Output: the charts. Effects: loads react-apexcharts; no fetch.
 * When to use: the Anomalies tab; the general visit charts are geo-scope-charts.tsx.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 12:32: "start graphing the anomalies also".
 */
import { lazy, Suspense, type ReactNode } from "react";
import type { ApexOptions } from "apexcharts";
import type { GeoGap, GeoQueryResult, GeoTwin } from "@/lib/geo-client";

const Chart = lazy(() => import("react-apexcharts"));
const COLORS = { away: "#FF8793", home: "#58D7AF", late: "#C6A0FF", event: "#5AA8F7", start: "#FFB86B", muted: "#9AA1A9" };
const base: ApexOptions = {
  chart: { background: "transparent", foreColor: "#9AA1A9", toolbar: { show: true }, animations: { enabled: false }, fontFamily: "inherit", zoom: { enabled: true } },
  theme: { mode: "dark" }, grid: { borderColor: "rgba(255,255,255,0.08)" }, dataLabels: { enabled: false },
  legend: { position: "top", horizontalAlign: "left" }, tooltip: { theme: "dark" }, xaxis: { labels: { rotate: -45, hideOverlappingLabels: true } },
};
const stamp = (et: string) => Date.parse(et.replace(" ", "T") + "Z");
const hours = (s: number) => Math.round(s / 360) / 10;

function Panel({ title, note, children, wide = false }: { title: string; note?: string; children: ReactNode; wide?: boolean }) {
  return <section className={"pw-geo-chart" + (wide ? " pw-geo-chart--wide" : "")}><header><h3>{title}</h3>{note && <p>{note}</p>}</header>
    <Suspense fallback={<p className="pw-summary-description">Loading chart…</p>}>{children}</Suspense></section>;
}

export function GeoAnomalyCharts({ query, gaps, twins }: { query: GeoQueryResult; gaps: GeoGap[]; twins: GeoTwin[] }) {
  const buckets = query.series.map(r => r.bucket);
  const flag = (pick: (r: GeoQueryResult["series"][number]) => number | undefined) => query.series.map(r => pick(r) ?? 0);
  const groups: Array<[string, string, (g: GeoGap) => boolean]> = [
    ["After a night event, next event elsewhere", COLORS.away, g => g.after_night && g.moved === true],
    ["After a night event, same place", COLORS.late, g => g.after_night && g.moved !== true],
    ["Other, next event elsewhere", COLORS.start, g => !g.after_night && g.moved === true],
    ["Other, same place", COLORS.muted, g => !g.after_night && g.moved !== true],
  ];
  const months = [...new Set(gaps.map(g => g.gap_start_et.slice(0, 7)))].sort();
  const byMonth = (test: (g: GeoGap) => boolean) => months.map(m => gaps.filter(g => g.gap_start_et.slice(0, 7) === m && test(g)).length);
  const byHour = (test: (g: GeoGap) => boolean) => Array.from({ length: 24 }, (_, h) => gaps.filter(g => Number(g.gap_start_et.slice(11, 13)) === h && test(g)).length);
  const twinMonths = [...new Set(twins.map(t => t.time_et.slice(0, 7)))].sort();
  const suspicious = gaps.filter(g => g.after_night && g.moved === true).length;
  return <div className="pw-geo-charts">
    <p className="pw-geo-scope-summary pw-geo-chart--wide">In this scope: {query.overnights} overnights · {query.late_nights} late nights · {query.night_events ?? 0} night events · {query.late_starts ?? 0} late starts ·
      {" "}{gaps.length.toLocaleString()} data gaps, {suspicious} of them after a night event with the next event somewhere else · {twins.length} twin fixes</p>
    <Panel wide title="Night labels per period" note="Each label counted on its own; one visit can carry several. Overnight means away from the home base.">
      <Chart type="line" height={300} options={{ ...base, colors: [COLORS.away, COLORS.home, COLORS.late, COLORS.event, COLORS.start], stroke: { width: 2 }, markers: { size: 2 }, xaxis: { ...base.xaxis, categories: buckets }, yaxis: { title: { text: "visits" } } }}
        series={[{ name: "Overnight (away)", data: flag(r => r.overnight_away) }, { name: "Overnight at home", data: flag(r => r.overnight_home) }, { name: "Late night", data: flag(r => r.late_nights) },
          { name: "Night event", data: flag(r => r.night_events) }, { name: "Late start", data: flag(r => r.late_starts) }]} />
    </Panel>
    <Panel wide title="Data gaps: when and how long" note="Each dot is a stretch with no recorded data between two events (an hour or more). Height is the gap in hours, on a log scale.">
      <Chart type="scatter" height={340} options={{ ...base, colors: groups.map(g => g[1]), markers: { size: 4, strokeWidth: 0 }, xaxis: { type: "datetime", labels: { datetimeUTC: true } },
          yaxis: { logarithmic: true, title: { text: "gap, hours" }, labels: { formatter: v => String(Math.round(v * 10) / 10) } },
          tooltip: { theme: "dark", x: { format: "yyyy-MM-dd HH:mm" }, y: { formatter: v => `${v} h` } } }}
        series={groups.map(([name, , test]) => ({ name, data: gaps.filter(test).map(g => ({ x: stamp(g.gap_start_et), y: Math.max(1, hours(g.gap_s)) })) }))} />
    </Panel>
    <Panel title="Data gaps per month" note="Stacked by whether the gap followed a night event and whether the next event was somewhere else.">
      <Chart type="bar" height={300} options={{ ...base, colors: groups.map(g => g[1]), chart: { ...base.chart, stacked: true }, xaxis: { ...base.xaxis, categories: months }, yaxis: { title: { text: "gaps" } } }}
        series={groups.map(([name, , test]) => ({ name, data: byMonth(test) }))} />
    </Panel>
    <Panel title="Hour the data stops" note="Eastern hour a gap begins: when the phone went quiet.">
      <Chart type="bar" height={300} options={{ ...base, colors: [COLORS.away, COLORS.muted], chart: { ...base.chart, stacked: true }, xaxis: { ...base.xaxis, categories: Array.from({ length: 24 }, (_, h) => String(h).padStart(2, "0")) }, yaxis: { title: { text: "gaps" } } }}
        series={[{ name: "Next event elsewhere", data: byHour(g => g.moved === true) }, { name: "Same place", data: byHour(g => g.moved !== true) }]} />
    </Panel>
    <Panel wide title="Twin fixes per month (both phones on her)" note="Two fixes in the same minute a few metres apart. A two-phone signal, never treated as noise.">
      {twins.length ? <Chart type="bar" height={240} options={{ ...base, colors: [COLORS.event], xaxis: { ...base.xaxis, categories: twinMonths }, yaxis: { title: { text: "twin fixes" } } }}
        series={[{ name: "Twin fixes", data: twinMonths.map(m => twins.filter(t => t.time_et.slice(0, 7) === m).length) }]} /> : <p className="pw-summary-description">No twin fixes in this scope.</p>}
    </Panel>
  </div>;
}
