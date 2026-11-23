/** "Waiting on you": every processing run stopped at a review step that needs Matt, on the Workspace overview.
 * Matt, 2026-11-22 20:25 EST, chose this from the workflow review (docs/planning/workbench-review-20261122/REVIEW.md, 1A):
 * the chatgpt export sat at its metadata review for almost six days with nothing on the overview saying so.
 * Inputs: the review API's pending list (the same read the Metadata and Knowledge review screens use) and the created
 * containers, to name each package and open its review with the container selected.
 * Output: one row per waiting package and review step, oldest first; nothing at all when nothing waits.
 * Effects: GET reads only, refreshed on focus and every 15 s; no run is started or released here.
 * Claude Code · Opus 5.5 · 2026-11-22.
 */
import { useQueries, useQuery } from "@tanstack/react-query";
import { Hourglass } from "lucide-react";
import { heldBatchProcessingHref, readPendingReviews, type HeldBatchReference, type ReviewPause } from "@/lib/review-client";
import { AppLink } from "@/lib/router-compat";
import { studioApi, studioKeys, type StudioContainerView } from "@/lib/studio-client";
import { formatReviewWait } from "@/components/review/review-time";
import { PENDING_REVIEW_KEY } from "@/components/review/use-package-reviews";
import { containerLabel, packageLabel, useCreatedContainers } from "./container-data";
import type { WorkspaceSection } from "./workspace-state";

/** P3 opens the same held batch that Activity links to on the run's Processing screen. */
const STEPS: Record<ReviewPause, { label: string; action: string; section: WorkspaceSection }> = {
  P1: { label: "Metadata review", action: "Review metadata", section: "metadata" },
  P2: { label: "Chunk review", action: "Review chunks", section: "chunks" },
  P3: { label: "Candidate review", action: "Review candidates", section: "workflow" },
};

export interface WaitingItem {
  key: string; pause: ReviewPause; packageId: string; packageName: string;
  containerId?: string; containerName?: string; files: string[]; since: string; heldBatch?: HeldBatchReference;
}

/** Open one waiting review with its container selected; the Knowledge card also switches to its Proposed view. */
export type OpenWaiting = (item: WaitingItem, section: WorkspaceSection) => void;

/** Group the pending reviews by package and step, named from the created containers that own each package. */
function useWaitingItems() {
  const pending = useQuery({
    queryKey: PENDING_REVIEW_KEY, queryFn: ({ signal }) => readPendingReviews(undefined, signal),
    retry: false, staleTime: 5_000, refetchOnWindowFocus: "always", refetchInterval: 15_000,
  });
  const listing = useCreatedContainers();
  const containers = listing.data?.containers ?? [];
  const views = useQueries({ queries: containers.map(container => ({
    queryKey: studioKeys.containerView(container.container_id),
    queryFn: ({ signal }: { signal: AbortSignal }) => studioApi.containerView(container.container_id, signal),
    enabled: !!pending.data?.runs.some(run => run.pending?.reviews.length), staleTime: 30_000, retry: false,
  })) });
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
      const heldBatch = review.pause === "P3" && review.batch_key ? {
        workflowId: run.workflow_id, packageId: run.pending.package_id, fileKey: review.file_key, batchKey: review.batch_key,
      } : undefined;
      const key = JSON.stringify([run.pending.package_id, review.pause, heldBatch?.workflowId, heldBatch?.batchKey]);
      const item = items.get(key) ?? { key, pause: review.pause, packageId: run.pending.package_id, heldBatch,
        packageName: owner?.name ?? run.pending.package_id, files: [], since: review.waiting_since,
        ...(owner ? { containerId: owner.view.container.unit_id, containerName: containerLabel(owner.view.container) } : {}) };
      item.files.push(review.path);
      if (Date.parse(review.waiting_since) < Date.parse(item.since)) item.since = review.waiting_since;
      items.set(key, item);
    }
  }
  const resolving = views.some(result => result.isPending && result.fetchStatus !== "idle") || listing.isPending;
  return {
    pending, resolving,
    items: [...items.values()].sort((a, b) => Date.parse(a.since) - Date.parse(b.since)),
    failedRuns: pending.data?.runs.filter(run => !!run.error).length ?? 0,
  };
}

/** Render the strip under the overview heading. An honest error or truncation note shows even when no item does. */
export function WaitingOnYou({ onOpen }: { onOpen: OpenWaiting }) {
  const { pending, resolving, items, failedRuns } = useWaitingItems();
  if (pending.isError) return <p className="pw-waiting-note" role="alert">Couldn't check for waiting reviews: {pending.error.message}</p>;
  if (!items.length && !pending.data?.truncated && !failedRuns) return null;
  return <section className="pw-waiting" aria-labelledby="pw-waiting-title">
    <header className="pw-waiting-heading"><Hourglass size={16} aria-hidden="true" />
      <h2 id="pw-waiting-title">Waiting on you</h2>
      <span className="pw-waiting-count">{items.length}</span>
    </header>
    {items.length > 0 && <ul className="pw-waiting-list">
      {items.map(item => {
        const step = STEPS[item.pause] ?? { label: `Review ${item.pause}`, action: "Open activity", section: "workflow" as const };
        const files = item.files.length === 1 ? item.files[0] : `${item.files.length} files`;
        return <li key={item.key}>
          <span className="pw-waiting-step">{step.label}</span>
          <span className="pw-waiting-what" title={item.files.join("\n")}>
            <strong>{item.containerName ?? (resolving ? "Reading container…" : "Container not found")}</strong>
            <span>{files}</span>
          </span>
          <time className="pw-waiting-time" dateTime={item.since} title={item.since}>Waiting {formatReviewWait(item.since, pending.dataUpdatedAt)}</time>
          {item.heldBatch ? <AppLink className="pw-button" href={heldBatchProcessingHref(item.heldBatch, item.containerId)}>{step.action}</AppLink>
            : <button type="button" className="pw-button" disabled={!item.containerId} onClick={() => onOpen(item, step.section)}>
              {item.pause === "P3" ? "Open activity" : step.action}
            </button>}
        </li>;
      })}
    </ul>}
    {pending.data?.truncated && <p className="pw-waiting-note" role="status">More runs may be waiting: the review list was cut at 200 running runs.</p>}
    {failedRuns > 0 && <p className="pw-waiting-note" role="status">{failedRuns} running {failedRuns === 1 ? "run" : "runs"} couldn't be read, so something may be missing here.</p>}
  </section>;
}
