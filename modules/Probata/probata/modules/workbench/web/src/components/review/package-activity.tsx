// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { PackageProcessMembers } from "@/components/intake/package-process-panel";
import { ReviewStatusChip } from "@/platform-ui/review-controls";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { heldBatchProcessingHref } from "@/lib/review-client";
import { AppLink } from "@/lib/router-compat";
import { usePackageReviews } from "./use-package-reviews";
import { formatReviewWait } from "./review-time";

/** Show actual per-file package progress in the existing Activity card without starting work.
 * Inputs: selected container, workspace params and expanded state. Output: actual known-run stages.
 * Effects: existing membership/pending/progress GETs only. Pick instead of inferring work from retained output counts.
 */
export function PackageActivity({ containerId, params, expanded = false }: { containerId: string; params: URLSearchParams; expanded?: boolean }) {
  const review = usePackageReviews(containerId);
  const error = review.membership.error ?? review.pending.error;
  return <section className="min-w-0 space-y-4" aria-label="Package activity" data-package-activity={expanded ? "expanded" : "compact"}>
    {error && <p role="alert">{error.message}</p>}
    {!error && (review.membership.isPending || review.pending.isPending) && <p role="status">Reading package activity…</p>}
    {review.pending.data?.truncated && <p role="status">Running-run list incomplete.</p>}
    {review.unresolvedRuns.map(run => <p key={run.workflow_id} role="alert">{run.error || "Review workflow identity mismatch"}</p>)}
    {!error && review.membership.isSuccess && review.pending.isSuccess && !review.runs.length && <p role="status">No identified process run.</p>}
    {review.runs.map((reference, index) => {
      const read = review.progress[index];
      const data = read.data;
      const valid = data?.package_id === reference.packageId;
      return <section key={`${reference.packageId}:${reference.workflowId}`} className="min-w-0 space-y-2">
        <div className="flex flex-wrap items-center gap-2"><strong className="break-words text-sm">{reference.packageLabel}</strong>{valid && <ReviewStatusChip label={`Run: ${data!.state} · Temporal: ${data!.temporal_status}`} />}</div>
        {read.isPending && <p role="status">Reading process run…</p>}
        {read.error && <p role="alert">{read.error.message}</p>}
        {data && !valid && <p role="alert">Process run does not match this package.</p>}
        {valid && <>
          {data!.error && <p role="alert">{data!.error}</p>}{data!.reminder_error && <p role="alert">{data!.reminder_error}</p>}
          {data!.brain_stages_enabled === false && <ReviewStatusChip label="Brain stages off" tone="attention" />}
          {!data!.members.length && <p role="status">No files reported.</p>}
          {expanded ? <><code className="block break-all text-xs">{reference.workflowId}</code>
            {data!.members.map(member => {
              if (!member.file_key || !member.batch_key) return null;
              const href = heldBatchProcessingHref({ ...reference, fileKey: member.file_key, batchKey: member.batch_key }, containerId);
              return <p key={member.file_key} className="break-words text-sm"><AppLink className="text-pw-accent underline underline-offset-4" href={href}>
                {member.pause === "P3" ? "Review candidates" : "Open candidate review"} · {member.path}
              </AppLink></p>;
            })}
            <PackageProcessMembers packageId={reference.packageId} members={data!.members} readerHref={selection => intakeWorkspaceHref(params, selection, "/workspace")} workflowId={reference.workflowId} readAt={read.dataUpdatedAt} /></>
            : <ul className="space-y-2">{data!.members.map(member => <li key={`${member.path}:${member.b2_version}`} className="min-w-0 text-sm">
              <p className="break-all">{member.path}</p><p>{member.stage || member.step}{member.pause ? ` · ${member.pause}` : ""}</p>
              {member.waiting_since && <time dateTime={member.waiting_since} title={member.waiting_since}>Waiting {formatReviewWait(member.waiting_since, read.dataUpdatedAt)}</time>}
              {member.error && <p role="alert">{member.error}</p>}{member.stage_error && member.stage_error !== member.error && <p role="alert">{member.stage_error}</p>}
              {member.context_products_error && <p role="alert">Created works: {member.context_products_error}</p>}
            </li>)}</ul>}
        </>}
      </section>;
    })}
  </section>;
}
