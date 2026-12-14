import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { readTimelinePage } from "@/lib/analysis-timeline-client";
import { formatTimeBound, readTimelineState, timelineQuery, timelineStateHref } from "@/lib/analysis-timeline";
import { useGeoWindow, type GeoPath } from "@/lib/geo-client";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { addDays, easternMidnightUtc, type ScopeState } from "./geo-scope";

const eastern = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  dateStyle: "medium",
  timeStyle: "short",
});
export const presentTime = (value: string | null | undefined) =>
  value && Number.isFinite(Date.parse(value)) ? eastern.format(new Date(value)) : "Time unavailable";

type SmsTable = { id: string; label: string; kind: string };
type SavedMessage = {
  id: string;
  date: string | null;
  sender: string | null;
  body: string | null;
  direction: string | null;
};

async function readSms<T>(path: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal, credentials: "same-origin" });
  const data = await response.json();
  if (!response.ok)
    throw new Error(typeof data.detail === "string" ? data.detail : `SMS read failed (${response.status})`);
  return data as T;
}

export function geoTrackHref(params: URLSearchParams, view: string, index?: number) {
  const next = new URLSearchParams(params);
  next.set("view", view);
  if (index !== undefined) next.set("g_fix", `${next.get("g_sel")}:${index}`);
  if (view !== "geo") {
    const from = next.get("g_start");
    const end = next.get("g_end");
    if (from && end) {
      next.set("tl_from", from);
      next.set("tl_to", addDays(end, 1));
    }
    next.delete("tl_undated");
  }
  return `/workspace?${next}`;
}

export function GeoTrackViewLinks({ sha, scope, trackId }: { sha: string; scope: ScopeState; trackId: string }) {
  const params = new URLSearchParams(useBrowserSearchParams());
  params.set("geo_source", sha);
  params.set("g_start", scope.start);
  params.set("g_end", scope.end);
  params.set("g_sel", `path:${trackId}`);
  return (
    <div className="flex flex-wrap gap-2 px-2 py-1" aria-label="Compare this track">
      <AppLink className="pw-button" href={geoTrackHref(params, "timeline")}>
        Open in Timesketch
      </AppLink>
      <AppLink className="pw-button" href={geoTrackHref(params, "graph")}>
        Open in Graph
      </AppLink>
    </div>
  );
}

export function useGeoTrackAnalysis() {
  const params = useBrowserSearchParams();
  const id = params.get("g_sel")?.match(/^path:(.+)$/)?.[1];
  const sha = params.get("geo_source") ?? "";
  const from = params.get("g_start") ?? "";
  const end = params.get("g_end") ?? "";
  const day = /^\d{4}-\d{2}-\d{2}$/;
  const enabled = Boolean(
    id &&
    /^[a-f0-9]{64}$/i.test(sha) &&
    day.test(from) &&
    day.test(end) &&
    Number.isFinite(Date.parse(from)) &&
    Number.isFinite(Date.parse(end)) &&
    from <= end
  );
  const startAt = enabled ? easternMidnightUtc(from) : "";
  const endAt = enabled ? easternMidnightUtc(addDays(end, 1)) : "";
  const query = useGeoWindow<GeoPath>(sha, "paths", startAt, endAt, 10_000, enabled);
  const track = query.data?.rows.find((row) => row.id === id);
  return { params, enabled, track, query, from, end, startAt, endAt };
}

export function GeoTrackPoints({ params, track }: { params: URLSearchParams; track: GeoPath }) {
  const [point, setPoint] = useState(0);
  if (!track.points.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label>
        Recorded point{" "}
        <select value={point} onChange={(event) => setPoint(Number(event.target.value))}>
          {track.points.map((_, index) => (
            <option key={index} value={index}>
              {index + 1} of {track.points.length}
              {track.point_times_et[index] ? ` · ${track.point_times_et[index].slice(11, 19)} ET` : ""}
            </option>
          ))}
        </select>
      </label>
      <AppLink className="pw-button" href={geoTrackHref(params, "geo", point)}>
        Open point in GPS
      </AppLink>
    </div>
  );
}

export function useGeoTrackSources(selection: ReturnType<typeof useGeoTrackAnalysis>) {
  const { params, enabled, startAt, endAt } = selection;
  const timeline = readTimelineState(params);
  const claimState = {
    ...timeline,
    from: startAt,
    to: endAt,
    undated: false,
    container: "",
    package: "",
  };
  const claimQuery = timelineQuery("claims", claimState);
  const claims = useInfiniteQuery({
    queryKey: ["geo-track-claims", claimQuery.toString()],
    queryFn: ({ signal, pageParam }) =>
      readTimelinePage(timelineQuery("claims", claimState, { cursor: pageParam }), signal),
    enabled,
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    retry: false,
  });
  const tables = useQuery({
    queryKey: ["sms-message-tables"],
    queryFn: ({ signal }) => readSms<{ items: SmsTable[] }>("/v1/sms/tables", signal),
    enabled,
    retry: false,
  });
  const choices = tables.data?.items ?? [];
  const table = choices.find((item) => item.id === params.get("g_sms_table")) ?? choices[0];
  const messages = useInfiniteQuery({
    queryKey: ["geo-track-messages", table?.id, startAt, endAt],
    queryFn: ({ signal, pageParam }) => {
      const query = new URLSearchParams({ from: startAt, to: endAt, offset: String(pageParam) });
      return readSms<{ items: SavedMessage[]; next_offset: number | null }>(
        `/v1/sms/tables/${encodeURIComponent(table!.id)}/window?${query}`,
        signal
      );
    },
    enabled: enabled && Boolean(table),
    initialPageParam: 0,
    getNextPageParam: (last) => last.next_offset,
    retry: false,
  });
  return { timeline, tables, choices, table, messages, claims };
}

export function GeoTrackComparison({ selection }: { selection: ReturnType<typeof useGeoTrackAnalysis> }) {
  const { params, enabled, track, query, from, end } = selection;
  const navigate = useAppNavigate();
  const { timeline, tables, choices, table, messages, claims } = useGeoTrackSources(selection);
  if (!enabled) return null;
  const messageRows = messages.data?.pages.flatMap((page) => page.items) ?? [];
  const claimRows = claims.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <section className="pw-card grid gap-3 p-4" aria-label="GPS track comparison">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2>GPS track</h2>
        <span className="pw-summary-description">
          {from} through {end} ET
        </span>
        <div className="flex flex-wrap gap-2">
          <AppLink className="pw-button" href={geoTrackHref(params, "geo")}>
            Back to GPS track
          </AppLink>
          <AppLink className="pw-button" href={geoTrackHref(params, "timeline")}>
            Timesketch
          </AppLink>
          <AppLink className="pw-button" href={geoTrackHref(params, "graph")}>
            Graph
          </AppLink>
        </div>
      </div>
      {query.isPending ? (
        <p role="status">Opening recorded track…</p>
      ) : query.isError ? (
        <p role="alert">{query.error.message}</p>
      ) : track ? (
        <>
          <p className="pw-summary-description">
            {track.points.length} recorded points · {track.start_et} to {track.end_et} ET
          </p>
          <GeoTrackPoints key={track.id} params={params} track={track} />
        </>
      ) : (
        <p role="alert">This track is unavailable in the selected source and time window.</p>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <div aria-label="Messages in the window">
          <h3>Messages</h3>
          {tables.isError && <p role="alert">{tables.error.message}</p>}
          {choices.length > 0 && (
            <label>
              Message table{" "}
              <select
                value={table?.id ?? ""}
                onChange={(event) => {
                  const next = new URLSearchParams(params);
                  next.set("g_sms_table", event.target.value);
                  void navigate.replace(`/workspace?${next}`);
                }}
              >
                {choices.map((choice) => (
                  <option key={choice.id} value={choice.id}>
                    {choice.label}
                  </option>
                ))}
              </select>
            </label>
          )}
          {messages.isError ? (
            <p role="alert">{messages.error.message}</p>
          ) : tables.isPending || (table && messages.isPending) ? (
            <p role="status">Reading messages…</p>
          ) : !messageRows.length ? (
            <p>
              {table ? "No saved messages in this table and time window." : "No saved message tables are available."}
            </p>
          ) : (
            <ol className="max-h-72 overflow-auto">
              {messageRows.map((message) => (
                <li key={message.id} className="mb-2">
                  <strong>{message.sender || message.direction || "Message"}</strong> {presentTime(message.date)}
                  <p>{message.body}</p>
                </li>
              ))}
            </ol>
          )}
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
        </div>
        <div aria-label="Claims in the window">
          <h3>Claims</h3>
          <AppLink
            className="pw-button"
            href={timelineStateHref(params, { axis: timeline.axis === "said" ? "occurred" : "said" })}
          >
            {timeline.axis === "said" ? "Use reported event time" : "Use statement time"}
          </AppLink>
          {claims.isError ? (
            <p role="alert">{claims.error.message}</p>
          ) : claims.isPending ? (
            <p role="status">Reading claims…</p>
          ) : (
            <>
              <ol className="max-h-72 overflow-auto">
                {claimRows.map(
                  (item) =>
                    item.kind === "claim" && (
                      <li key={item.id} className="mb-2">
                        <strong>{item.kind_label || "Statement"}</strong>
                        <span className="pw-summary-description">
                          {" · "}
                          {timeline.axis === "said"
                            ? presentTime(item.time.said_at)
                            : formatTimeBound(item.time.occurred)}
                        </span>
                        <p>{item.quote || item.proposition}</p>
                      </li>
                    )
                )}
              </ol>
              {!claimRows.length && <p>No claims in this window on the selected time basis.</p>}
              <AppLink className="pw-button" href={geoTrackHref(params, "claims")}>
                Open Claims in this window
              </AppLink>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
