/** "Waiting on you": every processing run stopped at a review step that needs Matt, on the Workspace overview.
 * Matt, 2026-11-22 20:25 EST, chose this from the workflow review (docs/planning/workbench-review-20261122/REVIEW.md, 1A):
 * the chatgpt export sat at its metadata review for almost six days with nothing on the overview saying so.
 * Inputs: the review API's pending list (the same read the Metadata and Knowledge review screens use) and the created
 * cells, to name each package and open its review with the cell selected.
 * Output: one row per waiting package and review step, oldest first; nothing at all when nothing waits.
 * Effects: GET reads only, refreshed on focus and every 15 s; no run is started or released here.
 * Claude Code · Opus 5.5 · 2026-11-22.
 * Proposals pending a decision join the same list, by age, each
 * opening its own review (Matt 2026-11-23 06:41 EST: "Yes, add proposals"). Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useEffect, useState } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Hourglass } from "lucide-react";
import {
  heldBatchProcessingHref,
  readPendingReviews,
  type HeldBatchReference,
  type ReviewPause,
} from "@/lib/review-client";
import { AppLink } from "@/lib/router-compat";
import { studioApi, studioKeys, type StudioContainerView } from "@/lib/studio-client";
import { proposalApi, type StudioProposal } from "@/lib/studio-membership-client";
import { KIND_LABELS, PROPOSALS_KEY, proposalHref, proposalSummary } from "@/lib/studio-proposals";
import { packageHref, proposalPackage } from "@/app/package/package-links";
import { useContainerPaths } from "@/components/review/use-container-paths";
import { readableTime } from "@/components/review/review-time";
import { PENDING_REVIEW_KEY } from "@/components/review/use-package-reviews";
import { Popover, PopoverContent, PopoverTrigger } from "@/platform-ui/donors/origin-ui/popover";
import { containerLabel, packageLabel, useCreatedContainers } from "./container-data";
import type { WorkspaceSection } from "./workspace-state";

/** P3 opens the same held batch that Activity links to on the run's Processing screen. */
const STEPS: Record<ReviewPause, { label: string; action: string; section: WorkspaceSection }> = {
  P1: { label: "Metadata review", action: "Review metadata", section: "metadata" },
  P2: { label: "Chunk review", action: "Review chunks", section: "chunks" },
  P3: { label: "Candidate review", action: "Review candidates", section: "workflow" },
};

export interface WaitingItem {
  key: string;
  pause: ReviewPause;
  packageId: string;
  packageName: string;
  containerId?: string;
  containerName?: string;
  files: string[];
  since: string;
  heldBatch?: HeldBatchReference;
  /** The run this wait belongs to. A new run of a package clears its older runs, so each package has one. */
  workflowId: string;
}

/** Group the pending reviews by package and step, named from the created containers that own each package. */
function useWaitingItems() {
  const pending = useQuery({
    queryKey: PENDING_REVIEW_KEY,
    queryFn: ({ signal }) => readPendingReviews(undefined, signal),
    retry: false,
    staleTime: 5_000,
    refetchOnWindowFocus: "always",
    refetchInterval: 15_000,
  });
  const listing = useCreatedContainers();
  const containers = listing.data?.containers ?? [];
  const views = useQueries({
    queries: containers.map((container) => ({
      queryKey: studioKeys.containerView(container.container_id),
      queryFn: ({ signal }: { signal: AbortSignal }) => studioApi.containerView(container.container_id, signal),
      enabled: !!pending.data?.runs.some((run) => run.pending?.reviews.length),
      staleTime: 30_000,
      retry: false,
    })),
  });
  const owners = new Map<string, { view: StudioContainerView; name: string }>();
  for (const result of views) {
    if (!result.data) continue;
    for (const pkg of result.data.packages) owners.set(pkg.unit_id, { view: result.data, name: packageLabel(pkg) });
  }
  const items = new Map<string, WaitingItem>();
  for (const run of pending.data?.runs ?? []) {
    if (!run.pending || run.pending.workflow_id !== run.workflow_id) continue;
    const owner = owners.get(run.pending.package_id);
    for (const review of run.pending.reviews) {
      const heldBatch =
        review.pause === "P3" && review.batch_key
          ? {
              workflowId: run.workflow_id,
              packageId: run.pending.package_id,
              fileKey: review.file_key,
              batchKey: review.batch_key,
            }
          : undefined;
      /* One row per run and step: grouping across runs merged a six-day-old run into the current one (Matt 2026-11-23 07:27). */
      const key = JSON.stringify([run.pending.package_id, review.pause, run.workflow_id, heldBatch?.batchKey]);
      const item = items.get(key) ?? {
        key,
        pause: review.pause,
        packageId: run.pending.package_id,
        heldBatch,
        workflowId: run.workflow_id,
        packageName: owner?.name ?? run.pending.package_id,
        files: [],
        since: review.waiting_since,
        ...(owner
          ? { containerId: owner.view.container.unit_id, containerName: containerLabel(owner.view.container) }
          : {}),
      };
      item.files.push(review.path);
      if (Date.parse(review.waiting_since) < Date.parse(item.since)) item.since = review.waiting_since;
      items.set(key, item);
    }
  }
  const resolving = views.some((result) => result.isPending && result.fetchStatus !== "idle") || listing.isPending;
  return {
    pending,
    resolving,
    cellNames: new Map(containers.map((cell) => [cell.container_id, cell.label])),
    items: [...items.values()].sort((a, b) => Date.parse(a.since) - Date.parse(b.since)),
    failedRuns: pending.data?.runs.filter((run) => !!run.error).length ?? 0,
  };
}

/** Keep failed proposals in proposal history. Only pending ones need a decision here. */
function useWaitingProposals() {
  const proposals = useQuery({
    queryKey: [...PROPOSALS_KEY, "all"],
    queryFn: ({ signal }) => proposalApi.all(signal),
    retry: false,
    staleTime: 5_000,
    refetchOnWindowFocus: "always",
    refetchInterval: 15_000,
  });
  const waiting = (proposals.data ?? []).filter((proposal) => proposal.state === "pending");
  return { proposals, waiting };
}

type Row = { key: string; since: string } & (
  { kind: "review"; item: WaitingItem } | { kind: "proposal"; proposal: StudioProposal }
);

/** Render the strip under the overview heading. An honest error or truncation note shows even when no item does. */
const OPEN_KEY = "pw-waiting-open";
export function WaitingOnYou({ compact = false }: { compact?: boolean }) {
  const storageKey = `${OPEN_KEY}-decisions`;
  /* Pinned at the top of every screen; collapsible to one line, remembered per browser (Matt 2026-11-23 08:45 EST). */
  const [open, setOpen] = useState(() => {
    if (compact) return false;
    try {
      const saved = window.localStorage.getItem(storageKey);
      return saved === "true";
    } catch {
      return false;
    }
  });
  useEffect(() => {
    if (compact) return;
    try {
      window.localStorage.setItem(storageKey, String(open));
    } catch {
      /* still works without storage */
    }
  }, [compact, open, storageKey]);
  const { pending, resolving, items, failedRuns, cellNames } = useWaitingItems();
  const { proposals, waiting } = useWaitingProposals();
  const pathOf = useContainerPaths(items.map((item) => item.containerId ?? ""));
  const rows: Row[] = [
    ...items.map((item) => ({ key: item.key, since: item.since, kind: "review" as const, item })),
    ...waiting.map((proposal) => ({
      key: "proposal:" + proposal.proposal_id,
      since: proposal.proposed_at,
      kind: "proposal" as const,
      proposal,
    })),
  ].sort((a, b) => Date.parse(a.since) - Date.parse(b.since));
  const incomplete = !!(pending.data?.truncated || failedRuns || pending.isError || proposals.isError);
  if (!rows.length && !incomplete) return null;
  const details = (
    <div id="pw-waiting-details">
      {(compact || open) && rows.length > 0 && (
        <ul className="pw-waiting-list" id="pw-waiting-list">
          {rows.map((row) => {
            if (row.kind === "proposal") {
              const { proposal } = row;
              const summary = proposalSummary(proposal, (id) => cellNames.get(id));
              return (
                <li key={row.key}>
                  <span className="pw-waiting-what">
                    <strong>{summary}</strong>
                    <span className="pw-waiting-step">{KIND_LABELS[proposal.kind] ?? proposal.kind}</span>
                  </span>
                  <time className="pw-waiting-time" dateTime={proposal.proposed_at} title={proposal.proposed_at}>
                    Waiting for you since {readableTime(proposal.proposed_at)}
                  </time>
                  {/* A one-package proposal opens that package's step flow at Approve (Matt 2026-11-23 08:38). */}
                  <AppLink
                    className="pw-button"
                    href={
                      proposalPackage(proposal.request)
                        ? packageHref(proposalPackage(proposal.request), {
                            proposal: proposal.proposal_id,
                            step: "add",
                          })
                        : proposalHref(proposal.proposal_id)
                    }
                  >
                    Review proposal
                  </AppLink>
                </li>
              );
            }
            const { item } = row;
            const step = STEPS[item.pause] ?? {
              label: `Review ${item.pause}`,
              action: "Open activity",
              section: "workflow" as const,
            };
            const files =
              item.files.length === 1 ? pathOf(item.packageId, item.files[0]) : `${item.files.length} files`;
            return (
              <li key={item.key}>
                <span className="pw-waiting-what" title={"Originally at:\n" + item.files.join("\n")}>
                  <strong>{item.packageName === item.packageId ? files : item.packageName}</strong>
                  <span>
                    {item.containerName ?? (resolving ? "Reading Cell…" : "Cell unavailable")} · {step.label}
                  </span>
                </span>
                <time className="pw-waiting-time" dateTime={item.since} title={item.since}>
                  Waiting for you since {readableTime(item.since)}
                </time>
                {item.heldBatch ? (
                  <AppLink className="pw-button" href={heldBatchProcessingHref(item.heldBatch, item.containerId)}>
                    {step.action}
                  </AppLink>
                ) : (
                  <AppLink
                    className="pw-button"
                    href={packageHref(item.packageId, {
                      container: item.containerId,
                      workflow: item.workflowId,
                      step: item.pause === "P1" ? "process" : "review",
                    })}
                  >
                    {step.action}
                  </AppLink>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {pending.isError && (
        <p className="pw-waiting-note" role="alert">
          Couldn&apos;t check for waiting reviews: {pending.error.message}
        </p>
      )}
      {proposals.isError && (
        <p className="pw-waiting-note" role="alert">
          Couldn&apos;t check for waiting proposals: {proposals.error.message}
        </p>
      )}
      {pending.data?.truncated && (
        <p className="pw-waiting-note" role="status">
          More runs may be waiting: the review list was cut at 200 running runs.
        </p>
      )}
      {failedRuns > 0 && (
        <p className="pw-waiting-note" role="status">
          {failedRuns} running {failedRuns === 1 ? "run" : "runs"} couldn&apos;t be read, so something may be missing
          here.
        </p>
      )}
    </div>
  );
  if (compact) {
    return (
      <div className="pw-waiting-compact">
        <Popover>
          <PopoverTrigger asChild>
            <button
              type="button"
              className="pw-waiting-toggle"
              aria-label={`Waiting on you, ${rows.length} known reviews${incomplete ? ", list incomplete" : ""}`}
            >
              <Hourglass size={14} aria-hidden="true" />
              Waiting on you
              <span className="pw-waiting-count">
                {rows.length}
                {incomplete ? "+" : ""}
              </span>
              <ChevronDown size={14} aria-hidden="true" />
            </button>
          </PopoverTrigger>
          <PopoverContent align="end" aria-label="Waiting on you" className="pw-waiting-popup">
            {details}
          </PopoverContent>
        </Popover>
      </div>
    );
  }
  return (
    <section className="pw-waiting" aria-labelledby="pw-waiting-title">
      <header className="pw-waiting-heading">
        <Hourglass size={16} aria-hidden="true" />
        <h2 id="pw-waiting-title">Waiting on you</h2>
        <span className="pw-waiting-count">{rows.length}</span>
        {!open && rows[0] && <span className="pw-waiting-peek">Oldest since {readableTime(rows[0].since)}</span>}
        <button
          type="button"
          className="pw-waiting-toggle"
          aria-expanded={open}
          aria-controls="pw-waiting-details"
          onClick={() => setOpen(!open)}
        >
          {open ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
          {open ? "Hide" : "Show"}
        </button>
      </header>
      {details}
    </section>
  );
}
