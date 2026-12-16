// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (actual E1 per-file stages).
// Its styles were loaded by the retired Source Package browser until 2026-11-25; it loads them itself now.
import "./intake.css";
import { useEffect, useMemo, useRef } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/donors/dremio/dremio-ui";
import { cx } from "@/donors/dremio/dremio-util";
import { AppLink } from "@/lib/router-compat";
import {
  memberReaderParams,
  newRequestKey,
  noWorkerWarning,
  readPackageProcess,
  recordCountText,
  runIsOpen,
  startPackageProcess,
  type PackageProcessMember,
  type PackageProcessStatus,
} from "@/lib/intake-client";
import { middleTruncate, shortId } from "@/lib/intake-selection";
import { usePolledRun, useThrottled } from "./use-polled-run";
import { RouteChip, ShortId } from "./intake-status";
import { S } from "./intake-strings";
import { formatReviewWait } from "@/components/review/review-time";

/** True once a member needs no further work: verified, failed, or routed nowhere. */
function memberIsTerminal(member: PackageProcessMember): boolean {
  if (member.stage) return ["committed", "ended_at_parse", "failed", "cancelled"].includes(member.stage);
  return (
    member.step === "verified" ||
    member.step === "failed" ||
    !!member.error ||
    member.route === "needs_parser" ||
    member.route === "deferred_embedded_material"
  );
}

/** Distinguish a review/Brain hold from active file work.
 * Input: actual member state. Output: true only for a reported pause/held stage; effects: none.
 * Pick for working markers and no-reader result labels, independently from terminal disposition.
 */
function memberIsWaiting(member: PackageProcessMember): boolean {
  return !!member.pause || !!member.stage?.startsWith("awaiting_") || member.stage === "held_brain_stages_off";
}

/** Order failed members first so errors are not buried (spec section 3F). */
function failedFirst(members: PackageProcessMember[]): PackageProcessMember[] {
  return members
    .slice()
    .sort(
      (a, b) =>
        Number(!!(b.error || b.stage_error || b.context_products_error)) -
        Number(!!(a.error || a.stage_error || a.context_products_error))
    );
}

/** Members table for one process run: detected format, route, step, records and result per member.
 * Inputs: the members, the package id and a way to build reader links. Output: a table; failed rows sort first with wrapped, selectable error text; verified rows link into the reader;
 * the row being worked has a 2 px primary bar. Effects: none (links navigate). Choose it inside `PackageProcessPanel`; it has no format control.
 */
export function PackageProcessMembers({
  packageId,
  members,
  readerHref,
  workflowId,
  readAt = 0,
}: {
  packageId: string;
  members: PackageProcessMember[];
  readerHref: (params: Record<string, string>) => string;
  workflowId?: string;
  readAt?: number;
}) {
  const rows = useMemo(() => failedFirst(members), [members]);
  return (
    <div className="process-members-wrap">
      <table className="process-members" aria-label="Package members">
        <thead>
          <tr>
            <th scope="col">Member</th>
            <th scope="col">Stage / step</th>
            <th scope="col">Result</th>
            <th scope="col">Detected format</th>
            <th scope="col">Route</th>
            <th scope="col">Records</th>
            <th scope="col">File version</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((member) => {
            const reader = memberReaderParams(packageId, member, workflowId);
            return (
              <tr
                key={`${member.path}/${member.b2_version}`}
                className={cx(
                  !memberIsTerminal(member) && !memberIsWaiting(member) && "process-members__working",
                  (member.error || member.stage_error) && "process-members__failed"
                )}
              >
                <td className="process-members__path" title={member.path}>
                  {middleTruncate("", member.path).replace(/^\//, "")}
                </td>
                <td>
                  <span>{member.stage || member.step}</span>
                  {(member.pause || member.revision !== undefined) && (
                    <div>
                      {member.pause}
                      {member.revision !== undefined ? ` · revision ${member.revision}` : ""}
                    </div>
                  )}
                  {member.waiting_since && (
                    <time dateTime={member.waiting_since} title={member.waiting_since}>
                      Waiting {formatReviewWait(member.waiting_since, readAt)}
                    </time>
                  )}
                </td>
                <td className="process-members__result">
                  {member.error && (
                    <span role="alert" className="process-members__error">
                      {member.error}
                    </span>
                  )}
                  {member.stage_error && member.stage_error !== member.error && (
                    <span role="alert" className="process-members__error">
                      {member.stage_error}
                    </span>
                  )}
                  {!!member.decisions?.length && (
                    <details>
                      <summary>Decisions ({member.decisions.length})</summary>
                      <ul>
                        {member.decisions.map((id) => (
                          <li key={id} className="break-all">
                            {id}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                  {member.context_products_error && (
                    <span role="alert" className="process-members__error">
                      Created works: {member.context_products_error}. Retained context remains readable.
                    </span>
                  )}
                  {member.context_products && (
                    <span>
                      {member.context_products.publication_ids.length} context windows ·{" "}
                      {member.context_products.counts.draft_revision || 0} work revisions
                    </span>
                  )}
                  {reader ? (
                    <AppLink className="intake-link" href={readerHref(reader)}>
                      {S.openInReader}
                    </AppLink>
                  ) : member.error ? null : memberIsTerminal(member) ? (
                    "—"
                  ) : memberIsWaiting(member) ? (
                    member.stage === "held_brain_stages_off" ? (
                      "Held"
                    ) : (
                      `Waiting${member.pause ? ` · ${member.pause}` : ""}`
                    )
                  ) : (
                    "In progress"
                  )}
                </td>
                <td>{member.detected_format || "—"}</td>
                <td>
                  <RouteChip route={member.route} detectedFormat={member.detected_format} />
                </td>
                <td className={cx(recordCountText(member).mismatch && "process-members__mismatch")}>
                  {recordCountText(member).text}
                  {recordCountText(member).mismatch && (
                    <span className="sr-only"> (count differs from the source&apos;s declared count)</span>
                  )}
                </td>
                <td>
                  <ShortId id={member.b2_version} label="File version" />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Start and follow processing of one package.
 * Inputs: the package id, the stored workflow id (the panel resumes it and posts nothing), `onWorkflow` to store a new id, `readerHref` and a `readOnly` flag for the Activity card.
 * Output: a Process / Process again button, a state header ("Not processed", "Processing…", "Completed · n records", "Completed · e members failed", or an alert for a failed run
 * with the workflow id) and the members table. Effects: POST `/packages/{id}/process` with one `request_key` that every retry and double click reuses; then polls the run
 * (1 s for 10 s, then 3 s, paused in a hidden tab, stopped on a closed state). There is no format picker: the orchestrator picks parsers. Choose it on a package page and in the Activity card.
 */
export function PackageProcessPanel({
  packageId,
  memberCount,
  workflowId,
  onWorkflow,
  readerHref,
  readOnly = false,
}: {
  packageId: string;
  memberCount?: number;
  workflowId?: string;
  onWorkflow: (workflowId: string) => void;
  readerHref: (params: Record<string, string>) => string;
  readOnly?: boolean;
}) {
  const queryClient = useQueryClient();
  const requestKey = useRef<string | null>(null);
  const run = usePolledRun<PackageProcessStatus>({
    queryKey: ["intake-package-process", packageId, workflowId],
    enabled: !!workflowId,
    queryFn: (signal) => readPackageProcess(packageId, workflowId as string, signal),
    isOpen: (data) => !data || runIsOpen(data.state),
  });
  const start = useMutation({
    mutationFn: () => {
      requestKey.current ??= newRequestKey();
      return startPackageProcess(packageId, requestKey.current);
    },
    onSuccess: (receipt) => {
      requestKey.current = null;
      onWorkflow(receipt.workflow_id);
      void queryClient.invalidateQueries({ queryKey: ["intake-package-process", packageId] });
    },
  });
  const status = run.data;
  useEffect(() => {
    if (!status || runIsOpen(status.state)) return;
    const containers = new Set(
      status.members.flatMap((member) => (member.context_products ? [member.context_products.container_id] : []))
    );
    for (const container of containers)
      void queryClient.invalidateQueries({ queryKey: ["intermediate", "container-context", container] });
  }, [status, queryClient]);
  const members = status?.members ?? [];
  const open = !!workflowId && (!status ? !run.error : runIsOpen(status.state));
  const done = members.filter(memberIsTerminal).length;
  const failed = members.filter((member) => member.error || member.stage_error || member.context_products_error).length;
  const held = members.filter((member) => member.stage === "held_brain_stages_off").length;
  const records = members.reduce((sum, member) => sum + (member.record_count ?? 0), 0);
  const failedRun =
    !!status && ["failed", "terminated", "timed_out", "canceled", "cancelled"].includes(status.state.toLowerCase());
  const announce = useThrottled(status ? `${status.state}: ${done} of ${members.length} members finished` : "", 3000);
  const readError = run.error instanceof Error ? run.error.message : "";
  const startError = start.error instanceof Error ? start.error.message : "";

  const header = !workflowId
    ? S.processNever
    : !status
      ? "Reading the process run…"
      : open
        ? `${S.processing} ${done} / ${members.length} members · Temporal ${status.temporal_status}`
        : failedRun
          ? `Failed · Temporal ${status.temporal_status}${held ? ` · ${held} files held` : ""}`
          : held > 0
            ? `Held · ${held} file${held === 1 ? "" : "s"} · Brain stages off${failed ? ` · ${failed} with issues` : ""}`
            : failed > 0
              ? `Completed · ${failed.toLocaleString("en-US")} member${failed === 1 ? "" : "s"} with issues`
              : `Completed · ${records.toLocaleString("en-US")} records`;

  return (
    <section className="process-panel" aria-label="Package processing">
      <div className="process-panel__head">
        {!readOnly && (
          <button
            type="button"
            className={cx("intake-btn", workflowId && !open ? "intake-btn--secondary" : "intake-btn--primary")}
            disabled={start.isPending || open}
            onClick={() => start.mutate()}
          >
            {start.isPending ? (
              <>
                <Icon name="interface/spinner" size={16} className="intake-spin" /> Starting…
              </>
            ) : open ? (
              S.processing
            ) : workflowId ? (
              S.processAgain
            ) : (
              S.process
            )}
          </button>
        )}
        <span className="process-panel__state" role="status">
          {header}
        </span>
        {workflowId && (
          <span className="process-panel__wf">
            workflow <ShortId id={workflowId} label="workflow id" />
          </span>
        )}
      </div>
      <span className="sr-only" aria-live="polite">
        {announce}
      </span>
      {startError && (
        <div role="alert" className="intake-alert">
          {`Couldn't start processing package ${shortId(packageId)}: ${startError}`}
          <button type="button" className="intake-btn intake-btn--secondary" onClick={() => start.mutate()}>
            {S.retry}
          </button>
        </div>
      )}
      {readError && (
        <div role="alert" className="intake-alert">
          {`Couldn't read process run ${shortId(workflowId)}: ${readError}`}
          <button type="button" className="intake-btn intake-btn--secondary" onClick={() => void run.refetch()}>
            {S.retry}
          </button>
        </div>
      )}
      {noWorkerWarning(open, status?.pollers) && (
        <div role="alert" className="intake-alert">
          {noWorkerWarning(open, status?.pollers)}
        </div>
      )}
      {status?.reminder_error && (
        <div role="alert" className="intake-alert">
          {status.reminder_error}
        </div>
      )}
      {failedRun && !readError && (
        <div
          role="alert"
          className="intake-alert"
        >{`Processing failed. Workflow ${workflowId} ended as ${status?.state}.${status?.error ? ` ${status.error}` : ""}`}</div>
      )}
      {members.length > 0 ? (
        <PackageProcessMembers
          packageId={packageId}
          members={members}
          readerHref={readerHref}
          workflowId={workflowId}
          readAt={run.dataUpdatedAt}
        />
      ) : (
        <p className="process-panel__empty">
          {workflowId
            ? "No members reported yet."
            : memberCount !== undefined
              ? `${memberCount.toLocaleString("en-US")} member${memberCount === 1 ? "" : "s"}. Each member's format and route appear when processing starts.`
              : "Each member's format and route appear when processing starts."}
        </p>
      )}
    </section>
  );
}
