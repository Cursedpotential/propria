import { useGeoBasis } from "@/lib/geo-client";
/** Geo Data · Patterns: reports over the geo graph for the scope's dates — how regular each place is, which places start and
 * stop appearing each month, and the gaps in the record with where she was before and after. Inputs: the scope's from/to
 * (UTC ISO) and a callback that opens one day on the map. Output: charts and tables. Effects: reads /api/geo/patterns/*.
 * When to use: the Patterns tab; per-visit charts are on Charts, gaps by hour and night labels on Anomalies.
 * Byline: Claude Code · Opus 5.5 · 2026-11-11 (owner: "lets get the graphs and reporting views done"). Under Analysis > Patterns,
 * notes as title tooltips, no explaining sentence (redesign rev 3): Claude Code · Opus 5.5 · 2026-11-12.
 */
import { lazy, Suspense, useState, type ReactNode } from "react";
import type { ApexOptions } from "apexcharts";
import { useQuery } from "@tanstack/react-query";
import { GeoApiError } from "@/lib/geo-client";
import { addDays, allBuckets } from "./geo-scope";

const Chart = lazy(() => import("react-apexcharts"));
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
  legend: { position: "top", horizontalAlign: "left" },
  tooltip: { theme: "dark" },
  xaxis: { labels: { rotate: -45, hideOverlappingLabels: true } },
};
const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;
const PARTS = ["night", "morning", "afternoon", "evening"] as const;

interface RhythmRow {
  place: string;
  loc_key: string;
  spots: number;
  place_name?: string | null;
  visits: number;
  first_et: string;
  last_et: string;
  weeks_present: number;
  weeks_span: number;
  weeks_pct: number;
  weekdays: Record<(typeof DAYS)[number], number>;
  top_weekday_pct: number;
  hours: Record<(typeof PARTS)[number], number>;
  map_link?: string | null;
}
interface TimelineResult {
  places: Array<{
    place: string;
    visits: number;
    first_et: string;
    last_et: string;
    first_month: string;
    last_month: string;
    active_months: number;
    months_span: number;
    map_link?: string | null;
  }>;
  new_by_month: Array<{ month: string; places: number; addresses: string[] }>;
  ended_by_month: Array<{ month: string; places: number; addresses: string[] }>;
}
interface GapRow {
  silent_from_et: string;
  silent_to_et: string;
  gap_hm: string;
  gap_s: number;
  moved_mi: number;
  same_place: boolean;
  before_address?: string | null;
  before_place?: string | null;
  before_type?: string | null;
  before_map_link?: string | null;
  after_address?: string | null;
  after_place?: string | null;
  after_type?: string | null;
  after_map_link?: string | null;
}
interface GapsResult {
  rows: GapRow[];
  by_month: Array<{ month: string; gaps: number; longest_s: number }>;
}

async function post<T>(name: string, body: Record<string, unknown>, signal?: AbortSignal): Promise<T> {
  const r = await fetch(`/api/geo/patterns/${name}`, {
    method: "POST",
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    let d = r.statusText;
    try {
      const b = await r.json();
      d = typeof b?.detail === "string" ? b.detail : JSON.stringify(b);
    } catch {
      /* status text */
    }
    throw new GeoApiError(r.status, d);
  }
  return r.json() as Promise<T>;
}
/** One report card; its note is the title's tooltip. */
function Panel({
  title,
  note,
  children,
  wide = false,
}: {
  title: string;
  note?: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <section className={"pw-geo-chart" + (wide ? " pw-geo-chart--wide" : "")}>
      <header>
        <h3 title={note}>{title}</h3>
      </header>
      <Suspense fallback={<p className="pw-summary-description">Loading chart…</p>}>{children}</Suspense>
    </section>
  );
}
const fail = (e: unknown) => (
  <p className="pw-status pw-status--error">Read failed: {e instanceof Error ? e.message : String(e)}</p>
);

export function GeoPatterns({
  from,
  to,
  onDay,
}: {
  from: string;
  to: string;
  onDay: (row: { start_et: string; end_et: string; address: string }) => void;
}) {
  const [minVisits, setMinVisits] = useState(5);
  const [minHours, setMinHours] = useState(12);
  const basis = useGeoBasis();
  const opts = {
    from,
    to,
    export: basis.source || undefined,
    location_basis: basis.location_basis,
    verification_revision: basis.verification_revision,
  };
  const rhythm = useQuery({
    queryKey: ["geo", "patterns", "rhythm", opts, minVisits],
    queryFn: ({ signal }) => post<RhythmRow[]>("rhythm", { ...opts, min_visits: minVisits }, signal),
    staleTime: 60_000,
    retry: false,
  });
  const timeline = useQuery({
    queryKey: ["geo", "patterns", "timeline", opts, minVisits],
    queryFn: ({ signal }) => post<TimelineResult>("timeline", { ...opts, min_visits: minVisits }, signal),
    staleTime: 60_000,
    retry: false,
  });
  const gaps = useQuery({
    queryKey: ["geo", "patterns", "gaps", opts, minHours],
    queryFn: ({ signal }) => post<GapsResult>("gaps", { ...opts, min_hours: minHours, limit: 2000 }, signal),
    staleTime: 60_000,
    retry: false,
  });
  const [openMonth, setOpenMonth] = useState<string | null>(null);

  const top = (rhythm.data ?? [])
    .slice()
    .sort((a, b) => b.visits - a.visits)
    .slice(0, 25);
  const regular = (rhythm.data ?? [])
    .filter((r) => r.weeks_span >= 3)
    .sort((a, b) => b.weeks_pct - a.weeks_pct || b.visits - a.visits)
    .slice(0, 25);
  // Every month in the window, empty ones included (review 2026-11-11), plus any month the server returned.
  const months = [
    ...new Set([
      ...allBuckets("month", from.slice(0, 10), addDays(to.slice(0, 10), -1)),
      ...(timeline.data?.new_by_month ?? []).map((m) => m.month),
      ...(timeline.data?.ended_by_month ?? []).map((m) => m.month),
    ]),
  ].sort();
  const count = (list: Array<{ month: string; places: number }> | undefined, m: string) =>
    list?.find((x) => x.month === m)?.places ?? 0;
  const stamp = (et: string) => Date.parse(et.replace(" ", "T") + "Z");
  const gapRows = gaps.data?.rows ?? [];
  const opened = openMonth
    ? {
        added: timeline.data?.new_by_month.find((m) => m.month === openMonth)?.addresses ?? [],
        ended: timeline.data?.ended_by_month.find((m) => m.month === openMonth)?.addresses ?? [],
      }
    : null;

  return (
    <div className="pw-geo-charts">
      <div className="pw-geo-chart--wide pw-geo-pat-bar">
        <span className="pw-geo-muted">View settings update immediately · {basis.location_basis} locations</span>
        <label title="Leave out places with fewer visits than this in the window.">
          Places with at least{" "}
          <input
            type="number"
            min={1}
            value={minVisits}
            onChange={(e) => setMinVisits(Math.max(1, Number(e.target.value) || 1))}
          />{" "}
          visits
        </label>
        <label title="Count a gap only when nothing was recorded for at least this many hours.">
          Gaps of at least{" "}
          <input
            type="number"
            min={1}
            value={minHours}
            onChange={(e) => setMinHours(Math.max(1, Number(e.target.value) || 1))}
          />{" "}
          hours
        </label>
      </div>

      <Panel
        wide
        title="Most-visited places: weekday pattern"
        note="Each row is one location under the selected Recorded or Verified basis. Cells are visits that started on that weekday; darker means more. Bars at right are the share of calendar weeks with a visit, between the first and last visit."
      >
        {rhythm.error ? (
          fail(rhythm.error)
        ) : !rhythm.data ? (
          <p className="pw-summary-description">Reading…</p>
        ) : (
          <table className="pw-geo-pat-table">
            <thead>
              <tr>
                <th>Place</th>
                <th>Visits</th>
                {DAYS.map((d) => (
                  <th key={d}>{d}</th>
                ))}
                <th>Night · morning · afternoon · evening</th>
                <th>Regular</th>
                <th>First – last</th>
              </tr>
            </thead>
            <tbody>
              {top.map((r) => {
                const peak = Math.max(1, ...DAYS.map((d) => r.weekdays[d]));
                return (
                  <tr key={r.place}>
                    <td title={r.place}>
                      {r.map_link ? (
                        <a href={r.map_link} target="_blank" rel="noreferrer">
                          {r.place}
                        </a>
                      ) : (
                        r.place
                      )}
                      {r.spots > 1 ? <em> · {r.spots} spots</em> : null}
                    </td>
                    <td className="pw-num">{r.visits}</td>
                    {DAYS.map((d) => (
                      <td
                        key={d}
                        className="pw-geo-pat-cell"
                        style={{ background: `rgba(90,168,247,${(r.weekdays[d] / peak) * 0.85})` }}
                        title={`${r.weekdays[d]} visits on ${d}`}
                      >
                        {r.weekdays[d] || ""}
                      </td>
                    ))}
                    <td className="pw-num">{PARTS.map((p) => r.hours[p]).join(" · ")}</td>
                    <td>
                      <span className="pw-geo-pat-meter" title={`${r.weeks_present} of ${r.weeks_span} weeks`}>
                        <span style={{ width: `${Math.min(100, r.weeks_pct)}%` }} />
                      </span>{" "}
                      {Math.round(r.weeks_pct)}%
                    </td>
                    <td className="pw-num">
                      {r.first_et.slice(0, 10)} – {r.last_et.slice(0, 10)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </Panel>

      <Panel
        title="Most regular places"
        note="Share of calendar weeks (Monday to Sunday) with at least one visit, between the first and last visit. Places seen over 3 weeks or more."
      >
        {rhythm.error ? (
          fail(rhythm.error)
        ) : rhythm.data ? (
          <Chart
            type="bar"
            height={Math.max(260, regular.length * 22)}
            options={{
              ...base,
              plotOptions: { bar: { horizontal: true, barHeight: "70%" } },
              colors: ["#58D7AF"],
              xaxis: {
                categories: regular.map((r) => (r.place.length > 38 ? r.place.slice(0, 38) + "…" : r.place)),
                max: 100,
                labels: { formatter: (v) => `${v}%` },
              },
              tooltip: {
                theme: "dark",
                y: {
                  formatter: (v, o) => {
                    const r = regular[o?.dataPointIndex ?? 0];
                    return r
                      ? `${Math.round(v ?? 0)}% · ${r.weeks_present} of ${r.weeks_span} weeks · ${r.visits} visits`
                      : `${v}%`;
                  },
                },
              },
            }}
            series={[{ name: "weeks with a visit", data: regular.map((r) => Math.round(r.weeks_pct)) }]}
          />
        ) : (
          <p className="pw-summary-description">Reading…</p>
        )}
      </Panel>

      <Panel
        title="Places that start and stop appearing"
        note="Per month: addresses seen for the first time (up) and for the last time (down) in this window. Click a month to list them."
      >
        {timeline.error ? (
          fail(timeline.error)
        ) : timeline.data ? (
          <>
            <Chart
              type="bar"
              height={300}
              options={{
                ...base,
                colors: ["#58D7AF", "#FF8793"],
                xaxis: { ...base.xaxis, categories: months },
                chart: {
                  ...base.chart,
                  events: {
                    dataPointSelection: (_e, _c, cfg) => setOpenMonth(months[cfg?.dataPointIndex ?? -1] ?? null),
                  },
                },
                yaxis: { title: { text: "places" } },
              }}
              series={[
                { name: "first seen", data: months.map((m) => count(timeline.data!.new_by_month, m)) },
                { name: "last seen", data: months.map((m) => -count(timeline.data!.ended_by_month, m)) },
              ]}
            />
            {opened ? (
              <div className="pw-geo-pat-month">
                <strong>{openMonth}</strong>
                <div>
                  <span>First seen ({opened.added.length}):</span> {opened.added.join(" · ") || "none"}
                </div>
                <div>
                  <span>Last seen ({opened.ended.length}):</span> {opened.ended.join(" · ") || "none"}
                </div>
                <button type="button" className="pw-button" onClick={() => setOpenMonth(null)}>
                  Close
                </button>
              </div>
            ) : null}
          </>
        ) : (
          <p className="pw-summary-description">Reading…</p>
        )}
      </Panel>

      <Panel
        wide
        title="Gaps in the record"
        note={`Stretches of at least ${minHours} hours with no visit recorded. Height is the gap in hours (log scale); colour says whether she was somewhere else afterwards. Click a row below to open those days on the map.`}
      >
        {gaps.error ? (
          fail(gaps.error)
        ) : gaps.data ? (
          <Chart
            type="scatter"
            height={300}
            options={{
              ...base,
              colors: ["#FF8793", "#9AA1A9"],
              markers: { size: 5, strokeWidth: 0 },
              xaxis: { type: "datetime", labels: { datetimeUTC: true } },
              yaxis: {
                logarithmic: true,
                title: { text: "hours" },
                labels: { formatter: (v) => String(Math.round(v)) },
              },
              tooltip: { theme: "dark", x: { format: "yyyy-MM-dd HH:mm" } },
            }}
            series={[
              {
                name: "somewhere else after",
                data: gapRows
                  .filter((g) => !g.same_place)
                  .map((g) => ({ x: stamp(g.silent_from_et), y: Math.max(1, g.gap_s / 3600) })),
              },
              {
                name: "same place after",
                data: gapRows
                  .filter((g) => g.same_place)
                  .map((g) => ({ x: stamp(g.silent_from_et), y: Math.max(1, g.gap_s / 3600) })),
              },
            ]}
          />
        ) : (
          <p className="pw-summary-description">Reading…</p>
        )}
      </Panel>

      <Panel
        wide
        title="Where she was before and after each gap"
        note="Longest first. Before is the last visit before the silence; after is the first visit when data resumes; moved is the distance between them."
      >
        {gaps.data ? (
          <div className="pw-geo-pat-scroll">
            <table className="pw-geo-pat-table">
              <thead>
                <tr>
                  <th>Silent from</th>
                  <th>to</th>
                  <th>Length</th>
                  <th>Moved</th>
                  <th>Before</th>
                  <th>After</th>
                </tr>
              </thead>
              <tbody>
                {gapRows.map((g, i) => (
                  <tr
                    key={i}
                    className="pw-geo-pat-click"
                    onClick={() =>
                      onDay({
                        start_et: g.silent_from_et,
                        end_et: g.silent_to_et,
                        address: `gap after ${g.before_address ?? g.before_place ?? "a visit"}`,
                      })
                    }
                  >
                    <td className="pw-num">{g.silent_from_et.slice(0, 16)}</td>
                    <td className="pw-num">{g.silent_to_et.slice(0, 16)}</td>
                    <td className="pw-num">{g.gap_hm}</td>
                    <td className="pw-num">{g.moved_mi} mi</td>
                    <td title={g.before_address ?? ""}>
                      {g.before_address ?? g.before_place ?? "—"}
                      <em>{g.before_type ? ` · ${g.before_type.toLowerCase()}` : ""}</em>
                    </td>
                    <td title={g.after_address ?? ""}>
                      {g.after_address ?? g.after_place ?? "—"}
                      <em>{g.after_type ? ` · ${g.after_type.toLowerCase()}` : ""}</em>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </Panel>
    </div>
  );
}
