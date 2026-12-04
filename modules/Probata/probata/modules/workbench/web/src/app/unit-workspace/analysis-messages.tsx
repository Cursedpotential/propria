import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { readAnalysisMessagesPage, type AnalysisMessage } from "@/lib/analysis-timeline-client";
import { typeLabel } from "@/lib/labels";

const localTime = new Intl.DateTimeFormat(undefined, {
  year: "numeric",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
  second: "2-digit",
  timeZoneName: "short",
});

function MessageRow({ message }: { message: AnalysisMessage }) {
  const stamp = message.occurred_at;
  const time = stamp ? new Date(stamp) : null;
  return (
    <li className="grid min-w-0 gap-2 rounded-pw-control border border-pw-border-subtle p-3">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <strong className="[overflow-wrap:anywhere]">{message.sender || "Sender unavailable"}</strong>
        <span className="pw-pill pw-pill--neutral">{typeLabel(message.medium)}</span>
        {time && !Number.isNaN(time.getTime()) ? (
          <time className="pw-muted" dateTime={stamp ?? undefined}>
            {localTime.format(time)}
          </time>
        ) : (
          <span className="pw-muted">{stamp || "Time unavailable"}</span>
        )}
      </div>
      <div className="pw-bubble max-w-full">
        <p className="whitespace-pre-wrap">{message.body ?? "No text body"}</p>
      </div>
      {message.sources.length > 0 ? (
        <ul className="pw-summary-description m-0 flex list-none flex-wrap gap-x-4 p-0">
          {message.sources.map((source) => (
            <li key={source.url}>
              <a className="underline" href={source.url} target="_blank" rel="noopener noreferrer">
                Open exact source{source.position ? ` · ${source.position}` : ""}
                {source.byte_start !== null && source.byte_end !== null
                  ? ` · bytes ${source.byte_start}–${source.byte_end}`
                  : ""}
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p className="pw-summary-description">No exact source link available.</p>
      )}
    </li>
  );
}

/** One chronological stream in the service's order, across all selected message sources. */
export function AnalysisMessages({ onOpenSources }: { onOpenSources: () => void }) {
  const [offsets, setOffsets] = useState([0]);
  const offset = offsets.at(-1) ?? 0;
  const page = useQuery({
    queryKey: ["analysis-messages", offset],
    queryFn: ({ signal }) => readAnalysisMessagesPage(offset, signal),
    retry: false,
    staleTime: 30_000,
  });
  const nextOffset = page.data?.next_offset;
  return (
    <div className="pw-module-content grid gap-3 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">Analysis messages</h2>
        <button type="button" className="pw-button" onClick={onOpenSources}>
          Browse sources
        </button>
      </div>
      <nav className="flex flex-wrap items-center gap-2" aria-label="Message pages">
        <button
          type="button"
          className="pw-button"
          disabled={offsets.length === 1}
          onClick={() => setOffsets(offsets.slice(0, -1))}
        >
          Previous page
        </button>
        <span className="pw-summary-description" aria-live="polite">
          Page {offsets.length}
        </span>
        <button
          type="button"
          className="pw-button"
          disabled={typeof nextOffset !== "number"}
          onClick={() => {
            if (typeof nextOffset === "number") setOffsets([...offsets, nextOffset]);
          }}
        >
          Next page
        </button>
      </nav>
      {page.isPending ? (
        <p className="pw-summary-description" role="status">
          Reading Analysis messages…
        </p>
      ) : page.isError ? (
        <div className="flex flex-wrap items-center gap-2">
          <p className="pw-summary-description" role="alert">
            Analysis messages unavailable. {page.error.message}
          </p>
          <button type="button" className="pw-button" disabled={page.isFetching} onClick={() => void page.refetch()}>
            Retry
          </button>
        </div>
      ) : page.data.items.length === 0 ? (
        <p className="pw-summary-description">No Analysis messages on this page.</p>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {page.data.items.map((message) => (
            <MessageRow key={message.id} message={message} />
          ))}
        </ul>
      )}
    </div>
  );
}
