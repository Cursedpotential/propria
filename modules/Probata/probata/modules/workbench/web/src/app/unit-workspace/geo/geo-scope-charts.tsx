import { geoPlaceLabel } from "@/lib/geo-client";
/** Geo Data comparison charts: all 16 existing Apex chart types in a selectable catalog.
 * Inputs: applied source/scope results, optional compare scope and legacy URL chart settings.
 * Output: configurable side-by-side cards and their matching Glide tables. Effects: presentation settings
 * persist in source-scoped browser storage; grouped series/gap/twin reads reuse the existing Geo API hooks.
 * No source records are stored in browser settings. Chart selection does not alter the applied scope.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12; Codex · GPT-6 · 2026-11-13 (comparison workspace).
 */
import { createContext, lazy, Suspense, useContext, useMemo, useState, type ReactNode } from "react";
import type { ApexOptions } from "apexcharts";
import { useGeoPart, useGeoQuery, type GeoGap, type GeoQueryResult, type GeoTwin } from "@/lib/geo-client";
import { GeoGrid } from "./geo-grid";
import "./geo-charts.css";
import { ANOMALY_CHARTS } from "./geo-anomaly-charts";
import { allBuckets, isoWeek, spanDays, toApiScope, WEEKDAYS, type ScopeState } from "./geo-scope";
import type { ChartBucket, GeoView } from "./geo-view-state";

const Chart = lazy(() => import("react-apexcharts"));
const A = "#5AA8F7",
  B = "#FFB86B";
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
const hourLabel = (h: number) =>
  `${String(Math.floor(h)).padStart(2, "0")}:${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;
const GROUPINGS: Array<[ChartBucket, string]> = [
  ["day", "Day"],
  ["week", "Week"],
  ["month", "Month"],
  ["year", "Year"],
];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const BANDS = ["00–03", "03–06", "06–09", "09–12", "12–15", "15–18", "18–21", "21–24"];

/** All optional chart types, following the three initial charts in the catalog. */
const EXTRA: Array<[string, string]> = [
  ["overnights", "Overnights, home and away"],
  ["late", "Late-night starts"],
  ["stay", "Stay length"],
  ["weekday-hour", "Weekday by hour"],
  ["calendar", "Calendar of days"],
  ["top-places", "Top places"],
  ["arrivals", "Arrival times"],
  ["departures", "Departure times"],
  ...Object.entries(ANOMALY_CHARTS).map(([id, c]) => [id, c.title] as [string, string]),
];

const CATALOG: Array<[string, string]> = [
  ["visits", "Visits"],
  ["hours", "Hours at places"],
  ["time-of-day", "Arrivals by time of day"],
  ...EXTRA,
];
const MAX_CHARTS = 4;
const DEFAULT_CHARTS = ["visits", "hours"];
type ChartSettings = {
  width?: "half" | "full";
  table?: boolean;
  bucket?: ChartBucket;
  time?: "arrive" | "leave";
  top?: number;
  metric?: "visits" | "hours";
  type?: "bar" | "line";
};
type Workspace = { selected: string[]; config: Record<string, ChartSettings> };
type CardContext = {
  id: string;
  source: string;
  settings: ChartSettings;
  update: (patch: ChartSettings) => void;
  remove: () => void;
  move: (direction: number) => void;
  first: boolean;
  last: boolean;
};
const CardContext = createContext<CardContext | null>(null);

/** Read this source's chart layout; older URL selections and groupings seed the first visit. No source data is stored. */
function readWorkspace(source: string, charts: string[], chartBy: GeoView["chartBy"]): Workspace {
  try {
    const raw = JSON.parse(
      window.localStorage.getItem(`geo-chart-workspace:v1:${source}`) ?? "null"
    ) as Workspace | null;
    if (raw && Array.isArray(raw.selected) && raw.config && typeof raw.config === "object") {
      const allowed = new Set(CATALOG.map(([id]) => id));
      return {
        selected: [...new Set(raw.selected.filter((id) => allowed.has(id)))].slice(0, MAX_CHARTS),
        config: raw.config,
      };
    }
  } catch {
    /* An unavailable or older browser setting falls back to the current view. */
  }
  return {
    selected: [...new Set([...DEFAULT_CHARTS, ...charts])]
      .filter((id) => CATALOG.some(([key]) => key === id))
      .slice(0, MAX_CHARTS),
    config: Object.fromEntries(Object.entries(chartBy).map(([id, bucket]) => [id, { bucket }])),
  };
}

/** The grouping a chart uses when it has none of its own: by day up to two months, by week up to about half a year, else by month. */
function autoBucket(scope: ScopeState): ChartBucket {
  const n = spanDays(scope);
  return n <= 62 ? "day" : n <= 190 ? "week" : "month";
}
/** A day's bucket label at a grouping, matching the server's (day YYYY-MM-DD, week YYYY-Www, month YYYY-MM, year YYYY). */
const bucketOf = (day: string, b: ChartBucket) =>
  b === "day"
    ? day
    : b === "week"
      ? isoWeek(day)
      : b === "month"
        ? day.slice(0, 7)
        : b === "year"
          ? day.slice(0, 4)
          : `${day.slice(0, 4)}-Q${Math.floor((Number(day.slice(5, 7)) - 1) / 3) + 1}`;
/** The x axis for a list of bucket labels: only some labels are written, so a long axis stays readable (a month axis over
 * years shows each January as its year; a long day axis shows each 1st of the month). The tooltip still names each bucket. */
function thinAxis(categories: string[], b: ChartBucket): ApexOptions["xaxis"] {
  const n = categories.length;
  const show = (label: string, i: number): string => {
    if (b === "day") {
      const d = Number(label.slice(8, 10)),
        m = MONTHS[Number(label.slice(5, 7)) - 1];
      return n <= 16
        ? `${m} ${d}`
        : n <= 62
          ? i % 7 === 0
            ? `${m} ${d}`
            : ""
          : d === 1
            ? label.slice(5, 7) === "01" || i === 0
              ? `${m} ${label.slice(0, 4)}`
              : m
            : "";
    }
    if (b === "week") return n <= 16 || i % 4 === 0 ? label.slice(5) : "";
    if (b === "month")
      return n <= 24
        ? MONTHS[Number(label.slice(5, 7)) - 1] + (label.endsWith("-01") || i === 0 ? ` ${label.slice(0, 4)}` : "")
        : label.endsWith("-01") || i === 0
          ? label.slice(0, 4)
          : "";
    return label;
  };
  const shown = new Map(categories.map((c, i) => [c, show(c, i)]));
  return {
    categories,
    labels: { rotate: 0, hideOverlappingLabels: false, formatter: (v: string) => shown.get(v) ?? v },
    tooltip: { enabled: false },
  };
}
/** Every bucket label over one or two scopes' dates, in order. */
const span = (b: ChartBucket, scopes: ScopeState[]) =>
  [...new Set(scopes.flatMap((s) => allBuckets(b, s.start, s.end)))].sort();

/** A configured chart card with persistent size/table mode and keyboard-accessible ordering/removal.
 * Inputs: chart content and its exact table rows. Output: Apex chart or the existing Glide table donor. Effects: chart settings only. */
function ChartCard({
  title,
  description,
  controls,
  table,
  children,
}: {
  title: string;
  description?: string;
  controls?: ReactNode;
  table?: { head: string[]; rows: Array<Array<string | number>> };
  onRemove?: () => void;
  wide?: boolean;
  children: ReactNode;
}) {
  const card = useContext(CardContext)!;
  const asTable = card.settings.table === true;
  return (
    <section
      className={"pw-geo-chart" + (card.settings.width === "full" ? " pw-geo-chart--wide" : "")}
      aria-label={title}
    >
      <header className="pw-geo-chart-heading">
        <h3 title={description}>{title}</h3>
        <div className="pw-geo-chart-layout" role="group" aria-label={`${title} layout`}>
          <label className="pw-geo-chart-width">
            Width{" "}
            <select
              aria-label={`${title} width`}
              value={card.settings.width ?? "half"}
              onChange={(e) => card.update({ width: e.target.value as "half" | "full" })}
            >
              <option value="half">Half</option>
              <option value="full">Full</option>
            </select>
          </label>
          <button
            type="button"
            className="pw-geo-btn"
            aria-label={`Move ${title} earlier`}
            disabled={card.first}
            onClick={() => card.move(-1)}
          >
            ←
          </button>
          <button
            type="button"
            className="pw-geo-btn"
            aria-label={`Move ${title} later`}
            disabled={card.last}
            onClick={() => card.move(1)}
          >
            →
          </button>
          <button
            type="button"
            className="pw-geo-btn"
            aria-label={`Remove ${title}`}
            title="Remove chart"
            onClick={card.remove}
          >
            ×
          </button>
        </div>
      </header>
      <div className="pw-geo-chart-controls">
        {controls}
        <span className="pw-geo-grow" />
        {table ? (
          <div className="pw-geo-seg" role="group" aria-label={`${title} display`}>
            <button type="button" aria-pressed={!asTable} onClick={() => card.update({ table: false })}>
              Chart
            </button>
            <button type="button" aria-pressed={asTable} onClick={() => card.update({ table: true })}>
              Table
            </button>
          </div>
        ) : null}
      </div>
      {asTable && table ? (
        <GeoGrid<{ id: string; values: Array<string | number> }>
          key={`${card.source}:${card.id}`}
          label={`${title} rows`}
          fileName={`chart_${card.id.replaceAll("-", "_")}_${card.source}.csv`}
          height={260}
          rows={table.rows.map((values, i) => ({ id: String(i), values }))}
          columns={table.head.map((head, i) => ({
            id: String(i),
            title: head,
            width: i ? 130 : 200,
            value: (row) => row.values[i],
          }))}
        />
      ) : (
        <Suspense fallback={<p className="pw-geo-empty">Loading chart…</p>}>{children}</Suspense>
      )}
    </section>
  );
}
/** The Day / Week / Month / Year buttons of one chart. */
const Grouping = ({ value, onChange }: { value: ChartBucket; onChange: (b: ChartBucket) => void }) => (
  <div className="pw-geo-seg" role="group" aria-label="Group by">
    {GROUPINGS.map(([b, text]) => (
      <button type="button" key={b} aria-pressed={value === b} onClick={() => onChange(b)}>
        {text}
      </button>
    ))}
  </div>
);

/** Visits or hours per bucket, regrouped in the browser from the per-day list (no new read). */
function DayChart({
  id,
  title,
  a,
  b,
  scopes,
  bucket,
  setBucket,
  pick,
  unit,
}: {
  id: string;
  title: string;
  a: GeoQueryResult;
  b?: GeoQueryResult;
  scopes: ScopeState[];
  bucket: ChartBucket;
  setBucket: (b: ChartBucket) => void;
  pick: (d: GeoQueryResult["days"][number]) => number;
  unit: string;
}) {
  const card = useContext(CardContext)!;
  const categories = useMemo(() => span(bucket, scopes), [bucket, scopes]);
  const sum = (q: GeoQueryResult) => {
    const m = new Map<string, number>();
    for (const d of q.days) {
      const k = bucketOf(d.day.slice(0, 10), bucket);
      m.set(k, (m.get(k) ?? 0) + pick(d));
    }
    return categories.map((k) => Math.round((m.get(k) ?? 0) * 10) / 10);
  };
  const sa = sum(a),
    sb = b ? sum(b) : [];
  const series = b
    ? [
        { name: `A ${unit}`, data: sa },
        { name: `B ${unit}`, data: sb },
      ]
    : [{ name: unit, data: sa }];
  return (
    <ChartCard
      key={id}
      title={title}
      controls={
        <>
          <Grouping value={bucket} onChange={setBucket} />
          <label className="pw-geo-chart-option">
            Style{" "}
            <select
              aria-label={`${title} style`}
              value={card.settings.type ?? "bar"}
              onChange={(e) => card.update({ type: e.target.value as "bar" | "line" })}
            >
              <option value="bar">Bars</option>
              <option value="line">Line</option>
            </select>
          </label>
        </>
      }
      table={{
        head: [bucket[0].toUpperCase() + bucket.slice(1), ...(b ? ["A", "B"] : [unit])],
        rows: categories.map((c, i) => [c, sa[i], ...(b ? [sb[i]] : [])]),
      }}
    >
      <Chart
        type={card.settings.type ?? "bar"}
        height={240}
        series={series}
        options={{
          ...base,
          colors: [A, B],
          legend: { show: !!b, ...base.legend },
          xaxis: thinAxis(categories, bucket),
        }}
      />
    </ChartCard>
  );
}

/** Arrivals (or departures) per 3-hour band of the Eastern day, one column per bucket of the range. Departures are counted on
 * the day the visit started (the read gives the hour a visit ended, not its date). */
function ArrivalHeat({ a, scope }: { a: GeoQueryResult; scope: ScopeState }) {
  const card = useContext(CardContext)!;
  const which = card.settings.time ?? "arrive";
  const bucket = card.settings.bucket ?? autoBucket(scope);
  const categories = useMemo(() => allBuckets(bucket, scope.start, scope.end), [bucket, scope]);
  const grid = useMemo(() => {
    const g = BANDS.map(() => new Map<string, number>());
    for (const r of a.arrivals) {
      const h = which === "arrive" ? r.arrive_h : r.leave_h;
      const band = Math.min(7, Math.floor(h / 3));
      const k = bucketOf(r.start_et.slice(0, 10), bucket);
      g[band].set(k, (g[band].get(k) ?? 0) + 1);
    }
    return g;
  }, [a.arrivals, which, bucket]);
  const max = Math.max(1, ...grid.flatMap((m) => [...m.values()]));
  const series = BANDS.map((band, i) => ({
    name: band,
    data: categories.map((c) => ({ x: c, y: grid[i].get(c) ?? 0 })),
  })).reverse();
  return (
    <ChartCard
      title="Arrivals by time of day"
      wide
      description="Visits per 3-hour band of the Eastern day; darker is more."
      controls={
        <>
          <Grouping value={bucket} onChange={(bucket) => card.update({ bucket })} />
          <div className="pw-geo-seg" role="group" aria-label="Arrivals or departures">
            {(
              [
                ["arrive", "Arrivals"],
                ["leave", "Departures"],
              ] as const
            ).map(([v, text]) => (
              <button type="button" key={v} aria-pressed={which === v} onClick={() => card.update({ time: v })}>
                {text}
              </button>
            ))}
          </div>
        </>
      }
      table={{
        head: ["Band", ...categories],
        rows: BANDS.map((band, i) => [band, ...categories.map((c) => grid[i].get(c) ?? 0)]),
      }}
    >
      <Chart
        type="heatmap"
        height={250}
        series={series}
        options={{
          ...base,
          colors: [A],
          legend: { show: false },
          xaxis: { ...thinAxis(categories, bucket), type: "category" },
          plotOptions: {
            heatmap: {
              radius: 2,
              enableShades: true,
              shadeIntensity: 0.6,
              colorScale: { min: 0, max, ranges: [{ from: 0, to: 0, color: "#1C1F23", name: "none" }] },
            },
          },
          stroke: { width: 1, colors: ["#111316"] },
        }}
      />
    </ChartCard>
  );
}

/** A chart over the scope's per-bucket series at its own grouping: one fn::geo_query read per grouping (cached, rows left out). */
function SeriesChart({
  sha,
  scope,
  bucket,
  setBucket,
  a,
  title,
  description,
  onRemove,
  render,
  table,
}: {
  sha: string;
  scope: ScopeState;
  bucket: ChartBucket;
  setBucket: (b: ChartBucket) => void;
  a: GeoQueryResult;
  title: string;
  description: string;
  onRemove: () => void;
  render: (q: GeoQueryResult, categories: string[], xaxis: ApexOptions["xaxis"]) => ReactNode;
  table?: (q: GeoQueryResult, categories: string[]) => { head: string[]; rows: Array<Array<string | number>> };
}) {
  const own = useGeoQuery(sha, bucket === a.bucket ? null : toApiScope({ ...scope, bucket }, { limit: 1 }));
  const q = bucket === a.bucket ? a : own.data;
  const categories = useMemo(() => span(bucket, [scope]), [bucket, scope]);
  return (
    <ChartCard
      title={title}
      description={description}
      onRemove={onRemove}
      controls={<Grouping value={bucket} onChange={setBucket} />}
      table={q && table ? table(q, categories) : undefined}
    >
      {q ? (
        render(q, categories, thinAxis(categories, bucket))
      ) : (
        <p className="pw-geo-empty">{own.error ? `Read failed: ${String(own.error)}` : "Reading…"}</p>
      )}
    </ChartCard>
  );
}
const at = (
  q: GeoQueryResult,
  categories: string[],
  pick: (r: GeoQueryResult["series"][number]) => number | undefined
) =>
  categories.map((k) => {
    const r = q.series.find((x) => x.bucket === k);
    return r ? (pick(r) ?? 0) : 0;
  });

/** Calendar: one cell per day, weeks across, weekdays down; value = visits that day. */
function calendar(q: GeoQueryResult) {
  if (!q.days.length) return [];
  const byDay = new Map(q.days.map((d) => [d.day, d]));
  const start = new Date(`${q.days[0].day}T00:00:00Z`);
  const end = new Date(`${q.days[q.days.length - 1].day}T00:00:00Z`);
  start.setUTCDate(start.getUTCDate() - ((start.getUTCDay() + 6) % 7));
  const weeks: string[] = [];
  for (let d = new Date(start); d <= end; d.setUTCDate(d.getUTCDate() + 7)) weeks.push(d.toISOString().slice(0, 10));
  if (weeks.length > 160) return [];
  return WEEKDAYS.slice()
    .reverse()
    .map((day, i) => ({
      name: day.slice(0, 3),
      data: weeks.map((w) => {
        const d = new Date(`${w}T00:00:00Z`);
        d.setUTCDate(d.getUTCDate() + (6 - i));
        const key = d.toISOString().slice(0, 10);
        return { x: w, y: byDay.get(key)?.visits ?? 0 };
      }),
    }));
}

/** The source-keyed Charts view; switching exports restores that export's saved layout. */
export function GeoCharts(props: Parameters<typeof SourceCharts>[0]) {
  return <SourceCharts key={props.sha} {...props} />;
}

/** Render the selected charts from the complete catalog and save presentation settings by source. */
function SourceCharts({
  sha,
  a,
  b,
  scope,
  scopeB,
  view,
  set,
  charts,
}: {
  sha: string;
  a: GeoQueryResult;
  b?: GeoQueryResult;
  scope: ScopeState;
  scopeB: ScopeState | null;
  view: GeoView;
  set: (patch: Partial<GeoView>) => void;
  charts: string[];
}) {
  const [workspace, setCurrent] = useState<Workspace>(() => readWorkspace(sha, charts, view.chartBy));
  const [saveError, setSaveError] = useState(false);
  const setWorkspace = (change: Workspace | ((current: Workspace) => Workspace)) => {
    const next = typeof change === "function" ? change(workspace) : change;
    setCurrent(next);
    try {
      window.localStorage.setItem(`geo-chart-workspace:v1:${sha}`, JSON.stringify(next));
      setSaveError(false);
    } catch {
      setSaveError(true);
    }
  };
  const selected = workspace.selected;
  const scopes = useMemo(() => (scopeB ? [scope, scopeB] : [scope]), [scope, scopeB]);
  const config = (id: string) => workspace.config[id] ?? {};
  const configure = (id: string, patch: ChartSettings) =>
    setWorkspace((current) => ({
      ...current,
      config: { ...current.config, [id]: { ...current.config[id], ...patch } },
    }));
  const bucketFor = (id: string) => config(id).bucket ?? autoBucket(scope);
  const setBucket = (id: string) => (bucket: ChartBucket) => configure(id, { bucket });
  const remove = (id: string) => () =>
    setWorkspace((current) => ({ ...current, selected: current.selected.filter((c) => c !== id) }));
  const move = (id: string, direction: number) =>
    setWorkspace((current) => {
      const next = [...current.selected],
        from = next.indexOf(id),
        to = from + direction;
      if (from < 0 || to < 0 || to >= next.length) return current;
      [next[from], next[to]] = [next[to], next[from]];
      return { ...current, selected: next };
    });
  const needGaps = selected.some((c) => ANOMALY_CHARTS[c]?.needs === "gaps"),
    needTwins = selected.includes("twins") && view.dual;
  const gaps = useGeoPart<GeoGap[]>(sha, "gaps?which=all&limit=5000", needGaps);
  const twins = useGeoPart<GeoTwin[]>(sha, "twins?limit=5000", needTwins);
  const inScope = (et: string) => et.slice(0, 10) >= scope.start && et.slice(0, 10) <= scope.end;
  const scopedGaps = useMemo(() => (gaps.data ?? []).filter((g) => inScope(g.gap_start_et)), [gaps.data, scope]); // eslint-disable-line react-hooks/exhaustive-deps
  const scopedTwins = useMemo(() => (twins.data ?? []).filter((t) => inScope(t.time_et)), [twins.data, scope]); // eslint-disable-line react-hooks/exhaustive-deps
  const scatter = (q: GeoQueryResult, field: "arrive_h" | "leave_h") =>
    q.arrivals.map((r) => ({ x: Date.parse(r.start_et.replace(" ", "T") + "Z"), y: Math.round(r[field] * 100) / 100 }));
  const hourAxis: ApexOptions = {
    xaxis: { type: "datetime" },
    yaxis: { min: 0, max: 24, tickAmount: 8, reversed: true, labels: { formatter: (v: number) => hourLabel(v) } },
    tooltip: { theme: "dark", y: { formatter: (v: number) => hourLabel(v) } },
  };
  const grid = (q: GeoQueryResult) =>
    WEEKDAYS.slice()
      .reverse()
      .map((day) => ({
        name: day.slice(0, 3),
        data: Array.from({ length: 24 }, (_, h) => ({
          x: String(h).padStart(2, "0"),
          y: q.grid.find((g) => g.weekday === day && g.hour === h)?.n ?? 0,
        })),
      }));

  const extra = (id: string): ReactNode => {
    if (id === "visits" || id === "hours")
      return (
        <DayChart
          id={id}
          title={id === "visits" ? "Visits" : "Hours at places"}
          a={a}
          b={b}
          scopes={scopes}
          bucket={bucketFor(id)}
          setBucket={setBucket(id)}
          pick={(d) => (id === "visits" ? d.visits : d.total_s / 3600)}
          unit={id === "visits" ? "visits" : "hours"}
        />
      );
    if (id === "time-of-day") return <ArrivalHeat a={a} scope={scope} />;
    const anomaly = ANOMALY_CHARTS[id];
    if (anomaly?.grouped)
      return (
        <SeriesChart
          key={id}
          sha={sha}
          scope={scope}
          a={a}
          bucket={bucketFor(id)}
          setBucket={setBucket(id)}
          title={anomaly.title}
          description={anomaly.description}
          onRemove={remove(id)}
          table={(q, c) => ({
            head: ["Period", "Overnight away", "Overnight home", "Late night", "Night event", "Late start"],
            rows: c.map((k, i) => [
              k,
              ...["overnight_away", "overnight_home", "late_nights", "night_events", "late_starts"].map(
                (field) => at(q, c, (row) => row[field as keyof typeof row] as number | undefined)[i]
              ),
            ]),
          })}
          render={(q, categories, xaxis) =>
            anomaly.render({ query: q, gaps: scopedGaps, twins: scopedTwins, categories, xaxis })
          }
        />
      );
    if (anomaly?.needs === "twins" && !view.dual)
      return (
        <ChartCard title={anomaly.title} description={anomaly.description}>
          <p className="pw-geo-empty">Enable the two-phone signal to read twin fixes for this source.</p>
          <button type="button" className="pw-geo-btn" onClick={() => set({ dual: true })}>
            Enable two-phone signal
          </button>
        </ChartCard>
      );
    if (anomaly) {
      const pending =
        (anomaly.needs === "gaps" && !gaps.data) || (anomaly.needs === "twins" && view.dual && !twins.data);
      const gapGroup = (g: GeoGap) =>
        `${g.after_night ? "After night event" : "Other"}, ${g.moved === true ? "next event elsewhere" : "same place"}`;
      const gapGroups = [
        "After night event, next event elsewhere",
        "After night event, same place",
        "Other, next event elsewhere",
        "Other, same place",
      ];
      const months = [...new Set(scopedGaps.map((g) => g.gap_start_et.slice(0, 7)))].sort();
      const twinMonths = [...new Set(scopedTwins.map((t) => t.time_et.slice(0, 7)))].sort();
      const table =
        id === "gaps-time"
          ? {
              head: ["Gap starts (Eastern)", "Hours", "Group"],
              rows: scopedGaps.map((g) => [g.gap_start_et, Math.max(1, Math.round(g.gap_s / 360) / 10), gapGroup(g)]),
            }
          : id === "gaps-month"
            ? {
                head: ["Month", ...gapGroups],
                rows: months.map((m) => [
                  m,
                  ...gapGroups.map(
                    (group) =>
                      scopedGaps.filter((g) => g.gap_start_et.slice(0, 7) === m && gapGroup(g) === group).length
                  ),
                ]),
              }
            : id === "gap-hour"
              ? {
                  head: ["Hour (Eastern)", "Next event elsewhere", "Same place"],
                  rows: Array.from({ length: 24 }, (_, h) => [
                    String(h).padStart(2, "0"),
                    scopedGaps.filter((g) => Number(g.gap_start_et.slice(11, 13)) === h && g.moved === true).length,
                    scopedGaps.filter((g) => Number(g.gap_start_et.slice(11, 13)) === h && g.moved !== true).length,
                  ]),
                }
              : id === "twins"
                ? {
                    head: ["Month", "Twin fixes"],
                    rows: twinMonths.map((m) => [m, scopedTwins.filter((t) => t.time_et.slice(0, 7) === m).length]),
                  }
                : undefined;
      return (
        <ChartCard
          key={id}
          title={anomaly.title}
          description={anomaly.description}
          onRemove={remove(id)}
          table={pending ? undefined : table}
          wide={id === "gaps-time"}
        >
          {pending ? (
            <p className="pw-geo-empty">{gaps.error || twins.error ? "Read failed" : "Reading…"}</p>
          ) : (
            anomaly.render({ query: a, gaps: scopedGaps, twins: scopedTwins, categories: [], xaxis: {} })
          )}
        </ChartCard>
      );
    }
    if (id === "overnights")
      return (
        <SeriesChart
          key={id}
          sha={sha}
          scope={scope}
          a={a}
          bucket={bucketFor(id)}
          setBucket={setBucket(id)}
          title="Overnights, home and away"
          onRemove={remove(id)}
          description="Visits touching 22:00–07:00 Eastern or crossing midnight; at home is within the home radius of the home in effect."
          table={(q, c) => ({
            head: ["Period", "At home", "Away"],
            rows: c.map((k, i) => [k, at(q, c, (r) => r.overnight_home)[i], at(q, c, (r) => r.overnight_away)[i]]),
          })}
          render={(q, c, xaxis) => (
            <Chart
              type="bar"
              height={240}
              series={[
                { name: "At home", data: at(q, c, (r) => r.overnight_home) },
                { name: "Away", data: at(q, c, (r) => r.overnight_away) },
              ]}
              options={{ ...base, chart: { ...base.chart, stacked: true }, colors: ["#58D7AF", "#FF8793"], xaxis }}
            />
          )}
        />
      );
    if (id === "late")
      return (
        <SeriesChart
          key={id}
          sha={sha}
          scope={scope}
          a={a}
          bucket={bucketFor(id)}
          setBucket={setBucket(id)}
          title="Late-night starts"
          onRemove={remove(id)}
          description="Visits starting 23:00–04:59 Eastern."
          table={(q, c) => ({
            head: ["Period", "Late nights"],
            rows: c.map((k, i) => [k, at(q, c, (r) => r.late_nights)[i]]),
          })}
          render={(q, c, xaxis) => (
            <Chart
              type="bar"
              height={240}
              series={[{ name: "Late nights", data: at(q, c, (r) => r.late_nights) }]}
              options={{ ...base, colors: ["#C6A0FF"], xaxis }}
            />
          )}
        />
      );
    if (id === "stay")
      return (
        <ChartCard
          key={id}
          title="Stay length"
          description="How long each visit lasted."
          onRemove={remove(id)}
          table={{
            head: ["Stay", ...(b ? ["A", "B"] : ["Visits"])],
            rows: a.durations.map((d, i) => [d.bin, d.n, ...(b ? [b.durations[i]?.n ?? 0] : [])]),
          }}
        >
          <Chart
            type="bar"
            height={240}
            series={[
              { name: b ? "A" : "Visits", data: a.durations.map((d) => d.n) },
              ...(b ? [{ name: "B", data: b.durations.map((d) => d.n) }] : []),
            ]}
            options={{ ...base, colors: [A, B], xaxis: { categories: a.durations.map((d) => d.bin) } }}
          />
        </ChartCard>
      );
    if (id === "weekday-hour")
      return (
        <ChartCard
          key={id}
          title="Weekday by hour"
          description="Visit starts by Eastern weekday and hour; darker is more."
          onRemove={remove(id)}
          table={{
            head: ["Weekday", ...Array.from({ length: 24 }, (_, h) => hourLabel(h))],
            rows: grid(a).map((day) => [day.name, ...day.data.map((cell) => cell.y)]),
          }}
        >
          <Chart
            type="heatmap"
            height={240}
            series={grid(a)}
            options={{ ...base, colors: [A], plotOptions: { heatmap: { shadeIntensity: 0.6, radius: 2 } } }}
          />
        </ChartCard>
      );
    if (id === "calendar") {
      const cal = calendar(a);
      return (
        <ChartCard
          key={id}
          title="Calendar of days"
          description="Each cell a day (weeks across); darker is more visits. Drawn for ranges of three years or less."
          onRemove={remove(id)}
          wide
          table={{ head: ["Day", "Visits"], rows: a.days.map((day) => [day.day, day.visits]) }}
        >
          {cal.length ? (
            <Chart
              type="heatmap"
              height={200}
              series={cal}
              options={{
                ...base,
                colors: [A],
                xaxis: { type: "category", labels: { rotate: 0, hideOverlappingLabels: true } },
                plotOptions: { heatmap: { shadeIntensity: 0.7, radius: 1 } },
              }}
            />
          ) : (
            <p className="pw-geo-empty">Range over three years</p>
          )}
        </ChartCard>
      );
    }
    if (id === "top-places") {
      const metric = config(id).metric ?? "visits",
        top = config(id).top ?? 20;
      const places = [...a.top_places]
        .sort((x, y) => (metric === "visits" ? y.visits - x.visits : y.total_s - x.total_s))
        .slice(0, top || undefined);
      const label = (p: GeoQueryResult["top_places"][number]) => geoPlaceLabel(p) || p.loc_key;
      return (
        <ChartCard
          key={id}
          title="Top places"
          description="Ranked within the places returned for the applied scope. Chart and table show the same selection."
          controls={
            <>
              <label className="pw-geo-chart-option">
                Rank by{" "}
                <select
                  aria-label="Top places metric"
                  value={metric}
                  onChange={(e) => configure(id, { metric: e.target.value as "visits" | "hours" })}
                >
                  <option value="visits">Visits</option>
                  <option value="hours">Hours</option>
                </select>
              </label>
              <label className="pw-geo-chart-option">
                Show{" "}
                <select
                  aria-label="Top places count"
                  value={top}
                  onChange={(e) => configure(id, { top: Number(e.target.value) })}
                >
                  {[5, 10, 20, 50, 0].map((n) => (
                    <option key={n} value={n}>
                      {n || "All"}
                    </option>
                  ))}
                </select>
              </label>
              <span className="pw-geo-chart-count">
                {places.length} of {a.top_places.length} places
              </span>
            </>
          }
          table={{
            head: ["Place", "Visits", "Hours"],
            rows: places.map((p) => [label(p), p.visits, Math.round(p.total_s / 360) / 10]),
          }}
        >
          <div className="pw-geo-chart-scroll">
            <Chart
              type="bar"
              height={Math.max(240, places.length * 30)}
              series={[
                {
                  name: metric === "visits" ? "Visits" : "Hours",
                  data: places.map((p) => (metric === "visits" ? p.visits : Math.round(p.total_s / 360) / 10)),
                },
              ]}
              options={{
                ...base,
                colors: [A],
                plotOptions: { bar: { horizontal: true } },
                xaxis: { categories: places.map(label) },
              }}
            />
          </div>
        </ChartCard>
      );
    }
    if (id === "arrivals" || id === "departures") {
      const f = id === "arrivals" ? "arrive_h" : "leave_h";
      return (
        <ChartCard
          key={id}
          title={id === "arrivals" ? "Arrival times" : "Departure times"}
          onRemove={remove(id)}
          wide
          description="Each dot is a visit: date across, Eastern time of day down."
          table={{
            head: ["Visit starts (Eastern)", "Time (Eastern)", "Scope"],
            rows: [
              ...a.arrivals.map((r) => [r.start_et, hourLabel(r[f]), b ? "A" : "Applied scope"]),
              ...(b ? b.arrivals.map((r) => [r.start_et, hourLabel(r[f]), "B"]) : []),
            ],
          }}
        >
          <Chart
            type="scatter"
            height={300}
            series={[
              { name: b ? "A" : "Visits", data: scatter(a, f) },
              ...(b ? [{ name: "B", data: scatter(b, f) }] : []),
            ]}
            options={{ ...base, colors: [id === "arrivals" ? A : "#58D7AF", B], markers: { size: 3 }, ...hourAxis }}
          />
        </ChartCard>
      );
    }
    return null;
  };
  return (
    <div className="pw-geo-chart-workspace">
      <div className="pw-geo-chart-catalog">
        <div className="pw-geo-chart-catalog-heading">
          <div>
            <h3>Chart workspace</h3>
            <p>Choose up to 4 charts to compare side by side. Use each card&apos;s width and arrows to arrange them.</p>
          </div>
          <span>
            {selected.length} of {CATALOG.length} shown
          </span>
          <button
            type="button"
            className="pw-geo-btn"
            onClick={() => setWorkspace({ selected: [...DEFAULT_CHARTS], config: {} })}
          >
            Reset layout
          </button>
        </div>
        <details className="pw-geo-chart-picker">
          <summary className="pw-geo-btn">Choose up to 4 charts ({CATALOG.length} available)</summary>
          <div className="pw-geo-chart-choices" role="group" aria-label="Chart catalog">
            {CATALOG.map(([id, title]) => (
              <label key={id} className="pw-geo-check">
                <input
                  type="checkbox"
                  checked={selected.includes(id)}
                  disabled={!selected.includes(id) && selected.length >= MAX_CHARTS}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setWorkspace((current) => ({
                      ...current,
                      selected: checked
                        ? current.selected.length < MAX_CHARTS
                          ? [...current.selected, id]
                          : current.selected
                        : current.selected.filter((c) => c !== id),
                    }));
                  }}
                />
                {title}
              </label>
            ))}
          </div>
        </details>
        {selected.length >= MAX_CHARTS ? (
          <p role="status">Four charts selected. Remove a chart to choose another.</p>
        ) : null}
        {saveError ? (
          <p role="status">Browser storage is unavailable. Keep this tab open to retain your chart layout.</p>
        ) : (
          <p className="pw-geo-chart-save">Layout and chart settings are saved for this source in this browser.</p>
        )}
      </div>
      {!selected.length ? (
        <p className="pw-geo-empty">No charts selected. Open the chart catalog to add a chart.</p>
      ) : null}
      <div className="pw-geo-charts pw-geo-chart-comparison">
        {selected.map((id, index) => (
          <CardContext.Provider
            key={id}
            value={{
              id,
              source: sha,
              settings: config(id),
              update: (patch) => configure(id, patch),
              remove: remove(id),
              move: (direction) => move(id, direction),
              first: index === 0,
              last: index === selected.length - 1,
            }}
          >
            {extra(id)}
          </CardContext.Provider>
        ))}
      </div>
    </div>
  );
}
