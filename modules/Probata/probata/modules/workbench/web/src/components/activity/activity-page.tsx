import { useQuery } from "@tanstack/react-query";

import { readableTime } from "@/components/review/review-time";
import { typeLabel } from "@/lib/labels";
import {
  listPlatformActivity,
  platformActivityHref,
  PLATFORM_ACTIVITY_KEY,
  type ActivityFilter,
} from "@/lib/platform-workbench-api";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { ActivityOperationsLedger } from "./activity-operations-ledger";
import { BatchActivityPanel } from "./batch-activity-panel";
import { KnowledgeReviewInbox } from "./knowledge-review-inbox";
import { PlatformActivityDetail } from "./platform-activity-detail";

const filters = [
  { id: "open_or_failed", label: "Open and failed" },
  { id: "running", label: "Open" },
  { id: "failed", label: "Failed" },
] as const;

export function ActivityPage() {
  const searchParams = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const batchId = searchParams.get("batch");
  const operationId = searchParams.get("operation");
  const legacy = searchParams.get("view") === "imports" || !!batchId;
  const status = filters.find((filter) => filter.id === searchParams.get("status"))?.id ?? "open_or_failed";

  if (operationId) return <PlatformActivityDetail operationId={operationId} />;
  return (
    <section className="max-w-5xl space-y-4" aria-labelledby="activity-title">
      <header className="flex flex-wrap items-baseline gap-x-4 gap-y-2">
        <h1 id="activity-title" className="text-2xl font-semibold">
          Activity
        </h1>
        {legacy ? (
          <AppLink className="pw-button" href="/activity">
            Workflow activity
          </AppLink>
        ) : (
          <AppLink className="pw-button" href="/activity?view=imports">
            Import history
          </AppLink>
        )}
      </header>
      {legacy ? (
        <>
          {batchId && (
            <BatchActivityPanel
              batchId={batchId}
              mode="LIVE"
              onClose={() => void navigate.replace("/activity?view=imports")}
            />
          )}
          <ActivityOperationsLedger />
          <KnowledgeReviewInbox />
        </>
      ) : (
        <WorkflowActivity status={status} />
      )}
    </section>
  );
}

function WorkflowActivity({ status }: { status: ActivityFilter }) {
  const activity = useQuery({
    queryKey: [...PLATFORM_ACTIVITY_KEY, "list", status],
    queryFn: ({ signal }) => listPlatformActivity(status, signal),
    refetchInterval: 15_000,
    retry: false,
  });

  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <nav aria-label="Workflow status" className="flex flex-wrap gap-2">
          {filters.map((filter) => (
            <AppLink
              key={filter.id}
              className={`pw-button${status === filter.id ? " pw-primary" : ""}`}
              aria-current={status === filter.id ? "page" : undefined}
              href={`/activity?status=${filter.id}`}
            >
              {filter.label}
            </AppLink>
          ))}
        </nav>
        <button
          type="button"
          className="pw-button"
          disabled={activity.isFetching}
          onClick={() => void activity.refetch()}
        >
          {activity.isFetching ? "Checking…" : "Refresh"}
        </button>
      </div>
      {activity.isPending && <p role="status">Reading workflows…</p>}
      {activity.isError && (
        <div role="alert" className="space-y-2">
          <p>Couldn’t refresh workflow activity.{activity.data ? " Showing the last result." : ""}</p>
          <details>
            <summary>Connection details</summary>
            <p className="break-words">{activity.error.message}</p>
          </details>
        </div>
      )}
      {activity.data?.items.length === 0 && <p role="status">No workflows match this filter.</p>}
      {!!activity.data?.items.length && (
        <ul className="divide-y divide-pw-border-subtle rounded-lg border border-pw-border-subtle">
          {activity.data.items.map((run) => (
            <li key={run.run_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
              <div className="min-w-0">
                <strong>{typeLabel(run.workflow_type)}</strong>
                <p className="text-sm text-pw-text-muted">
                  {typeLabel(run.status) || "Status unavailable"}
                  {run.closed_at
                    ? ` · Ended ${readableTime(run.closed_at)}`
                    : run.started_at
                      ? ` · Started ${readableTime(run.started_at)}`
                      : ""}
                </p>
              </div>
              <AppLink className="pw-button" href={platformActivityHref(run.workflow_id)}>
                View run
              </AppLink>
            </li>
          ))}
        </ul>
      )}
      {activity.data?.truncated && (
        <p role="status">Showing the latest workflows. Choose a status to narrow the list.</p>
      )}
    </>
  );
}
