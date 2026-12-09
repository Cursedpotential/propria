// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan step 1: candidates are read a page at a time, only when shown).
import { useInfiniteQuery } from "@tanstack/react-query";
import { Fragment, useDeferredValue, useId, useRef, useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import {
  studioApi,
  studioKeys,
  type StudioCandidateFilters,
  type StudioCandidateSort,
  type StudioCandidateSummary,
} from "@/lib/studio-client";
import { typeLabel } from "@/lib/labels";
import { CandidatePreview } from "./candidate-preview";
import { PROVIDER_NAMES } from "./studio-adapter";

const PAGE = 50;

/** The name a person reads for a candidate: its detector title, then its group key, then its ID. */
export function candidateName(candidate: StudioCandidateSummary): string {
  return candidate.title?.trim() || candidate.group_key?.trim() || candidate.candidate_package_id;
}

/** Candidate packages a page at a time from `GET /candidates/candidate_packages`, for as long as `enabled` holds.
 * Inputs: `enabled` (false until the list is shown) and an optional candidate cell. Output: the TanStack infinite query and
 * the flattened rows. Effects: one GET per page; nothing is read while hidden. Choose it instead of the whole-table `GET /packages` read.
 */
function useCandidatePages(enabled: boolean, filters: StudioCandidateFilters) {
  const query = useInfiniteQuery({
    queryKey: [...studioKeys.candidates(), filters],
    queryFn: ({ pageParam, signal }) =>
      studioApi.candidatePackages(
        {
          after: pageParam,
          limit: PAGE,
          ...filters,
        },
        signal
      ),
    initialPageParam: "",
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    enabled,
    staleTime: 30_000,
  });
  const rows = query.data?.pages.flatMap((page) => page.candidate_packages) ?? [];
  return { query, rows };
}

/** A table of candidate packages with Name, Kind, Files and Adopted into, and More for the next page.
 * Inputs: `enabled`; optional `isChecked`/`onToggleRow` add a checkbox column; `isDisabled` locks a row's checkbox. Output:
 * the table. Effects: the paged candidate read only. Detectors' suggestions only: nothing here adopts or writes.
 */
export function CandidateList({
  enabled,
  compact = false,
  isChecked,
  onToggleRow,
  isDisabled,
}: {
  enabled: boolean;
  compact?: boolean;
  isChecked?: (id: string) => boolean;
  onToggleRow?: (row: StudioCandidateSummary) => void;
  isDisabled?: (row: StudioCandidateSummary) => boolean;
}) {
  const [filters, setFilters] = useState<Required<StudioCandidateFilters>>({
    provider: "",
    name: "",
    adoption: "all",
    sort: "name_asc",
    group: "none",
  });
  const { query, rows } = useCandidatePages(enabled, useDeferredValue(filters));
  const [preview, setPreview] = useState<{ id: string; title: string } | null>(null);
  const panelId = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const close = () => {
    setPreview(null);
    trigger.current?.focus();
  };
  const updateFilters = (changes: Partial<StudioCandidateFilters>) => {
    setFilters((previous) => ({ ...previous, ...changes }));
    setPreview(null);
  };
  const sortHeading = (field: "name" | "files", label: string) => {
    const sorted = filters.sort.startsWith(`${field}_`);
    const descending = filters.sort === `${field}_desc`;
    const Icon = sorted ? (descending ? ArrowDown : ArrowUp) : ArrowUpDown;
    return (
      <th scope="col" data-column={field} aria-sort={sorted ? (descending ? "descending" : "ascending") : undefined}>
        <button
          type="button"
          className="studio-candidate-sort"
          onClick={() =>
            updateFilters({ sort: `${field}_${sorted && !descending ? "desc" : "asc"}` as StudioCandidateSort })
          }
        >
          {label}
          <Icon size={12} aria-hidden="true" />
        </button>
      </th>
    );
  };
  if (!enabled) return null;
  return (
    <>
      <div className="studio-candidate-filters">
        <input
          type="search"
          aria-label="Filter candidate names"
          placeholder="Filter by name"
          maxLength={200}
          value={filters.name}
          onChange={(event) => updateFilters({ name: event.target.value })}
        />
        <label>
          Detector
          <select value={filters.provider} onChange={(event) => updateFilters({ provider: event.target.value })}>
            <option value="">All detectors</option>
            {Object.entries(PROVIDER_NAMES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select
            value={filters.adoption}
            onChange={(event) => updateFilters({ adoption: event.target.value as StudioCandidateFilters["adoption"] })}
          >
            <option value="all">All statuses</option>
            <option value="available">Available</option>
            <option value="adopted">Adopted</option>
          </select>
        </label>
        <label>
          Group by
          <select
            value={filters.group}
            onChange={(event) => updateFilters({ group: event.target.value as StudioCandidateFilters["group"] })}
          >
            <option value="none">None</option>
            <option value="type">Package type</option>
          </select>
        </label>
      </div>
      {query.isPending ? (
        <p role="status" className="studio-muted">
          Loading…
        </p>
      ) : query.isError ? (
        <div role="alert">
          <p className="studio-error">{query.error instanceof Error ? query.error.message : "Request failed"}</p>
          <button type="button" className="pw-button" onClick={() => void query.refetch()}>
            Retry
          </button>
        </div>
      ) : !rows.length ? (
        <p role="status" className="studio-muted">
          No candidates match these filters.
        </p>
      ) : (
        <div className={compact ? "studio-candidates studio-candidates--compact" : "studio-candidates"}>
          <table className="studio-browser__files">
            <thead>
              <tr>
                {onToggleRow && (
                  <th scope="col" data-column="select">
                    <span className="sr-only">Select</span>
                  </th>
                )}
                {sortHeading("name", "Name")}
                {!compact && <th scope="col">Kind</th>}
                {sortHeading("files", "Files")}
                {!compact && <th scope="col">Adopted into</th>}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, index) => (
                <Fragment key={row.candidate_package_id}>
                  {filters.group === "type" && (index === 0 || row.kind !== rows[index - 1].kind) && (
                    <tr className="studio-candidate-group">
                      <th colSpan={(compact ? 2 : 4) + (onToggleRow ? 1 : 0)}>
                        {row.kind ? typeLabel(row.kind) : "Unclassified"}
                      </th>
                    </tr>
                  )}
                  <tr>
                    {onToggleRow && (
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Add ${candidateName(row)}`}
                          disabled={isDisabled?.(row) ?? false}
                          checked={isChecked?.(row.candidate_package_id) ?? false}
                          onChange={() => onToggleRow(row)}
                        />
                      </td>
                    )}
                    <td className="studio-ellipsis">
                      <button
                        type="button"
                        className="studio-link"
                        aria-label={`Preview ${candidateName(row)}`}
                        aria-expanded={preview?.id === row.candidate_package_id}
                        aria-controls={preview?.id === row.candidate_package_id ? panelId : undefined}
                        onClick={(event) => {
                          trigger.current = event.currentTarget;
                          if (preview?.id === row.candidate_package_id) close();
                          else setPreview({ id: row.candidate_package_id, title: candidateName(row) });
                        }}
                      >
                        {candidateName(row)}
                      </button>
                    </td>
                    {!compact && <td>{row.kind ?? "—"}</td>}
                    <td>{row.members_total.toLocaleString("en-US")}</td>
                    {!compact && (
                      <td className="studio-mono studio-ellipsis" title={row.adopted_into ?? undefined}>
                        {row.adopted_into ?? "—"}
                      </td>
                    )}
                  </tr>
                </Fragment>
              ))}
            </tbody>
          </table>
          {query.hasNextPage && (
            <button
              type="button"
              className="pw-button"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              {query.isFetchingNextPage ? "Loading…" : "More"}
            </button>
          )}
        </div>
      )}
      {preview && (
        <CandidatePreview
          id={preview.id}
          title={preview.title}
          panelId={panelId}
          onClose={close}
          onPreview={(id, title) => setPreview({ id, title })}
        />
      )}
    </>
  );
}
