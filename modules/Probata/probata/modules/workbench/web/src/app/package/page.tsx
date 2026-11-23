/** One package, one path: the step flow Matt approved on 2026-11-23 at 08:38 EST ("Go with this").
 * Route: `/package/<package id>` with optional `container`, `proposal`, `workflow` and `step` in the query string.
 * His complaints it answers (07:21–08:38 EST): no status, no clear next step, "bounces around everywhere", failures hidden.
 * Every step shows the same frame: a step bar, one status line (failures in red, with the reason), the step's own screen,
 * and a fixed Back / Next bar. Step screens reuse the existing review, proposal, file and processing components.
 * Inputs: Studio proposals and container view, the review API's pending list, and the package process run.
 * Effects: reads only, except the actions inside the reused step screens (approve, process, review decisions).
 * Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, CircleAlert, X } from "lucide-react";
import { WorkspaceFrame, workspaceLink } from "@/app/unit-workspace/workspace-chrome";
import { containerLabel, useStudioContainerView } from "@/app/unit-workspace/container-data";
import { ProposalDetail } from "@/app/proposals/proposal-detail";
import { PackageProcessPanel } from "@/components/intake/package-process-panel";
import { MetadataDecision } from "@/components/review/metadata-decision";
import { ChunkDecision } from "@/components/review/chunk-decision";
import { formatReviewWait } from "@/components/review/review-time";
import { packageSource, StudioFileViewer } from "@/components/studio/package-view";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { readPackageProcess, runIsOpen, type PackageProcessStatus } from "@/lib/intake-client";
import { readPendingReviews, type PendingReview } from "@/lib/review-client";
import { AppLink, useAppNavigate, useBrowserSearchParams, useCurrentPath } from "@/lib/router-compat";
import { proposalApi, type StudioProposal } from "@/lib/studio-membership-client";
import { PROPOSALS_KEY, proposalSummary } from "@/lib/studio-proposals";
import { STEPS, type StepId } from "./package-links";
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
  proposal?: StudioProposal; proposalsRead: boolean;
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
    : f.proposal.state === "approving" ? { state: "current", line: "Approved. Being carried out now." }
    : f.proposal.state === "approved" ? { state: "done", line: "Approved." }
    : f.proposal.state === "rejected" ? { state: "failed", line: "You rejected this proposal.", error: "Rejected" }
    : { state: "failed", line: "Approval was recorded, but carrying it out failed.", error: "The proposal failed. Open it below to see what was tried." };
  // STUB: physical placement is not readable yet; membership is. Tracked in modules/Consignatio/docs/URGENT-TODO.md
  // (physical-home read, Matt 2026-11-23 08:39–08:41) until a placement/SurrealFS read route lands.
  const place: StepStatus = f.inContainer ? { state: "done", line: `In ${f.containerName}. Whether its files have physically moved can't be checked yet.` }
    : f.proposal?.state === "failed" ? { state: "failed", line: "Not added to the container.", error: "Adding the package failed." }
    : decided && f.proposal?.state !== "rejected" ? { state: "current", line: "Being added to the container…" }
    : { state: "todo", line: "Happens after you approve." };
  const runState = f.run?.state?.toLowerCase() ?? "";
  const runFailed = !!f.runError || ["failed", "terminated", "timed_out", "canceled", "cancelled"].includes(runState);
  const runFinished = !!f.run && !runIsOpen(f.run.state) && !runFailed;
  const process: StepStatus = runFailed ? { state: "failed", line: "Processing stopped.", error: f.runError || f.run?.error || `Run ${runState}.` }
    : f.run && runIsOpen(f.run.state) && !f.pause ? { state: "current", line: "Processing now." }
    : f.run ? { state: "done", line: "Processed." }
    : f.inContainer ? { state: "current", line: "Not started. Press Process below." } : { state: "todo", line: "Happens after the package is in its container." };
  const wait = f.pause ? ` Waiting ${formatReviewWait(f.pause.waiting_since, f.readAt)}.` : "";
  const details: StepStatus = f.pause?.pause === "P1" ? { state: "current", line: "Check the file details and approve them." + wait }
    : runFinished || f.pause ? { state: "done", line: "Details approved." } : { state: "todo", line: "Comes after processing starts." };
  const chunks: StepStatus = f.pause?.pause === "P2" ? { state: "current", line: "Check how the text was split, then approve." + wait }
    : f.pause?.pause === "P3" ? { state: "current", line: "Check the candidate batch, then approve." + wait }
    : runFinished ? { state: "done", line: "Chunks approved." } : { state: "todo", line: "Comes after the details are approved." };
  const done: StepStatus = runFinished ? { state: "done", line: "Finished. Its contents are ready to read and search." } : { state: "todo", line: "Not finished yet." };
  const anyLater = approve.state === "done" || place.state !== "todo";
  return { look: { state: anyLater ? "done" : "current", line: "See what's in the package before you approve it." }, approve, place, process, details, chunks, done };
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
  const facts: Facts = {
    proposal, proposalsRead: proposals.isSuccess,
    inContainer: containerId ? (view.data ? !!pkg : null) : false,
    containerName: view.data ? containerLabel(view.data.container) : "its container",
    run: run.data, runError: run.isError ? run.error.message : undefined, workflowId,
    pause, readAt: Math.max(pending.dataUpdatedAt, proposals.dataUpdatedAt),
  };
  const states = stepStates(facts);
  const firstOpen = STEPS.find(step => states[step.id].state === "failed" || states[step.id].state === "current")?.id ?? "done";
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
      <StepBody step={stepId} packageId={packageId} containerId={containerId} proposal={proposal} workflowId={workflowId} pkgFiles={pkg?.member_count}
        onWorkflow={id => { const query = new URLSearchParams(params); query.set("workflow", id); void navigate.replace(`/package/${encodeURIComponent(packageId)}?${query}`); }} />
    </section>
    <nav className="pk-bar" aria-label="Step navigation">
      {back ? <button type="button" className="pw-button" onClick={() => go(back.id)}><ArrowLeft size={16} />Back: {back.name}</button> : <span />}
      {next ? <button type="button" className="pw-button pw-primary" onClick={() => go(next.id)}>Next: {next.name}<ArrowRight size={16} /></button>
        : <AppLink className="pw-button pw-primary" href={workspaceLink("overview", containerId)}>Back to the Workspace<ArrowRight size={16} /></AppLink>}
    </nav>
  </div>;
}

function StepBody({ step, packageId, containerId, proposal, workflowId, pkgFiles, onWorkflow }: {
  step: StepId; packageId: string; containerId: string; proposal?: StudioProposal; workflowId: string; pkgFiles?: number; onWorkflow: (id: string) => void;
}) {
  if (step === "look") return <>
    {/* STUB: the SBV summary (message count, people, first and last date) and the first-page preview are being built by
        the backend session; until they land, the package's files and the paged file viewer are what can be shown.
        Tracked in modules/Consignatio/docs/URGENT-TODO.md, "SMS package walkthrough (Matt, 2026-11-23 07:21 EST)". */}
    <p className="pk-note">Message counts, people and dates for this file aren't read yet. The files are below.</p>
    <StudioFileViewer source={packageSource(packageId)} title="Files in this package" expected={pkgFiles} />
  </>;
  if (step === "approve") return proposal ? <><p className="pk-note">{proposalSummary(proposal)}</p><ProposalDetail id={proposal.proposal_id} /></>
    : <p className="pk-note">Nothing to approve here: no proposal names this package.</p>;
  if (step === "place") {
    const files = (proposal as unknown as { blocks?: Array<{ files?: Array<{ source_uri?: string; container_relative_path?: string; package_id?: string }> }> } | undefined)
      ?.blocks?.flatMap(block => block.files ?? []).filter(file => !file.package_id || file.package_id === packageId) ?? [];
    return <>
      {files.length ? <table className="pk-table"><thead><tr><th>From</th><th>To</th></tr></thead><tbody>
        {files.map(file => <tr key={file.source_uri}><td>{file.source_uri}</td><td>{file.container_relative_path || "—"}</td></tr>)}
      </tbody></table> : <p className="pk-note">The proposal doesn't list where the files go.</p>}
      <p className="pk-note">Whether the files have physically moved can't be read yet. The SurrealDB specialist is working out the right lookup.</p>
    </>;
  }
  if (step === "process") return <PackageProcessPanel packageId={packageId} workflowId={workflowId || undefined} onWorkflow={onWorkflow}
    readerHref={reader => intakeWorkspaceHref(new URLSearchParams(), reader, "/workspace")} />;
  if (step === "details") return containerId ? <MetadataDecision containerId={containerId} expanded /> : <p className="pk-note">Choose the package's container first.</p>;
  if (step === "chunks") return containerId ? <ChunkDecision containerId={containerId} expanded /> : <p className="pk-note">Choose the package's container first.</p>;
  return <p className="pk-note">When processing finishes, read this package in <AppLink href={workspaceLink("context", containerId)}>Context</AppLink> or find it in <AppLink href={workspaceLink("search", containerId)}>Search</AppLink>.</p>;
}
