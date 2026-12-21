/** One lane of the Search workspace: a header with its own count, a keyboard-selectable list, its own error and its own Load more.
 * Inputs: lane kind, the typed words, the selected path and a select callback. Output: the lane.
 * Effects: one read-only `GET /api/intake/discovery/search` per lane (never `kind=both`), through `searchLane`.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7).
 */
import { useEffect, useMemo, useState, type KeyboardEvent } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { searchLane } from "@/lib/search-client";
import {
  LANE_STEPS,
  SEARCH_SCOPES,
  formatDistance,
  formatSize,
  groupMeaningRows,
  type LaneKind,
  type QualityView,
  type SearchRow,
  type SearchScope,
} from "@/lib/search-model";

export interface LaneEntry {
  row: SearchRow;
  chunks: number;
}

/** The selected row's lane entries, for the page to show in the inspector. */
export function SearchLane(props: {
  kind: LaneKind;
  q: string;
  selectedPath: string | null;
  selectedLane: LaneKind | null;
  quality: QualityView;
  scope: SearchScope;
  onSelect: (entry: LaneEntry, lane: LaneKind) => void;
  onRows: (lane: LaneKind, entries: LaneEntry[]) => void;
}) {
  const { kind, q, selectedPath, selectedLane, quality, scope, onSelect, onRows } = props;
  const meaning = kind === "vectors";
  const [step, setStep] = useState(0);
  const limit = LANE_STEPS[step];
  const result = useQuery({
    queryKey: ["find7-search", kind, q, limit, quality, scope],
    queryFn: ({ signal }) => searchLane(q, kind, limit, signal, quality, scope),
    enabled: q.length > 0,
    retry: false,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
  });
  const items = useMemo(() => result.data?.items ?? [], [result.data]);
  const entries: LaneEntry[] = useMemo(
    () => (meaning ? groupMeaningRows(items) : items.map((row) => ({ row, chunks: 1 }))),
    [items, meaning]
  );
  // Hand the loaded entries up so a reload can find the selected row again.
  useEffect(() => {
    if (result.data) onRows(kind, entries);
  }, [result.data, entries, kind, onRows]);
  const total = meaning ? items.length : entries.length;
  const canMore = !!result.data && items.length >= limit && step < LANE_STEPS.length - 1;
  const atCap = !!result.data && items.length >= limit && step === LANE_STEPS.length - 1;
  const title = meaning ? "By content" : "By name or path";
  const hasDistances = entries.some(({ row }) => row.match === "vector" && row.score !== null);
  const unavailable = Object.entries(result.data?.scope_status ?? {})
    .filter(([, status]) => !status.available)
    .map(([name]) => SEARCH_SCOPES[name as SearchScope] ?? name);

  const move = (event: KeyboardEvent<HTMLUListElement>) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const at = selectedLane === kind ? entries.findIndex((entry) => entry.row.path === selectedPath) : -1;
    const next = event.key === "ArrowDown" ? Math.min(entries.length - 1, at + 1) : Math.max(0, at < 0 ? 0 : at - 1);
    if (!entries[next]) return;
    onSelect(entries[next], kind);
    event.currentTarget.querySelectorAll<HTMLElement>("[role=option]")[next]?.focus();
  };

  return (
    <section
      className="min-w-0 rounded-pw-control border border-pw-border-subtle bg-pw-surface"
      aria-label={`${title} results`}
    >
      <header className="border-b border-pw-border-subtle px-3 py-2">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="text-sm font-semibold">{title}</h2>
          <span className="text-xs text-pw-text-muted" role="status">
            {!q
              ? "Type words to search"
              : result.isPending
                ? "Searching…"
                : result.isError
                  ? "Unavailable"
                  : meaning
                    ? `${entries.length.toLocaleString()} results`
                    : `${total.toLocaleString()} shown`}
          </span>
        </div>
        {!result.isPlaceholderData && unavailable.length > 0 && (
          <p className="mt-1 text-xs text-pw-text-muted">Unavailable: {unavailable.join(", ")}</p>
        )}
        {!result.isPlaceholderData && result.data?.complete === false && (
          <p className="mt-1 text-xs text-pw-text-muted">Search coverage is incomplete.</p>
        )}
      </header>
      {result.isError && (
        <p className="px-3 py-3 text-sm text-pw-danger" role="alert">
          {meaning ? "Content search" : "Name search"} unavailable:{" "}
          {result.error instanceof Error ? result.error.message : "the search did not answer."}
        </p>
      )}
      {result.data && !entries.length && (
        <p className="px-3 py-3 text-sm text-pw-text-muted">
          {meaning ? "No available content matched these words." : "No file name or path matched these words."}
        </p>
      )}
      {entries.length > 0 && (
        <ul
          role="listbox"
          aria-label={`${title} rows`}
          className="max-h-[60vh] divide-y divide-pw-border-subtle overflow-auto"
          onKeyDown={move}
        >
          {entries.map(({ row, chunks }, index) => {
            const selected = selectedLane === kind && selectedPath === row.path;
            return (
              <li
                key={`${row.path}:${index}`}
                role="option"
                aria-selected={selected}
                tabIndex={selected || (!selectedPath && index === 0) ? 0 : -1}
                onClick={() => onSelect({ row, chunks }, kind)}
                className={`cursor-pointer px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-pw-accent ${selected ? "bg-pw-surface-hover" : "hover:bg-pw-surface-hover/50"}`}
              >
                <div className="flex items-baseline justify-between gap-2">
                  <span className="truncate font-medium" title={row.filename}>
                    {row.filename || row.path}
                  </span>
                  <span className="shrink-0 text-xs text-pw-text-muted">
                    {row.match === "vector" && row.score !== null
                      ? `distance ${formatDistance(row.score)}${chunks > 1 ? ` · x${chunks} chunks` : ""}`
                      : (row.source ?? formatSize(row.size))}
                  </span>
                </div>
                <div className="truncate text-xs text-pw-text-muted" dir="rtl" title={row.path}>
                  <bdi>{row.path}</bdi>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {hasDistances && (
        <p className="px-3 pt-2 text-xs text-pw-text-muted">Distance is the raw value: lower is closer.</p>
      )}
      <footer className="flex items-center justify-between gap-2 px-3 py-2">
        <span className="text-xs text-pw-text-muted">
          {atCap ? "This is the most the server returns for one search (100)." : ""}
        </span>
        {canMore && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={result.isFetching}
            onClick={() => setStep(step + 1)}
          >
            {result.isFetching ? "Loading…" : `Load more (up to ${LANE_STEPS[step + 1]})`}
          </Button>
        )}
      </footer>
    </section>
  );
}
