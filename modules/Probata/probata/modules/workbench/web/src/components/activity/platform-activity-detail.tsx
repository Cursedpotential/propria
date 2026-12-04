import { useQuery } from "@tanstack/react-query";
import { readPlatformActivity } from "@/lib/platform-workbench-api";
import { typeLabel } from "@/lib/labels";
import { displayDate } from "@/surfaces/redesign/preview-format";
import { Details, Failure, PreviewPage, pane, secondary } from "@/surfaces/redesign/preview-ui";

export function PlatformActivityDetail({ operationId }: { operationId: string }) {
  const { data, error, isLoading } = useQuery({
    queryKey: ["platform-activity", operationId],
    queryFn: ({ signal }) => readPlatformActivity(operationId, signal),
    refetchInterval: (query) => (query.state.data?.status === "running" ? 3000 : false),
  });
  return (
    <PreviewPage title="Platform activity" example={false} connected>
      <a className="w-fit text-sm text-pw-accent underline" href="/activity">
        All activity
      </a>
      {isLoading && (
        <p role="status" className={secondary}>
          Loading operation…
        </p>
      )}
      {error && (
        <Failure
          title="Could not read the operation"
          error={{ error: "activity_read_failed", detail: error.message }}
        />
      )}
      {data && (
        <section aria-label="Operation status" className={`${pane} p-4`}>
          <h2 className="break-words font-semibold">{typeLabel(data.workflow_type)}</h2>
          <p className={`mt-1 break-all font-mono ${secondary}`}>{data.workflow_id}</p>
          <p role="status" className="mt-2 text-sm">
            {typeLabel(data.status) || "Status unavailable"}
          </p>
          {data.error && <Failure title="Operation failed" error={{ error: "activity_failed", detail: data.error }} />}
          <dl className={`mt-3 grid gap-2 ${secondary} sm:grid-cols-2`}>
            <div>
              <dt>Started</dt>
              <dd>{displayDate(data.started_at)}</dd>
            </div>
            {data.closed_at && (
              <div>
                <dt>Closed</dt>
                <dd>{displayDate(data.closed_at)}</dd>
              </div>
            )}
          </dl>
          {!!data.pending_activities?.length && (
            <section className="mt-4 border-t pt-3" aria-label="Pending steps">
              <h3 className="font-medium">Pending steps</h3>
              <ul className="mt-2 space-y-2">
                {data.pending_activities.map((step, index) => (
                  <li className={`break-words ${secondary}`} key={step.activity_type + index}>
                    {typeLabel(step.activity_type)} · Attempt {step.attempt}
                    {step.last_failure && <p className="text-pw-danger">{step.last_failure}</p>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <Details value={data} />
        </section>
      )}
    </PreviewPage>
  );
}
