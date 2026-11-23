/** One package, one path: the step flow Matt approved on 2026-11-23 at 08:38 EST ("Go with this").
 * Route: `/package/<package id>` with optional `container`, `proposal`, `workflow` and `step` in the query string.
 * His complaints it answers (07:21–08:38 EST): no status, no clear next step, "bounces around everywhere", failures hidden.
 * Every step shows the same frame: a step bar, one status line (failures in red, with the reason), the step's own screen,
 * and a fixed Back / Next bar. Step screens reuse the existing review, proposal, file and processing components.
 * Inputs: Studio proposals and container view, the review API's pending list, and the package process run.
 * Effects: reads only, except the actions inside the reused step screens (approve, process, review decisions).
 * Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, CircleAlert, X } from "lucide-react";
import { WorkspaceFrame, workspaceLink } from "@/app/unit-workspace/workspace-chrome";
import { containerLabel, useStudioContainerView } from "@/app/unit-workspace/container-data";
import { ProposalDetail } from "@/app/proposals/proposal-detail";
import { PackageProcessPanel } from "@/components/intake/package-process-panel";
import { MetadataDecision } from "@/components/review/metadata-decision";
import { ChunkDecision } from "@/components/review/chunk-decision";
import { CandidateDecision } from "@/components/review/candidate-decision";
import { ClearRun } from "@/components/review/clear-run";
import { AnalysisTimelineModule } from "@/app/unit-workspace/analysis-timeline";
import { formatReviewWait } from "@/components/review/review-time";
import { packageSource, StudioFileViewer } from "@/components/studio/package-view";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { readPackageProcess, runIsOpen, type PackageProcessStatus } from "@/lib/intake-client";
import { readPendingReviews, type PendingReview } from "@/lib/review-client";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { proposalApi, type StudioProposal } from "@/lib/studio-membership-client";
import { activityFailure, placementApi, type PlacementFile, type PlacementStatus } from "@/lib/studio-placement-client";
import { PROPOSALS_KEY, proposalSummary } from "@/lib/studio-proposals";
import { STEPS, type StepId } from "./package-links";
import { SmsFirstPage, SmsSummaryCard, usePackageSmsSummaries } from "@/components/sbv/sms-summary";
import "./package.css";

export type StepState = "done" | "current" | "failed" | "todo";
export interface StepStatus { state: StepState; line: string; error?: string }

function packageIdFromPath(path: string): string {
  const match = /^\/package\/([^/?#]+)/.exec(path);
  return match ? decodeURIComponent(match[1]) : "";
}

/** Whether a proposal concerns this package: its blocks or request name the package id. */
function mentions(proposal: StudioProposal, packageId: string): boolean {
  return JSON.stringify(proposal.request ?? {}).includes(packageId);
}

interface Facts {
  proposal?: StudioProposal; proposalsRead: boolean; proposalFailure?: string | null;
  placement?: PlacementStatus; placementError?: string;
  inContainer: boolean | null; containerName: string;
  run?: PackageProcessStatus; runError?: string; workflowId: string;
  pause?: PendingReview; readAt: number;
}

/** Work out every step's state from what the stores say now; nothing is assumed done without a record. */
export function stepStates(f: Facts): Record<StepId, StepStatus> {
  const decided = f.proposal && f.proposal.state !== "pending";
  const approve: StepStatus = !f.proposal
    ? f.inContainer ? { state: "done", line: "Approved earlier: the package is already in its container." } : { state: "todo", line: f.proposalsRead ? "No proposal names this package." : "Reading proposals…" }
    : f.proposal.state === "pending" ? { state: "current", line: "Waiting for your approval." }
    : f.proposal.state === "approving" ? f.proposalFailure ? { state: "failed", line: "Approved, but carrying it out is failing.", error: f.proposalFailure } : { state: "current", line: "Approved. Being carried out now." }
    : f.proposal.state === "approved" ? { state: "done", line: "Approved." }
    : f.proposal.state === "rejected" ? { state: "failed", line: "You rejected this proposal.", error: "Rejected" }
    : { state: "failed", line: "Approval was recorded, but carrying it out failed.", error: f.proposalFailure || "The proposal failed. Open it below to see what was tried." };
  /* Where the files are comes from the placement record, re-checked in B2 (verify=head); Matt 2026-11-23 08:42:
   * one read proves both moved and registered. A move deletes the old copy (Matt: "ITS A MOVE"), so a kept source is unfinished. */
  const files = f.placement?.files ?? [];
  const okFile = (file: PlacementFile) => file.placed && (!file.verified || (file.verified.exists && file.verified.version_matches && file.verified.size_matches));
  const checked = files.length > 0 && files.every(okFile);
  const missing = files.filter(file => file.placed && !okFile(file)).length;
  const kept = files.filter(file => file.source_retained).length;
  const home = f.placement?.home?.folder || f.containerName;
  const place: StepStatus = f.placementError ? { state: "failed", line: "Couldn't check where the files are.", error: f.placementError }
    : missing ? { state: "failed", line: `${missing} of ${files.length} files aren't where the record says.`, error: "The B2 check didn't match the record." }
    : f.placement?.package_status === "placed" && checked ? kept
      ? { state: "current", line: `Copied to ${home} and checked in B2. The old copy of ${kept === 1 ? "1 file" : `${kept} files`} is still in archive/, so the move isn't finished.` }
      : { state: "done", line: `Moved to ${home} and checked in B2.` }
    : f.placement?.package_status === "partial" ? { state: "current", line: `${files.filter(file => file.placed).length} of ${files.length} files moved so far.` }
    : f.inContainer ? { state: "current", line: `In ${f.containerName}, but its files haven't moved yet.` }
    : f.proposal?.state === "failed" || (f.proposal?.state === "approving" && f.proposalFailure) ? { state: "failed", line: "Not added to the container.", error: f.proposalFailure || "Adding the package failed." }
    : decided && f.proposal?.state !== "rejected" ? { state: "current", line: "Being added to the container..." }
    : { state: "todo", line: "Happens after you approve." };
  const runState = f.run?.state?.toLowerCase() ?? "";
  const runFailed = !!f.runError || ["failed", "terminated", "timed_out", "canceled", "cancelled"].includes(runState);
  const runFinished = !!f.run && !runIsOpen(f.run.state) && !runFailed;
  const process: StepStatus = runFailed ? { state: "failed", line: "Processing stopped.", error: f.runError || f.run?.error || `Run ${runState}.` }
    : f.run && runIsOpen(f.run.state) && !f.pause ? { state: "current", line: "Processing now." }
    : f.run ? { state: "done", line: "Processed." }
    : f.inContainer ? { state: "current", line: "Not started. Press Process below." } : { state: "todo", line: "Happens after the package is in its container." };
  const wait = f.pause ? ` Waiting ${formatReviewWait(f.pause.waiting_since, f.readAt)}.` : "";
  const runDone = runFinished;
  const details: StepStatus = f.pause?.pause === "P1" ? { state: "current", line: "Check the file details and approve them." + wait }
    : runFinished || f.pause ? { state: "done", line: "Details approved." } : { state: "todo", line: "Comes after processing starts." };
  /* Process holds approving, moving into place, running and confirming file details. It shows the first of them that
   * needs Matt or has failed. A move that hasn't happened yet doesn't hold processing up; a failed one does. */
  const parts: Array<[string, StepStatus]> = [["Approve", approve], ["Move into place", place.state === "failed" ? place : { ...place, state: place.state === "todo" ? "todo" : "done" }],
    ["Run", process], ["File details", details]];
  const open = parts.find(([, part]) => part.state === "failed") ?? parts.find(([, part]) => part.state === "current");
  const processStep: StepStatus = open ? { ...open[1], line: `${open[0]}: ${open[1].line}` }
    : runDone || f.pause ? { state: "done", line: "Processed." } : { state: "todo", line: "Starts once the package is approved." };
  const chunks: StepStatus = f.pause?.pause === "P2" ? { state: "current", line: "Read how the chats were split, then approve." + wait }
    : runDone || f.pause?.pause === "P3" ? { state: "done", line: "Chunks approved." } : { state: "todo", line: "Comes after processing." };
  const learned: StepStatus = f.pause?.pause === "P3" ? { state: "current", line: "Keep, fix or reject what the Brain pulled out of the chats." + wait }
    : runDone ? { state: "done", line: "Reviewed." } : { state: "todo", line: "Comes after the chunks are approved." };
  const results: StepStatus = runDone ? { state: "current", line: "Read what the Brain found, each item opening at its source words." }
    : { state: "todo", line: "Fills in once the Brain has finished." };
  const lookDone = approve.state === "done" || place.state !== "todo";
  return { look: { state: lookDone ? "done" : "current", line: "See what's in the package before you approve it." }, process: processStep, chunks, learned, results };
}

export default function PackagePage() {
  const packageId = packageIdFromPath(useCurrentPath());
  return <WorkspaceFrame current="package" crumbs={<span aria-current="page" title={packageId}>Package</span>}>
    <PackageFlow packageId={packageId} />
  </WorkspaceFrame>;
}

function PackageFlow({ packageId }: { packageId: string }) {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const proposals = useQuery({ queryKey: [...PROPOSALS_KEY, "all"], queryFn: ({ signal }) => proposalApi.all(signal), retry: false, refetchInterval: 10_000 });
  const proposal = proposals.data?.find(p => p.proposal_id === params.get("proposal"))
    ?? proposals.data?.filter(p => mentions(p, packageId)).sort((a, b) => b.proposed_at.localeCompare(a.proposed_at))[0];
  const containerId = params.get("container") || (proposal?.target?.startsWith("ctr_") ? proposal.target : "");
  const view = useStudioContainerView(containerId);
  const pending = useQuery({ queryKey: ["review", "pending"], queryFn: ({ signal }) => readPendingReviews(undefined, signal), retry: false, refetchInterval: 10_000 });
  const waitingRuns = (pending.data?.runs ?? []).filter(run => run.pending?.package_id === packageId && run.pending.workflow_id === run.workflow_id);
  const latestWait = waitingRuns.flatMap(run => run.pending!.reviews.map(review => ({ run, review })))
    .sort((a, b) => b.review.waiting_since.localeCompare(a.review.waiting_since))[0];
  const workflowId = params.get("workflow") || latestWait?.run.workflow_id || "";
  const pause = waitingRuns.find(run => run.workflow_id === workflowId)?.pending?.reviews
    .slice().sort((a, b) => a.waiting_since.localeCompare(b.waiting_since))[0];
  const run = useQuery({ queryKey: ["intake-package-process", packageId, workflowId], queryFn: ({ signal }) => readPackageProcess(packageId, workflowId, signal),
    enabled: !!workflowId, retry: false, refetchInterval: q => runIsOpen(q.state.data?.state) ? 5_000 : false });
  const pkg = view.data?.packages.find(item => item.unit_id === packageId);
  const proposalRun = useQuery({ queryKey: ["studio", "proposal-run", proposal?.proposal_id], queryFn: ({ signal }) => placementApi.proposalRun(proposal!.proposal_id, signal),
    enabled: !!proposal && (proposal.state === "approving" || proposal.state === "failed"), retry: false, refetchInterval: 10_000 });
  const placement = useQuery({ queryKey: ["studio", "placement-status", packageId], queryFn: ({ signal }) => placementApi.packageStatus(packageId, signal),
    enabled: !!packageId, retry: false, refetchInterval: 30_000 });
  const facts: Facts = {
    proposal, proposalsRead: proposals.isSuccess,
    proposalFailure: proposalRun.isError ? `Couldn't read the approval run: ${proposalRun.error.message}` : activityFailure(proposalRun.data),
    placement: placement.data, placementError: placement.isError ? placement.error.message : undefined,
    inContainer: containerId ? (view.data ? !!pkg : null) : false,
    containerName: view.data ? containerLabel(view.data.container) : "its container",
    run: run.data, runError: run.isError ? run.error.message : undefined, workflowId,
    pause, readAt: Math.max(pending.dataUpdatedAt, proposals.dataUpdatedAt),
  };
  const states = stepStates(facts);
  const firstOpen = STEPS.find(step => states[step.id].state === "failed" || states[step.id].state === "current")?.id ?? "results";
  const requested = params.get("step") as StepId | null;
  const stepId: StepId = requested && STEPS.some(step => step.id === requested) ? requested : firstOpen;
  const index = STEPS.findIndex(step => step.id === stepId);
  const status = states[stepId];
  const go = (next: StepId) => {
    const query = new URLSearchParams(params);
    query.set("step", next);
    void navigate.push(`/package/${encodeURIComponent(packageId)}?${query}`);
  };
  const reads = [proposals.isError && `Proposals: ${proposals.error.message}`, pending.isError && `Reviews: ${pending.error.message}`,
    view.isError && `Container: ${view.error.message}`].filter(Boolean) as string[];
  const back = STEPS[index - 1], next = STEPS[index + 1];
  return <div className="pk-flow">
    <header className="pk-head">
      <h1>{pkg?.group_key || pkg?.kind || packageId}</h1>
      {view.data && <p>In <AppLink href={workspaceLink("overview", containerId)}>{containerLabel(view.data.container)}</AppLink></p>}
    </header>
    <ol className="pk-steps" aria-label="Package steps">
      {STEPS.map((step, i) => {
        const state = states[step.id].state;
        return <li key={step.id}><button type="button" className="pk-step" data-state={state} aria-current={step.id === stepId ? "step" : undefined} onClick={() => go(step.id)}>
          <span className="pk-step-mark" aria-hidden="true">{state === "done" ? <Check size={13} /> : state === "failed" ? <X size={13} /> : i + 1}</span>
          <span>{step.name}</span><span className="sr-only">, {state === "todo" ? "not yet" : state}</span>
        </button></li>;
      })}
    </ol>
    <div className="pk-status" data-state={status.state} role={status.state === "failed" ? "alert" : "status"}>
      {status.state === "failed" && <CircleAlert size={16} aria-hidden="true" />}
      <span><strong>{STEPS[index].name}.</strong> {status.line}{status.error && status.error !== status.line && <> {status.error}</>}</span>
    </div>
    {reads.map(text => <p key={text} className="pk-status" data-state="failed" role="alert"><CircleAlert size={16} aria-hidden="true" /><span>Couldn't read {text}</span></p>)}
    <section className="pk-body" aria-label={STEPS[index].name}>
      <StepBody step={stepId} packageId={packageId} containerId={containerId} proposal={proposal} workflowId={workflowId} pkgFiles={pkg?.member_count} placement={placement.data} pause={pause}
        currentRun={!latestWait || latestWait.run.workflow_id === workflowId} openClear={params.get("clear") === "1"}
        onWorkflow={id => { const query = new URLSearchParams(params); query.set("workflow", id); void navigate.replace(`/package/${encodeURIComponent(packageId)}?${query}`); }} />
    </section>
    <nav className="pk-bar" aria-label="Step navigation">
      {back ? <button type="button" className="pw-button" onClick={() => go(back.id)}><ArrowLeft size={16} />Back: {back.name}</button> : <span />}
      {next ? <button type="button" className="pw-button pw-primary" onClick={() => go(next.id)}>Next: {next.name}<ArrowRight size={16} /></button>
        : <AppLink className="pw-button pw-primary" href={workspaceLink("overview", containerId)}>Back to the Workspace<ArrowRight size={16} /></AppLink>}
    </nav>
  </div>;
}

function StepBody({ step, packageId, containerId, proposal, workflowId, pkgFiles, placement, pause, currentRun, openClear, onWorkflow }: {
  step: StepId; packageId: string; containerId: string; proposal?: StudioProposal; workflowId: string; pkgFiles?: number;
  placement?: PlacementStatus; pause?: PendingReview; currentRun: boolean; openClear: boolean; onWorkflow: (id: string) => void;
}) {
  if (step === "look") return <LookInside packageId={packageId} pkgFiles={pkgFiles} />;
  if (step === "process") {
    const approving = proposal && proposal.state !== "approved";
    const processPanel = <PackageProcessPanel packageId={packageId} workflowId={workflowId || undefined} onWorkflow={onWorkflow}
      readerHref={reader => intakeWorkspaceHref(new URLSearchParams(), reader, "/workspace")} />;
    return <>
      {approving ? <><p className="pk-note">{proposalSummary(proposal)}</p><ProposalDetail id={proposal.proposal_id} /></>
        : pause?.pause === "P1" && containerId ? <MetadataDecision containerId={containerId} expanded />
        : processPanel}
      {/* An older run of the same file is cleared from here (Matt 2026-11-23 16:46: "Close it"). */}
      {!currentRun && workflowId && <><p className="pk-bad">This is an older run of this file. Its reviews were done in the newer run.</p><ClearRun workflowId={workflowId} current={false} /></>}
      <details className="pk-details" open={openClear}><summary>Details</summary>
        {currentRun && workflowId && <ClearRun workflowId={workflowId} current />}
        {placement && <MoveTable placement={placement} />}
        {(approving || pause?.pause === "P1") && processPanel}
        {proposal && !approving && <p className="pk-note">{proposalSummary(proposal)}</p>}
      </details>
    </>;
  }
  if (step === "chunks") return containerId ? <ChunkDecision containerId={containerId} expanded /> : <p className="pk-note">Choose the package's container first.</p>;
  if (step === "learned") return pause?.pause === "P3" && pause.batch_key
    ? <CandidateDecision batchRef={{ workflowId, packageId, fileKey: pause.file_key, batchKey: pause.batch_key }} container={containerId} />
    : <p className="pk-note">Nothing from the Brain is waiting for you here.</p>;
  return <BrainResults containerId={containerId} packageId={packageId} />;
}

/** Where each file is now, checked in B2 (placement-status?verify=head). Under Process > Details. */
function MoveTable({ placement }: { placement: PlacementStatus }) {
  if (!placement.files.length) return <p className="pk-note">Files haven't been moved into the container yet.</p>;
  return <table className="pk-table"><thead><tr><th>File</th><th>Now at</th><th>Checked in B2</th><th>Old copy</th><th>Moved</th></tr></thead><tbody>
    {placement.files.map(file => {
      const ok = file.verified ? file.verified.exists && file.verified.version_matches && file.verified.size_matches : null;
      return <tr key={file.association_id}>
        <td>{file.path}</td>
        <td>{file.placed && file.location ? file.location.key : <span className="pk-muted">Not moved. Goes to {file.expected_destination}</span>}</td>
        <td>{ok === null ? "-" : ok ? "Yes" : <span className="pk-bad">No: {file.verified?.exists ? "version or size differs" : "not found"}</span>}</td>
        <td>{file.source_retained ? <span className="pk-bad">Still in archive/</span> : "Removed"}</td>
        <td>{file.moved_at ? new Date(file.moved_at).toLocaleString() : "-"}</td>
      </tr>;
    })}</tbody></table>;
}

/** Claims, the rough timeline and people, read from Analysis for this package. Each keeps the type the plan gives it. */
function BrainResults({ containerId, packageId }: { containerId: string; packageId: string }) {
  const [tab, setTab] = useState<"claims" | "timeline" | "people">("claims");
  return <>
    <div className="pw-summary-tabs pw-module-tabs" role="group" aria-label="What the Brain found">
      {(["claims", "timeline", "people"] as const).map(value => <button type="button" key={value} aria-pressed={tab === value} onClick={() => setTab(value)}>
        {value === "claims" ? "Claims" : value === "timeline" ? "Rough timeline" : "People and places"}</button>)}
    </div>
    {tab === "people"
      /* STUB: no entity-list read exists yet for Brain output; asked of the backend session 2026-11-23. Tracked in
         modules/Consignatio/docs/URGENT-TODO.md, "AI-chat path". */
      ? <p className="pk-note">The list of people and places isn't readable yet. Claims and the timeline are.</p>
      : <AnalysisTimelineModule section={tab} containerId={containerId} packageId={packageId} />}
  </>;
}

/** Look inside: what the SBV parser read from each SMS backup (counts, people, dates, first page), then the files.
 * Other file types have no content summary yet; their files and the paged file viewer are shown. */
function LookInside({ packageId, pkgFiles }: { packageId: string; pkgFiles?: number }) {
  const summaries = usePackageSmsSummaries(packageId);
  return <>
    {summaries.isPending && <p className="pk-muted" role="status">Reading what's in the file…</p>}
    {summaries.isError && <p className="pk-bad" role="alert">{summaries.error.message}</p>}
    {summaries.data?.map(item => <section key={item.path} className="pk-look">
      <h2 className="pk-look-title">{item.path.split("/").at(-1)}</h2>
      <SmsSummaryCard item={item} />
      <details className="pk-look-preview" open><summary>First page of messages</summary><SmsFirstPage item={item} /></details>
    </section>)}
    {summaries.isSuccess && !summaries.data.length && <p className="pk-note">No content summary for this kind of file yet. Its files are below.</p>}
    <details open={!summaries.data?.length}><summary>Files in this package</summary>
      <StudioFileViewer source={packageSource(packageId)} title="Files in this package" expected={pkgFiles} /></details>
  </>;
}
