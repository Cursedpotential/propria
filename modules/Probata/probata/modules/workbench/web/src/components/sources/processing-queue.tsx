// Byline: Micah · 2026-11-21. The existing Platform API owns the queue and its schedule.
import { AppLink } from "@/lib/router-compat";
import type { useProcessingQueue } from "./use-processing-queue";

type QueueControls = ReturnType<typeof useProcessingQueue>;

export function ProcessingQueueControls({ controls }: { controls: QueueControls }) {
  const { queue, schedule, action } = controls;
  const currentSchedule = schedule.data;
  return (
    <section
      className="space-y-2 rounded-pw-control border border-pw-border-subtle bg-pw-surface p-3"
      aria-label="Processing queue"
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h3 className="font-semibold">Queue</h3>
        {queue.isPending && (
          <span role="status" className="studio-muted">
            Reading queue…
          </span>
        )}
        {queue.isError && (
          <button type="button" className="pw-button" onClick={() => void queue.refetch()}>
            Retry queue
          </button>
        )}
        {queue.data?.defined && !queue.isError && (
          <>
            <span className="studio-muted">
              {queue.data.packages.length}
              {queue.data.truncated ? "+" : ""} waiting to be processed
            </span>
            {currentSchedule && !schedule.isError && (
              <>
                <span className="studio-muted">
                  Runs on its own every 15 minutes: {currentSchedule.enabled ? "on" : "off"}
                </span>
                <button
                  type="button"
                  className="pw-button"
                  disabled={action.isPending}
                  onClick={() => action.mutate({ kind: currentSchedule.enabled ? "disable" : "enable" })}
                >
                  {currentSchedule.enabled ? "Turn off" : "Turn on"}
                </button>
                <button
                  type="button"
                  className="pw-button"
                  disabled={action.isPending || !queue.data.packages.length || !!currentSchedule.running?.length}
                  onClick={() => action.mutate({ kind: "run" })}
                >
                  Process the queue now
                </button>
                {!!currentSchedule.running?.length && <span className="studio-muted">The queue is running</span>}
              </>
            )}
            {schedule.isPending && (
              <span role="status" className="studio-muted">
                Reading schedule…
              </span>
            )}
          </>
        )}
      </div>
      {queue.isError && (
        <p role="alert" className="studio-error">
          Queue unavailable: {queue.error.message}
        </p>
      )}
      {queue.data?.defined === false && !queue.isError && (
        <p className="studio-muted">Queue storage is not configured on this host.</p>
      )}
      {schedule.isError && (
        <p role="alert" className="studio-error">
          Schedule unavailable: {schedule.error.message}{" "}
          <button type="button" className="studio-link" onClick={() => void schedule.refetch()}>
            Retry schedule
          </button>
        </p>
      )}
      {action.isError && (
        <p role="alert" className="studio-error">
          {action.error.message}
        </p>
      )}
      {action.data && (
        <p role="status" className="studio-muted">
          {action.data}
        </p>
      )}
    </section>
  );
}

export function PackageQueueActions({
  controls,
  packageId,
  label,
}: {
  controls: QueueControls;
  packageId: string;
  label: string;
}) {
  const { queue, action } = controls;
  if (!queue.data?.defined || queue.isError) return <span className="studio-muted">—</span>;
  const mark = queue.data.packages.find((entry) => entry.package_id === packageId);
  if (!mark)
    return (
      <button
        type="button"
        className="pw-button"
        disabled={action.isPending || queue.data.truncated}
        aria-label={`Queue ${label} for processing`}
        onClick={() => action.mutate({ kind: "queue", packageId })}
      >
        Add to queue
      </button>
    );
  const href = mark.workflow_id
    ? `/processing?${new URLSearchParams({ container: mark.container_id, package: packageId, workflow: mark.workflow_id })}`
    : null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="studio-muted">In the queue, number {mark.processing_queue_order}</span>
      {href ? (
        <AppLink
          className="pw-button"
          href={href}
          target="_blank"
          rel="noopener"
          aria-label={`Open processing for ${label} in new tab`}
        >
          Watch it run
        </AppLink>
      ) : (
        <span className="studio-muted">Not started yet</span>
      )}
      <button
        type="button"
        className="studio-link"
        disabled={action.isPending}
        aria-label={`Remove ${label} from queue`}
        onClick={() => action.mutate({ kind: "unqueue", packageId })}
      >
        Take out of queue
      </button>
    </div>
  );
}
