// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import { packageHref } from "@/app/package/package-links";
import { PackageProcessMembers } from "@/components/intake/package-process-panel";
import { ReviewStatusChip } from "@/platform-ui/review-controls";
import { noWorkerWarning, runIsOpen, type PackageProcessMember, type PackageProcessStatus } from "@/lib/intake-client";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { heldBatchProcessingHref } from "@/lib/review-client";
import { AppLink } from "@/lib/router-compat";
import { usePackageReviews } from "./use-package-reviews";
import { fileName, formatReviewWait, plainStage } from "./review-time";

const stageLabels: Record<string, string> = {
  parsing: "Reading the file",
  verifying: "Verifying the file",
  verified: "File verified",
  proposing_metadata: "Preparing metadata",
  awaiting_metadata: "Review metadata",
  chunking: "Preparing sections",
  awaiting_chunks: "Review sections",
  brain_documents: "Preparing documents",
  extracting_held: "Finding candidates",
  awaiting_candidates: "Review candidates",
  awaiting_commit: "Review before saving",
  awaiting_analysis_publish: "Review before publishing",
  committing: "Saving reviewed results",
  publishing: "Publishing results",
  held_brain_stages_off: "Processing paused",
  ended_at_parse: "Reading complete",
  committed: "Saved",
  failed: "Processing failed",
  cancelled: "Processing cancelled",
  rejected: "Review declined",
};

function memberActivity(member: PackageProcessMember, open: boolean) {
  if (member.error || member.stage_error) return { label: "Processing failed", action: false };
  const stage = member.stage || member.step;
  const action = open && (!!member.pause || stage.startsWith("awaiting_"));
  const label =
    action &&
    (member.pause === "P1" || stage === "awaiting_metadata") &&
    member.detected_format === "smsbackuprestore_sms_xml"
      ? "Confirm device holder and source party"
      : (stageLabels[stage] ?? (action ? "Review required" : plainStage(stage) || "Status unavailable"));
  return { label, action };
}

function runLabel(run: PackageProcessStatus) {
  const open = runIsOpen(run.state);
  if (open && run.members.some((member) => memberActivity(member, open).action)) return "Waiting for you";
  if (open) return run.members.length ? "In progress" : "Queued";
  if (run.state === "completed_with_issues") return "Completed with issues";
  if (["canceled", "cancelled"].includes(run.state)) return "Cancelled";
  if (["failed", "timed_out", "terminated"].includes(run.state)) return "Stopped";
  return plainStage(run.state) || "Status unavailable";
}

/** Show actual per-file package progress in the existing Activity card without starting work.
 * Inputs: selected cell, workspace params and expanded state. Output: actual known-run stages.
 * Effects: existing membership/pending/progress GETs only. Pick instead of inferring work from retained output counts.
 */
export function PackageActivity({
  containerId,
  params,
  expanded = false,
}: {
  containerId: string;
  params: URLSearchParams;
  expanded?: boolean;
}) {
  const review = usePackageReviews(containerId);
  const error = review.membership.error ?? review.pending.error;
  return (
    <section
      className="min-w-0 space-y-4"
      aria-label="Package activity"
      data-package-activity={expanded ? "expanded" : "compact"}
    >
      {error && <p role="alert">{error.message}</p>}
      {!error && (review.membership.isPending || review.pending.isPending) && (
        <p role="status">Reading package activity…</p>
      )}
      {review.pending.data?.truncated && <p role="status">Running-run list incomplete.</p>}
      {review.unresolvedRuns.map((run) => (
        <p key={run.workflow_id} role="alert">
          {run.error || "Review workflow identity mismatch"}
        </p>
      ))}
      {!error && review.membership.isSuccess && review.pending.isSuccess && !review.runs.length && (
        <p role="status">No identified process run.</p>
      )}
      {review.runs.map((reference, index) => {
        const read = review.progress[index];
        const data = read.data;
        const valid = data?.package_id === reference.packageId;
        const state = valid ? runLabel(data) : undefined;
        const noWorker =
          valid && state !== "Waiting for you" ? noWorkerWarning(runIsOpen(data.state), data.pollers) : null;
        return (
          <section key={`${reference.packageId}:${reference.workflowId}`} className="min-w-0 space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <strong className="break-words text-sm">{reference.packageLabel}</strong>
              {state && <ReviewStatusChip label={state} />}
            </div>
            {read.isPending && <p role="status">Reading process run…</p>}
            {read.error && <p role="alert">{read.error.message}</p>}
            {data && !valid && <p role="alert">Process run does not match this package.</p>}
            {valid && (
              <>
                {data!.error && <p role="alert">{data!.error}</p>}
                {data!.reminder_error && <p role="alert">{data!.reminder_error}</p>}
                {expanded && data!.brain_stages_enabled === false && (
                  <ReviewStatusChip label="Brain stages off" tone="attention" />
                )}
                {noWorker && <p role="status">{noWorker}</p>}
                {!data!.members.length && <p role="status">No files reported.</p>}
                {expanded ? (
                  <>
                    <details className="text-xs text-pw-text-muted">
                      <summary>Run details</summary>
                      <code className="block break-all">{reference.workflowId}</code>
                      <p>
                        {data!.state} · Temporal {data!.temporal_status}
                      </p>
                    </details>
                    {data!.members.map((member) => {
                      if (!member.file_key || !member.batch_key) return null;
                      const href = heldBatchProcessingHref(
                        { ...reference, fileKey: member.file_key, batchKey: member.batch_key },
                        containerId
                      );
                      return (
                        <p key={member.file_key} className="break-words text-sm">
                          <AppLink className="text-pw-accent underline underline-offset-4" href={href}>
                            {member.pause === "P3" ? "Review candidates" : "Open candidate review"} · {member.path}
                          </AppLink>
                        </p>
                      );
                    })}
                    <PackageProcessMembers
                      packageId={reference.packageId}
                      members={data!.members}
                      readerHref={(selection) => intakeWorkspaceHref(params, selection, "/workspace")}
                      workflowId={reference.workflowId}
                      readAt={read.dataUpdatedAt}
                    />
                  </>
                ) : (
                  <ul className="space-y-3">
                    {data!.members.map((member) => {
                      const activity = memberActivity(member, runIsOpen(data!.state));
                      const verifiedCount =
                        member.step === "verified" || member.verify_result === "verified"
                          ? (member.record_count ?? member.native_count)
                          : undefined;
                      const href =
                        member.pause === "P3" && member.file_key && member.batch_key
                          ? heldBatchProcessingHref(
                              { ...reference, fileKey: member.file_key, batchKey: member.batch_key },
                              containerId
                            )
                          : packageHref(reference.packageId, {
                              container: containerId,
                              workflow: reference.workflowId,
                              step: member.pause === "P3" ? "review" : "process",
                            });
                      return (
                        <li key={`${member.path}:${member.b2_version}`} className="min-w-0 space-y-1 text-sm">
                          <p className="font-medium">{activity.label}</p>
                          <p className="break-words text-pw-text-muted" title={member.path}>
                            {fileName(member.path)}
                          </p>
                          {verifiedCount !== undefined && <p>{verifiedCount.toLocaleString()} records verified</p>}
                          {activity.action && member.waiting_since && (
                            <p>
                              Waiting{" "}
                              <time dateTime={member.waiting_since} title={member.waiting_since}>
                                {formatReviewWait(member.waiting_since, read.dataUpdatedAt)}
                              </time>
                            </p>
                          )}
                          {activity.action && (
                            <AppLink className="text-pw-accent underline underline-offset-4" href={href}>
                              Open review
                            </AppLink>
                          )}
                          {member.error && <p role="alert">{member.error}</p>}
                          {member.stage_error && member.stage_error !== member.error && (
                            <p role="alert">{member.stage_error}</p>
                          )}
                          {member.context_products_error && (
                            <p role="alert">Created works: {member.context_products_error}</p>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </>
            )}
          </section>
        );
      })}
    </section>
  );
}
