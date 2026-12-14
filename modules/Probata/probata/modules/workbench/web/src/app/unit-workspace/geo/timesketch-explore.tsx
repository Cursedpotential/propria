import Chart from "react-apexcharts";
import {
  histogramOptions,
  histogramRangeChip,
  histogramSeries,
  replaceHistogramRange,
} from "../../../../../../forks/timesketch/timesketch/frontend-v3/src/components/Explore/explore-histogram";
import { formatTimeBound, timelineStateHref } from "@/lib/analysis-timeline";
import { AppLink, useAppNavigate } from "@/lib/router-compat";
import { addDays, easternMidnightUtc } from "./geo-scope";
import { geoTrackHref, presentTime, useGeoTrackSources, type useGeoTrackAnalysis } from "./geo-track-analysis";

type ExploreRow = {
  id: string;
  kind: "GPS" | "Message" | "Claim";
  start: number;
  end?: number;
  time: string;
  text: string;
  point?: number;
};

const easternDate = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/New_York",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});
function easternDay(epoch: number) {
  const parts = new Map(easternDate.formatToParts(epoch).map(({ type, value }) => [type, value]));
  return `${parts.get("year")}-${parts.get("month")}-${parts.get("day")}`;
}
const dayLabel = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric" });
const windowLabel = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", dateStyle: "medium" });

export function TimesketchExplore({ selection }: { selection: ReturnType<typeof useGeoTrackAnalysis> }) {
  const { params, track, query, from, end, startAt, endAt } = selection;
  const { timeline, tables, table, choices, messages, claims } = useGeoTrackSources(selection);
  const navigate = useAppNavigate();
  const bounds = { start: Date.parse(startAt), end: Date.parse(endAt) };
  const date = params.get("ts_day") ?? "";
  const selected = /^\d{4}-\d{2}-\d{2}$/.test(date) && Number.isFinite(Date.parse(date)) && date >= from && date <= end;
  const chip = selected ? histogramRangeChip(easternMidnightUtc(date), easternMidnightUtc(addDays(date, 1))) : null;
  const [start, stop] = (chip?.value ?? startAt + "," + endAt).split(",").map(Date.parse);
  const update = (name: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    void navigate.replace(`/workspace?${next}`);
  };

  const rows: ExploreRow[] = [];
  track?.points.forEach((point, index) => {
    const time = point[2] * 1000;
    rows.push({
      id: `point:${index}`,
      kind: "GPS",
      start: time,
      time: Number.isFinite(time) ? presentTime(new Date(time).toISOString()) : "Time unavailable",
      text: `Recorded point ${index + 1} of ${track.points.length}`,
      point: index,
    });
  });
  for (const page of messages.data?.pages ?? []) {
    for (const message of page.items) {
      rows.push({
        id: `message:${message.id}`,
        kind: "Message",
        start: Date.parse(message.date ?? ""),
        time: presentTime(message.date),
        text: [message.sender || message.direction, message.body].filter(Boolean).join(" · ") || "Message",
      });
    }
  }
  for (const page of claims.data?.pages ?? []) {
    for (const item of page.items) {
      if (item.kind !== "claim") continue;
      const statement = timeline.axis === "said";
      rows.push({
        id: `claim:${item.id}`,
        kind: "Claim",
        start: Date.parse((statement ? item.time.said_at : (item.time.occurred_start ?? item.time.start)) ?? ""),
        end: statement ? undefined : Date.parse(item.time.occurred_end ?? item.time.end ?? ""),
        time: statement ? presentTime(item.time.said_at) : formatTimeBound(item.time.occurred),
        text: item.quote || item.proposition || item.kind_label || "Statement",
      });
    }
  }

  // The API dates are half-open. A claim interval can overlap the window while its start falls outside.
  const overlaps = (row: ExploreRow, from: number, to: number) =>
    row.start < to && (row.start >= from || (row.end !== undefined && row.end > from));
  const dated = rows.filter((row) => overlaps(row, bounds.start, bounds.end)).sort((a, b) => a.start - b.start);
  const undated = rows.filter((row) => !Number.isFinite(row.start));
  const visible = dated.filter((row) => overlaps(row, start, stop));
  const buckets: Record<string, number> = {};
  for (const row of dated) {
    const day = easternDay(Math.max(bounds.start, row.start));
    const bucket = Date.parse(easternMidnightUtc(day));
    buckets[bucket] = (buckets[bucket] ?? 0) + 1;
  }
  const series = histogramSeries(buckets);
  const selectBucket = (day: string) => {
    if (!day) {
      update("ts_day", "");
      return;
    }
    const next = histogramRangeChip(easternMidnightUtc(day), easternMidnightUtc(addDays(day, 1)));
    const [range] = replaceHistogramRange(chip ? [chip] : [], next);
    update("ts_day", easternDay(Date.parse(range.value.split(",")[0])));
  };
  const options = histogramOptions();
  const sourceStatus = [
    { label: "GPS", error: query.error, pending: query.isPending, count: track?.points.length ?? 0 },
    {
      label: "Messages",
      error: tables.error || messages.error,
      pending: tables.isPending || (!!table && messages.isPending),
      count: rows.filter((row) => row.kind === "Message").length,
    },
    {
      label: "Claims",
      error: claims.error,
      pending: claims.isPending,
      count: rows.filter((row) => row.kind === "Claim").length,
    },
  ];

  return (
    <section className="pw-card grid gap-4 p-4" aria-label="Timesketch Explore">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2>Timesketch</h2>
          <p className="pw-summary-description">
            {windowLabel.formatRange(new Date(startAt), new Date(easternMidnightUtc(end)))} · Eastern time
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <AppLink className="pw-button" href={geoTrackHref(params, "geo")}>
            Back to GPS track
          </AppLink>
          <AppLink className="pw-button" href={geoTrackHref(params, "graph")}>
            Graph
          </AppLink>
        </div>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        <label>
          Message table{" "}
          <select
            value={table?.id ?? ""}
            onChange={(event) => update("g_sms_table", event.target.value)}
            disabled={!choices.length}
          >
            {!choices.length && <option value="">No tables available</option>}
            {choices.map((choice) => (
              <option key={choice.id} value={choice.id}>
                {choice.label}
              </option>
            ))}
          </select>
        </label>
        <AppLink
          className="pw-button"
          href={timelineStateHref(params, { axis: timeline.axis === "said" ? "occurred" : "said" })}
        >
          {timeline.axis === "said" ? "Use reported event time" : "Use statement time"}
        </AppLink>
      </div>
      <ul className="flex list-none flex-wrap gap-3 p-0" aria-label="Source coverage">
        {sourceStatus.map(({ label, error, pending, count }) => (
          <li key={label} role={error ? "alert" : undefined}>
            <strong>{label}</strong> · {error ? error.message : pending ? "Reading…" : `${count} loaded`}
          </li>
        ))}
      </ul>
      {!query.isPending && !query.isError && !track && (
        <p role="alert">The selected track is unavailable in this source and window.</p>
      )}
      {series.length > 0 && (
        <div aria-label="Timesketch event histogram">
          <label>
            Filter by day{" "}
            <select value={selected ? date : ""} onChange={(event) => selectBucket(event.target.value)}>
              <option value="">Full window</option>
              {series.map(([epoch, count]) => (
                <option key={epoch} value={easternDay(epoch)}>
                  {dayLabel.format(new Date(epoch))} · {count} loaded
                </option>
              ))}
            </select>
          </label>
          <Chart
            type="bar"
            height={125}
            series={[{ name: "Loaded events", data: series }]}
            options={{
              ...options,
              chart: {
                ...options.chart,
                animations: { enabled: false },
                toolbar: { show: false },
                events: {
                  dataPointSelection: (_event, _chart, config) => {
                    const bucket = series[config?.dataPointIndex ?? -1];
                    if (bucket) selectBucket(easternDay(bucket[0]));
                  },
                },
              },
              xaxis: {
                ...options.xaxis,
                labels: {
                  formatter: (value, timestamp) =>
                    timestamp === undefined ? String(value) : dayLabel.format(new Date(timestamp)),
                },
              },
              tooltip: { ...options.tooltip, x: { formatter: (epoch) => dayLabel.format(Number(epoch)) } },
            }}
          />
        </div>
      )}
      <div className="max-h-[55vh] overflow-auto">
        <table className="w-full text-left text-sm" aria-label="Unified timeline events">
          <thead className="sticky top-0 bg-pw-surface">
            <tr>
              <th scope="col" className="p-2">
                Time (ET)
              </th>
              <th scope="col" className="p-2">
                Source
              </th>
              <th scope="col" className="p-2">
                Record
              </th>
            </tr>
          </thead>
          <tbody>
            {[...visible, ...(selected ? [] : undated)].map((row) => (
              <tr key={row.id} className="border-t border-pw-border-subtle">
                <td className="min-w-40 p-2 align-top">{row.time}</td>
                <td className="p-2 align-top">{row.kind}</td>
                <td className="whitespace-pre-wrap break-words p-2">
                  {row.point === undefined ? (
                    row.text
                  ) : (
                    <AppLink className="underline" href={geoTrackHref(params, "geo", row.point)}>
                      {row.text}
                    </AppLink>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!visible.length && (selected || !undated.length) && <p className="p-2">No loaded records in this range.</p>}
      </div>
      {(messages.hasNextPage || claims.hasNextPage) && (
        <div className="flex flex-wrap items-center gap-2">
          {messages.hasNextPage && (
            <button
              type="button"
              className="pw-button"
              disabled={messages.isFetchingNextPage}
              onClick={() => void messages.fetchNextPage()}
            >
              Load more messages
            </button>
          )}
          {claims.hasNextPage && (
            <button
              type="button"
              className="pw-button"
              disabled={claims.isFetchingNextPage}
              onClick={() => void claims.fetchNextPage()}
            >
              Load more claims
            </button>
          )}
        </div>
      )}
    </section>
  );
}
