// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan step 1: candidates are read a page at a time, only when shown).
import { useInfiniteQuery } from "@tanstack/react-query";
import { useId, useRef, useState } from "react";
import { studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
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
export function useCandidatePages(enabled: boolean, candidateContainerId = "", provider = "") {
  const query = useInfiniteQuery({
    queryKey: [...studioKeys.candidates(candidateContainerId), provider],
    queryFn: ({ pageParam, signal }) =>
      studioApi.candidatePackages(
        {
          after: pageParam,
          limit: PAGE,
          candidateContainerId: candidateContainerId || undefined,
          provider: provider || undefined,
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
  const [provider, setProvider] = useState("");
  const { query, rows } = useCandidatePages(enabled, "", provider);
  const [preview, setPreview] = useState<{ id: string; title: string } | null>(null);
  const panelId = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const close = () => {
    setPreview(null);
    trigger.current?.focus();
  };
  if (!enabled) return null;
  return (
    <>
      <label>
        Detector
        <select
          value={provider}
          onChange={(event) => {
            setProvider(event.target.value);
            setPreview(null);
          }}
        >
          <option value="">All detectors</option>
          {Object.entries(PROVIDER_NAMES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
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
        <p className="studio-muted">No candidates.</p>
      ) : (
        <div className={compact ? "studio-candidates studio-candidates--compact" : "studio-candidates"}>
          <table className="studio-browser__files">
            <thead>
              <tr>
                {onToggleRow && (
                  <th scope="col">
                    <span className="sr-only">Select</span>
                  </th>
                )}
                <th scope="col">Name</th>
                {!compact && <th scope="col">Kind</th>}
                <th scope="col">Files</th>
                {!compact && <th scope="col">Adopted into</th>}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.candidate_package_id}>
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
                  <td className="studio-ellipsis" title={row.source_uri ?? candidateName(row)}>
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
