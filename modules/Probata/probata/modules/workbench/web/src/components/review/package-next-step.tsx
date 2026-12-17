/** The next step for one package: one sentence and one button. Shown on its own page (`/package/<id>`) and, with `inline`,
 * on each package row of a cell on Sources, so the row says where the package is without a second screen.
 * Inputs: the package ID; `containerId` and `inline` from a row. With `inline` the run address is kept in the row, not the
 * URL, and no page title is drawn. Effects: reads, plus the one action on screen. Moved from app/package/page.tsx 2026-11-24.
 */
import { useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleAlert, LoaderCircle } from "lucide-react";
import { workspaceLink } from "@/app/unit-workspace/workspace-chrome";
import { containerLabel, useStudioContainerView } from "@/app/unit-workspace/container-data";
import { MetadataDecision } from "@/components/review/metadata-decision";
import { CandidateDecision } from "@/components/review/candidate-decision";
import { ChunkCheck } from "@/components/review/chunk-check";
import { useContainerPaths } from "@/components/review/use-container-paths";
import { memberActivity, readableTime } from "@/components/review/review-time";
import { SmsFirstPage, SmsLine, usePackageSmsSummaries } from "@/components/sbv/sms-summary";
import {
  memberReaderParams,
  newRequestKey,
  readLatestPackageRun,
  readPackageProcess,
  runIsOpen,
  startPackageProcess,
} from "@/lib/intake-client";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { detectSMSMetadataAgain, isSMSMetadataRefresh, readPendingReviews } from "@/lib/review-client";
import { AppLink, useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { proposalApi, type StudioProposal } from "@/lib/studio-membership-client";
import { chatReaderHref } from "@/lib/ai-chat-reader";
import { nativeSearchTargets } from "@/lib/search-read-target";
import { activityFailure, placementApi, preparePlacedWorkspace, type PlacementStatus } from "@/lib/studio-placement-client";
import { NO_EDITS, PROPOSALS_KEY, approvalBody, proposalHref, proposalSummary } from "@/lib/studio-proposals";
import "@/app/package/package.css";

function mentions(proposal: StudioProposal, packageId: string): boolean {
  return JSON.stringify(proposal.request ?? {}).includes(packageId);
}

function Failed({ what, children }: { what: string; children?: ReactNode }) {
  return (
    <div className="pk-next pk-next--failed" role="alert">
      <p className="pk-sentence">
        <CircleAlert size={18} aria-hidden="true" /> {what}
      </p>
      {children}
    </div>
  );
}

function processingPlacementBlocker(status: PlacementStatus, packageId: string, verifyFiles: boolean): string | null {
  const summary = status.packages.find((row) => row.package_id === packageId);
  if (summary?.recovery_required || status.files.some((file) => file.package_id === packageId && file.recovery_required))
    return "Source recovery required";
  if (!summary || summary.status !== "placed") return "Placement required";
  if (!summary.processing_ready) return "Cell move incomplete";
  if (
    verifyFiles &&
    (status.package_id !== packageId ||
      status.next_cursor ||
      status.files.length !== summary.files ||
      status.files.some(
        (file) =>
          file.package_id !== packageId ||
          !file.placed ||
          !file.verified?.exists ||
          !file.verified.version_matches ||
          !file.verified.size_matches
      ))
  )
    return "Source verification failed";
  return null;
}

export function PackageNextStep({
  packageId,
  containerId: givenContainer,
  inline = false,
}: {
  packageId: string;
  containerId?: string;
  inline?: boolean;
}) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const client = useQueryClient();
  const proposals = useQuery({
    queryKey: [...PROPOSALS_KEY, "all"],
    queryFn: ({ signal }) => proposalApi.all(signal),
    retry: false,
    refetchInterval: 10_000,
  });
  const [rowWorkflow, setRowWorkflow] = useState("");
  const [showSmsPreview, setShowSmsPreview] = useState(false);
  const [workspaceOpen, setWorkspaceOpen] = useState(false);
  const proposal =
    (inline ? undefined : proposals.data?.find((p) => p.proposal_id === params.get("proposal"))) ??
    proposals.data?.filter((p) => mentions(p, packageId)).sort((a, b) => b.proposed_at.localeCompare(a.proposed_at))[0];
  const containerId =
    givenContainer || params.get("container") || (proposal?.target?.startsWith("ctr_") ? proposal.target : "");
  const view = useStudioContainerView(containerId);
  const pkg = view.data?.packages.find((item) => item.unit_id === packageId);
  const cellPlacement = useQuery({
    queryKey: ["studio", "cell-placement", containerId],
    queryFn: ({ signal }) => placementApi.containerStatus(containerId, signal),
    enabled: inline && !!containerId,
    retry: false,
    staleTime: 15_000,
  });
  const placement = useQuery({
    queryKey: ["studio", "package-placement", packageId],
    queryFn: ({ signal }) => placementApi.packageStatus(packageId, signal),
    enabled:
      !inline &&
      !!packageId &&
      (workspaceOpen || (!proposals.isPending && (!proposal || proposal.state === "approved"))),
    retry: false,
  });
  const workspace = useMutation({ mutationFn: preparePlacedWorkspace });
  const placementCheck = inline ? cellPlacement : placement;
  const placementBlocker = placementCheck.data
    ? processingPlacementBlocker(placementCheck.data, packageId, !inline)
    : null;
  const canProcess = placementCheck.isSuccess && !placementCheck.isFetching && placementBlocker === null;
  const placed = placement.data;
  const revision = placed?.membership_revision;
  const planId = placed?.files[0]?.plan_id;
  const completePlacement =
    placed?.package_id === packageId &&
    placed.package_status === "placed" &&
    placed.next_cursor === null &&
    placed.packages.find((row) => row.package_id === packageId)?.files === placed.files.length &&
    typeof revision === "number" &&
    Number.isSafeInteger(revision) &&
    revision > 0 &&
    !!planId &&
    placed.files.every(
      (file) =>
        file.package_id === packageId &&
        file.plan_id === planId &&
        file.placed &&
        file.verified?.exists &&
        file.verified.version_matches &&
        file.verified.size_matches
    );
  const workspaceMatchesPlacement =
    workspace.variables?.packageId === packageId &&
    workspace.variables?.revision === revision &&
    workspace.variables?.planId === planId;
  const pathOf = useContainerPaths([containerId]);
  const pending = useQuery({
    queryKey: ["review", "pending"],
    queryFn: ({ signal }) => readPendingReviews(undefined, signal),
    retry: false,
    refetchInterval: 10_000,
  });
  const runs = (pending.data?.runs ?? []).filter(
    (run) => run.pending?.package_id === packageId && run.pending.workflow_id === run.workflow_id
  );
  const current = runs
    .slice()
    .sort((a, b) => (Date.parse(b.started_at ?? "") || 0) - (Date.parse(a.started_at ?? "") || 0))[0];
  const chosen = (!inline && params.get("workflow")) || rowWorkflow || current?.workflow_id || "";
  const latest = useQuery({
    queryKey: ["intake-package-latest-run", packageId],
    queryFn: ({ signal }) => readLatestPackageRun(packageId, signal),
    enabled: !chosen,
    retry: false,
  });
  const workflowId = chosen || latest.data?.workflow_id || "";
  const pendingRun = runs.find((run) => run.workflow_id === workflowId)?.pending;
  const waiting = pendingRun?.reviews ?? [];
  const metadataWaiting = waiting.filter((review) => review.pause === "P1").length;
  const pause = waiting
    .filter((review) => ["P1", "P2", "P3"].includes(review.pause))
    .sort((a, b) => a.waiting_since.localeCompare(b.waiting_since))[0];
  const run = useQuery({
    queryKey: ["intake-package-process", packageId, workflowId],
    queryFn: ({ signal }) => readPackageProcess(packageId, workflowId, signal),
    enabled: !!workflowId,
    retry: false,
    refetchInterval: (q) => (runIsOpen(q.state.data?.state) ? 5_000 : false),
  });
  const proposalRun = useQuery({
    queryKey: ["studio", "proposal-run", proposal?.proposal_id],
    queryFn: ({ signal }) => placementApi.proposalRun(proposal!.proposal_id, signal),
    enabled: !!proposal && (proposal.state === "approving" || proposal.state === "failed"),
    retry: false,
    refetchInterval: 10_000,
  });
  const packageFormat = pkg?.payload?.identity?.format;
  const packageMembers = pkg?.payload?.members;
  const claudeArchive =
    packageFormat === "claude_conversations_zip" &&
    packageMembers?.length === 1 &&
    /\.zip$/i.test(packageMembers[0].path);
  const runMembers = run.data?.package_id === packageId ? run.data.members : [];
  const aiPackage =
    pkg?.kind === "ai_conversation" || pkg?.kind === "ai_chat" || packageFormat === "chatgpt_native_zip";
  const contextReaders = runMembers.flatMap((member) => {
    const aiSource =
      member.source_type === "ai_conversation" ||
      nativeSearchTargets({ source_kind: member.source_type, source_format: member.detected_format }).native ||
      (aiPackage && runMembers.length === 1);
    const reader = aiSource && memberReaderParams(packageId, member, workflowId);
    if (!reader) return [];
    const query = new URLSearchParams(containerId ? { container: containerId } : {});
    return [{ path: member.path, href: intakeWorkspaceHref(query, { ...reader, view: "context" }, "/workspace") }];
  });
  const summaries = usePackageSmsSummaries(packageId);
  const isMessages = (summaries.data?.length ?? 0) > 0;
  const containerName = view.data ? containerLabel(view.data.container) : "its cell";
  const setWorkflow = (id: string) => {
    if (inline) {
      setRowWorkflow(id);
      return;
    }
    const query = new URLSearchParams(params);
    query.set("workflow", id);
    void navigate.replace(`/package/${encodeURIComponent(packageId)}?${query}`);
  };

  const add = useMutation({
    mutationFn: () => proposalApi.approve(proposal!.proposal_id, approvalBody(proposal!, NO_EDITS)),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: PROPOSALS_KEY });
    },
  });
  /* Every press is a new run; a new run clears this package's older open run itself (engine packageprocess replace.go). */
  const process = useMutation({
    mutationFn: async () => {
      const verified = await placementApi.packageStatus(packageId);
      const blocker = processingPlacementBlocker(verified, packageId, true);
      if (blocker) throw new Error(blocker);
      return startPackageProcess(packageId, newRequestKey());
    },
    onSuccess: (receipt) => setWorkflow(receipt.workflow_id),
  });
  const verifiedSMS = (fileKey: string) =>
    run.data?.package_id === packageId &&
    run.data.members.some(
      (member) =>
        member.file_key === fileKey &&
        member.detected_format === "smsbackuprestore_sms_xml" &&
        member.verify_result === "verified"
    );
  const interruptedRefresh = pendingRun?.restartable?.find(
    (item) => isSMSMetadataRefresh(item) && verifiedSMS(item.file_key)
  );
  const refreshTarget =
    pause?.pause === "P1" && pause.proposal && !pause.proposal.sms?.own_lines && verifiedSMS(pause.file_key)
      ? { fileKey: pause.file_key, revision: pause.revision }
      : interruptedRefresh
        ? { fileKey: interruptedRefresh.file_key }
        : undefined;
  const redetect = useMutation({
    mutationFn: (target: { fileKey: string; revision?: number }) =>
      detectSMSMetadataAgain({ packageId, workflowId, ...target }, newRequestKey()),
    onSettled: () => Promise.all([client.invalidateQueries({ queryKey: ["review", "pending"] }), run.refetch()]),
  });
  const detectAgain = refreshTarget && (
    <div className="space-y-2">
      <button
        type="button"
        className="pw-button"
        disabled={redetect.isPending}
        onClick={() => redetect.mutate(refreshTarget)}
      >
        {redetect.isPending ? "Detecting again…" : "Detect again"}
      </button>
      <p className="text-sm text-pw-text-muted">
        Rebuild the metadata proposal from the verified messages already stored for this backup.
      </p>
      {redetect.isError && (
        <p className="pk-bad" role="alert">
          {redetect.error.message}
        </p>
      )}
    </div>
  );

  const title = pkg ? pathOf(packageId, pkg.group_key) : proposal ? proposalSummary(proposal) : packageId;
  const runState = run.data?.state?.toLowerCase() ?? "";
  const runFailed = run.isError || ["failed", "terminated", "timed_out", "canceled", "cancelled"].includes(runState);
  const proposalFailure = activityFailure(proposalRun.data);
  const readError = proposals.error ?? view.error ?? pending.error ?? latest.error;

  const placementFeedback = placementCheck.isError ? (
    <Failed what={placementCheck.error.message}>
      <button type="button" className="pw-button" onClick={() => void placementCheck.refetch()}>
        Check placement again
      </button>
    </Failed>
  ) : (
    <p className="pk-sentence" role="status">
      {placementCheck.isPending || placementCheck.isFetching ? "Checking placement…" : placementBlocker}
    </p>
  );
  let body: ReactNode;
  if (readError) {
    body = (
      <Failed what={`Couldn't read this package: ${readError.message}`}>
        <button
          type="button"
          className="pw-button"
          onClick={() => {
            void proposals.refetch();
            void view.refetch();
            void pending.refetch();
            if (!chosen) void latest.refetch();
          }}
        >
          Try again
        </button>
      </Failed>
    );
  } else if (
    proposal &&
    (proposal.state === "failed" ||
      proposal.state === "rejected" ||
      (proposal.state === "approving" && proposalFailure))
  ) {
    body = (
      <Failed
        what={
          proposal.state === "rejected"
            ? "Rejected"
            : `Adding it to ${containerName} failed. ${proposalFailure ?? ""}`
        }
      >
        {proposal.state !== "rejected" && (
          <button type="button" className="pw-button pw-primary" disabled={add.isPending} onClick={() => add.mutate()}>
            {add.isPending ? "Adding…" : "Try again"}
          </button>
        )}
        {add.isError && (
          <p className="pk-bad" role="alert">
            {add.error.message}
          </p>
        )}
        <AppLink className="pw-button" href={proposalHref(proposal.proposal_id)}>
          Open the proposal
        </AppLink>
      </Failed>
    );
  } else if (proposal?.state === "pending") {
    body = (
      <div className="pk-next">
        <p className="pk-sentence">Ready to add</p>
        {isMessages && summaries.data!.map((item) => <SmsLine key={item.path} item={item} />)}
        {add.isError && (
          <p className="pk-bad" role="alert">
            {add.error.message}
          </p>
        )}
        <div>
          <button type="button" className="pw-button pw-primary" disabled={add.isPending} onClick={() => add.mutate()}>
            {add.isPending ? "Adding…" : "Add to cell"}
          </button>
        </div>
        {isMessages && (
          <details className="pk-peek" onToggle={(event) => setShowSmsPreview(event.currentTarget.open)}>
            <summary>Preview messages</summary>
            {showSmsPreview && summaries.data!.map((item) => <SmsFirstPage key={item.path} item={item} />)}
          </details>
        )}
      </div>
    );
  } else if (proposal?.state === "approving") {
    const started = proposalRun.data?.pending[0]?.last_started_at;
    body = (
      <div className="pk-next">
        <p className="pk-sentence" title={started ? readableTime(started) : undefined}>
          Placing…
        </p>
      </div>
    );
  } else if (runFailed) {
    body = (
      <Failed what={`Processing stopped. ${run.error?.message ?? run.data?.error ?? ""}`}>
        {canProcess ? (
          <button type="button" className="pw-button" disabled={process.isPending} onClick={() => process.mutate()}>
            {process.isPending ? "Starting…" : "Process it again"}
          </button>
        ) : placementFeedback}
        {process.isError && (
          <p className="pk-bad" role="alert">
            {process.error.message}
          </p>
        )}
      </Failed>
    );
  } else if (pause?.pause === "P2" && pause.plan_ref) {
    body = (
      <div className="pk-next">
        <p className="pk-sentence" title={readableTime(pause.waiting_since)}>Chunk review</p>
        <ChunkCheck
          file={{ packageId, fileKey: pause.file_key, workflowId, planRef: pause.plan_ref, revision: pause.revision }}
        />
      </div>
    );
  } else if (pause?.pause === "P3" && pause.batch_key) {
    body = (
      <div className="pk-next">
        <p className="pk-sentence">Candidate review</p>
        <CandidateDecision
          batchRef={{ workflowId, packageId, fileKey: pause.file_key, batchKey: pause.batch_key }}
          container={containerId}
        />
      </div>
    );
  } else if (pause?.pause === "P1") {
    body = (
      <div className="pk-next pk-review-step">
        <div className="pk-review-heading">
          <p className="pk-sentence" title={readableTime(pause.waiting_since)}>
            Confirm backup details
          </p>
          {metadataWaiting > 1 && <span>{metadataWaiting} files waiting</span>}
        </div>
        {detectAgain && (
          <details>
            <summary>Refresh a stale proposal</summary>
            {detectAgain}
          </details>
        )}
        {containerId && (
          <MetadataDecision
            containerId={containerId}
            expanded
            onlyFile={{ packageId, workflowId, fileKey: pause.file_key }}
            proposalRefreshing={redetect.isPending}
            onReleased={setRowWorkflow}
          />
        )}
      </div>
    );
  } else if (interruptedRefresh) {
    body = (
      <div className="pk-next">
        <p className="pk-sentence">Metadata refresh paused</p>
        {detectAgain}
      </div>
    );
  } else if (workflowId && !run.data && run.isPending) {
    body = (
      <p className="pk-next pk-live-status" role="status">
        Checking workflow status…
      </p>
    );
  } else if (run.data && runIsOpen(run.data.state)) {
    const counts = new Map<string, number>();
    for (const member of run.data.members) {
      const activity = memberActivity(member, true);
      if (!activity.action || waiting.some((review) => review.file_key === member.file_key)) {
        counts.set(activity.label, (counts.get(activity.label) ?? 0) + 1);
      }
    }
    const queued = run.data.pollers === 0;
    body = (
      <div className="pk-next pk-live-status" role="status">
        {queued
          ? "Queued · waiting for a worker"
          : counts.size
            ? [...counts]
                .map(([label, count]) => label + " · " + count + (count === 1 ? " file" : " files"))
                .join(" / ")
            : "Waiting for a workflow update…"}
      </div>
    );
  } else if (run.data) {
    body = (
      <div className="pk-next">
        <p className="pk-sentence">
          {run.data.state === "completed_with_issues" ? "Completed with issues" : "Processing complete"}
        </p>
        {contextReaders.length > 0 ? (
          <div>
            {contextReaders.map(({ path, href }) => (
              <AppLink key={href} className="pw-button" href={href}>
                {contextReaders.length === 1 ? "Open in Context" : `Open ${path} in Context`}
              </AppLink>
            ))}
          </div>
        ) : (
          !aiPackage && (
            <div>
              <AppLink className="pw-button" href={workspaceLink("context", containerId)}>
                Open in Context
              </AppLink>
            </div>
          )
        )}
      </div>
    );
  } else if (pkg || (!inline && placement.isError) || (placed?.package_status && placed.package_status !== "not_adopted")) {
    body = canProcess ? (
      <div className="pk-next">
        {!inline && <p className="pk-sentence">Ready to process</p>}
        {process.isError && (
          <p className="pk-bad" role="alert">
            {process.error.message}
          </p>
        )}
        <div>
          <button
            type="button"
            className="pw-button pw-primary"
            disabled={process.isPending}
            onClick={() => process.mutate()}
          >
            {process.isPending ? "Starting…" : inline ? "Check and process" : "Process"}
          </button>
        </div>
      </div>
    ) : placementFeedback;
  } else {
    body = (
      <div className="pk-next">
        <p className="pk-sentence">
          {proposals.isPending || view.isPending || (!inline && placement.isFetching) ? "Loading…" : "Awaiting proposal"}
        </p>
      </div>
    );
  }
  return (
    <div className="pk-flow" data-package-step={inline ? "row" : "page"}>
      {!inline && (
        <header className="pk-head">
          <h1>{title}</h1>
        </header>
      )}
      {body}
      {claudeArchive && (
        <AppLink
          className="pw-button"
          href={chatReaderHref(packageId, containerId ? new URLSearchParams({ container: containerId }) : undefined)}
        >
          Open Chats
        </AppLink>
      )}
      {!inline && !pause && pkg && (
        <details className="pk-workspace-tools" onToggle={(event) => setWorkspaceOpen(event.currentTarget.open)}>
          <summary className="pk-review-details">Workspace tools</summary>
          {workspaceOpen && (
            <div className="pk-workspace-actions">
              {placement.isPending ? (
                <p className="pk-live-status" role="status">
                  <LoaderCircle size={15} className="animate-spin" aria-hidden="true" />
                  Checking the placed files…
                </p>
              ) : placement.isError ? (
                <p className="pk-bad" role="alert">
                  {placement.error.message}
                </p>
              ) : !completePlacement ? (
                <p role="status">Workspace preparation needs a verified placement.</p>
              ) : workspaceMatchesPlacement && workspace.isSuccess ? (
                <p role="status">Workspace ready</p>
              ) : (
                <button
                  type="button"
                  className="pw-button"
                  disabled={workspace.isPending}
                  onClick={() => workspace.mutate({ packageId, revision, planId })}
                >
                  {workspace.isPending ? "Preparing workspace…" : "Prepare workspace"}
                </button>
              )}
              {workspaceMatchesPlacement && workspace.isError && (
                <p role="alert" className="pk-bad">
                  {workspace.error.message}
                </p>
              )}
            </div>
          )}
        </details>
      )}
    </div>
  );
}
