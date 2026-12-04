/** Geo Data anomaly charts: the night labels per period, data gaps (date against length, per month, by start hour), and the
 * two-phone signal (twin fixes per month). Each is one entry of ANOMALY_CHARTS, offered under Charts > Add chart.
 * Inputs (per chart): the scope's fn::geo_query result, and the gap rows (geo_gap) and twin rows already limited to the
 * scope's dates. Output: one chart element. Effects: loads react-apexcharts; no fetch.
 * Byline: Claude Code · Fable 5.2 · 2026-11-10. Owner 12:32: "start graphing the anomalies also". As a registry for the
 * Charts view's Add chart menu (redesign rev 3): Claude Code · Opus 5.5 · 2026-11-12.
 */
import { lazy, type ReactNode } from "react";
import type { ApexOptions } from "apexcharts";
import type { GeoGap, GeoQueryResult, GeoTwin } from "@/lib/geo-client";

const Chart = lazy(() => import("react-apexcharts"));
const COLORS = {
  away: "#FF8793",
  home: "#58D7AF",
  late: "#C6A0FF",
  event: "#5AA8F7",
  start: "#FFB86B",
  muted: "#9AA1A9",
};
const base: ApexOptions = {
  chart: {
    background: "transparent",
    foreColor: "#9AA1A9",
    toolbar: { show: true },
    animations: { enabled: false },
    fontFamily: "inherit",
    zoom: { enabled: true },
  },
  theme: { mode: "dark" },
  grid: { borderColor: "rgba(255,255,255,0.08)" },
  dataLabels: { enabled: false },
  legend: { position: "top", horizontalAlign: "left", fontSize: "12px" },
  tooltip: { theme: "dark" },
  xaxis: { labels: { rotate: 0, hideOverlappingLabels: true } },
};
const stamp = (et: string) => Date.parse(et.replace(" ", "T") + "Z");
const hours = (s: number) => Math.round(s / 360) / 10;
const GROUPS: Array<[string, string, (g: GeoGap) => boolean]> = [
  ["After a night event, next event elsewhere", COLORS.away, (g) => g.after_night && g.moved === true],
  ["After a night event, same place", COLORS.late, (g) => g.after_night && g.moved !== true],
  ["Other, next event elsewhere", COLORS.start, (g) => !g.after_night && g.moved === true],
  ["Other, same place", COLORS.muted, (g) => !g.after_night && g.moved !== true],
];

/** What an anomaly chart is drawn from. `query` carries the series at the chart's own grouping. */
export interface AnomalyData {
  query: GeoQueryResult;
  gaps: GeoGap[];
  twins: GeoTwin[];
  categories: string[];
  xaxis: ApexOptions["xaxis"];
}
/** One anomaly chart: its menu title, its description (shown as the title's tooltip), whether it takes a grouping (the
 * series charts) or the gap and twin rows, and its renderer. */
export interface AnomalyChart {
  title: string;
  description: string;
  grouped?: boolean;
  needs?: "gaps" | "twins";
  render: (d: AnomalyData) => ReactNode;
}

export const ANOMALY_CHARTS: Record<string, AnomalyChart> = {
  "night-types": {
    title: "Night types",
    grouped: true,
    description:
      "Each night label counted on its own; one visit can carry several. Overnight means away from the home base.",
    render: ({ query, categories, xaxis }) => {
      const at = (pick: (r: GeoQueryResult["series"][number]) => number | undefined) =>
        categories.map((k) => {
          const r = query.series.find((x) => x.bucket === k);
          return r ? (pick(r) ?? 0) : 0;
        });
      return (
        <Chart
          type="line"
          height={280}
          options={{
            ...base,
            colors: [COLORS.away, COLORS.home, COLORS.late, COLORS.event, COLORS.start],
            stroke: { width: 2 },
            markers: { size: 2 },
            xaxis,
          }}
          series={[
            { name: "Overnight (away)", data: at((r) => r.overnight_away) },
            { name: "Overnight at home", data: at((r) => r.overnight_home) },
            { name: "Late night", data: at((r) => r.late_nights) },
            { name: "Night event", data: at((r) => r.night_events) },
            { name: "Late start", data: at((r) => r.late_starts) },
          ]}
        />
      );
    },
  },
  "gaps-time": {
    title: "Data gaps over time",
    needs: "gaps",
    description:
      "Each dot is a stretch with no recorded data between two events (an hour or more). Height is the gap in hours, on a log scale.",
    render: ({ gaps }) => (
      <Chart
        type="scatter"
        height={320}
        options={{
          ...base,
          colors: GROUPS.map((g) => g[1]),
          markers: { size: 4, strokeWidth: 0 },
          xaxis: { type: "datetime", labels: { datetimeUTC: true } },
          yaxis: { logarithmic: true, labels: { formatter: (v) => String(Math.round(v * 10) / 10) } },
          tooltip: { theme: "dark", x: { format: "yyyy-MM-dd HH:mm" }, y: { formatter: (v) => `${v} h` } },
        }}
        series={GROUPS.map(([name, , test]) => ({
          name,
          data: gaps.filter(test).map((g) => ({ x: stamp(g.gap_start_et), y: Math.max(1, hours(g.gap_s)) })),
        }))}
      />
    ),
  },
  "gaps-month": {
    title: "Data gaps per month",
    needs: "gaps",
    description: "Stacked by whether the gap followed a night event and whether the next event was somewhere else.",
    render: ({ gaps }) => {
      const months = [...new Set(gaps.map((g) => g.gap_start_et.slice(0, 7)))].sort();
      return (
        <Chart
          type="bar"
          height={280}
          options={{
            ...base,
            colors: GROUPS.map((g) => g[1]),
            chart: { ...base.chart, stacked: true },
            xaxis: { ...base.xaxis, categories: months },
          }}
          series={GROUPS.map(([name, , test]) => ({
            name,
            data: months.map((m) => gaps.filter((g) => g.gap_start_et.slice(0, 7) === m && test(g)).length),
          }))}
        />
      );
    },
  },
  "gap-hour": {
    title: "Hour the data stops",
    needs: "gaps",
    description: "Eastern hour a gap begins: when the phone went quiet.",
    render: ({ gaps }) => {
      const byHour = (test: (g: GeoGap) => boolean) =>
        Array.from(
          { length: 24 },
          (_, h) => gaps.filter((g) => Number(g.gap_start_et.slice(11, 13)) === h && test(g)).length
        );
      return (
        <Chart
          type="bar"
          height={280}
          options={{
            ...base,
            colors: [COLORS.away, COLORS.muted],
            chart: { ...base.chart, stacked: true },
            xaxis: { ...base.xaxis, categories: Array.from({ length: 24 }, (_, h) => String(h).padStart(2, "0")) },
          }}
          series={[
            { name: "Next event elsewhere", data: byHour((g) => g.moved === true) },
            { name: "Same place", data: byHour((g) => g.moved !== true) },
          ]}
        />
      );
    },
  },
  twins: {
    title: "Twin fixes per month",
    needs: "twins",
    description:
      "Two fixes in the same minute a few metres apart (both phones on her). A two-phone signal, never treated as noise. Shown while the second-device layer is drawn.",
    render: ({ twins }) => {
      const months = [...new Set(twins.map((t) => t.time_et.slice(0, 7)))].sort();
      return twins.length ? (
        <Chart
          type="bar"
          height={240}
          options={{ ...base, colors: [COLORS.event], xaxis: { ...base.xaxis, categories: months } }}
          series={[
            { name: "Twin fixes", data: months.map((m) => twins.filter((t) => t.time_et.slice(0, 7) === m).length) },
          ]}
        />
      ) : (
        <p className="pw-geo-empty">No twin fixes</p>
      );
    },
  },
};
