/** Proposals: where Matt reviews what agents asked Cell Studio to do, and approves or rejects it.
 * Routes: `/proposals` (the list, waiting first) and `/proposals/<id>` (one proposal, resolved from its target).
 * Inputs: the Studio proposal and read routes under `/api/studio/api` (same origin, Matt's sign-in).
 * Effects: reads only, until Matt taps Approve or Reject and confirms; those call `POST /proposals/{id}/approve|reject`,
 * which the server allows for Matt alone (403 for anyone else, agents included).
 * Byline: Claude Code · Opus 5.5 · 2026-11-12 (owner 2026-11-11 23:31: agents propose, Matt approves).
 */
import { QueryClientProvider, useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Inbox } from "lucide-react";
import { AppLink, useCurrentPath } from "@/lib/router-compat";
import { queryClient } from "@/lib/query-client";
import { proposalApi, type StudioProposal } from "@/lib/studio-membership-client";
import {
  KIND_LABELS,
  STATE_LABELS,
  proposalHref,
  proposalIdFromPath,
  proposalSummary,
  proposalFailure,
  proposerLabel,
  sortProposals,
  waitingCount,
  PROPOSALS_KEY,
  formatWhen,
} from "@/lib/studio-proposals";
import { useCreatedContainers } from "@/app/unit-workspace/container-data";
import { ProposalDetail } from "./proposal-detail";
import { ReadError, StatePill } from "./proposal-parts";
import { WorkspaceFrame } from "@/app/unit-workspace/workspace-chrome";
import "@/app/unit-workspace/workspace.css";
import "./proposals.css";

export default function ProposalsPage() {
  return (
    <QueryClientProvider client={queryClient}>
      <ProposalsScreen />
    </QueryClientProvider>
  );
}

/** The list or one proposal inside the one app frame (Matt 2026-11-23 03:17 EST, review item 2A): same top bar, rail and
 * chat dock as the Workspace, with the selected cell kept. Claude Code · Opus 5.5 · 2026-11-23. */
function ProposalsScreen() {
  const id = proposalIdFromPath(useCurrentPath());
  return (
    <WorkspaceFrame
      current="proposals"
      crumbs={
        id ? (
          <>
            <AppLink href="/proposals">Proposals</AppLink>
            <span aria-hidden="true">/</span>
            <span aria-current="page" className="pp-crumb-id" title={id}>
              {id}
            </span>
          </>
        ) : (
          <span aria-current="page">Proposals</span>
        )
      }
    >
      <div className="pp-shell pp-shell--framed">
        <div className="pp-main">
          {id ? (
            <>
              <AppLink href="/proposals" className="pp-back">
                <ChevronLeft size={18} aria-hidden="true" />
                All proposals
              </AppLink>
              <ProposalDetail key={id} id={id} />
            </>
          ) : (
            <ProposalList />
          )}
        </div>
      </div>
    </WorkspaceFrame>
  );
}

function ProposalList() {
  const proposals = useQuery({
    queryKey: [...PROPOSALS_KEY, "all"],
    queryFn: ({ signal }) => proposalApi.all(signal),
    retry: false,
    staleTime: 10_000,
  });
  const listing = useCreatedContainers();
  const names = new Map(listing.data?.containers.map(c => [c.container_id, c.label] as const));
  const rows = proposals.data ? sortProposals(proposals.data) : [];
  const waiting = proposals.data ? waitingCount(proposals.data) : 0;
  const history = rows.filter(p => p.state === "approved" || p.state === "rejected");
  const active = rows.filter(p => !history.includes(p));
  const failed = active.filter(p => p.state === "failed").length;
  return (
    <>
      <div className="pp-heading">
        <h1>
          <Inbox size={22} aria-hidden="true" />
          Proposals
        </h1>
        <p>
          Review proposed Cell and Package changes.
        </p>
      </div>
      {proposals.isPending && (
        <p className="pp-note" role="status">
          Reading proposals…
        </p>
      )}
      {proposals.isError && <ReadError what="the proposal list" error={proposals.error} />}
      {proposals.data && (
        <p className="pp-note" role="status">
          {waiting} need a decision · {failed} failed · {active.length - waiting - failed} in progress
        </p>
      )}
      {proposals.data && rows.length === 0 && <p className="pp-empty">No proposals yet.</p>}
      <ul className="pp-list">
        {active.map((proposal) => (
          <li key={proposal.proposal_id}>
            <ProposalRow proposal={proposal} names={names} />
          </li>
        ))}
      </ul>
      {history.length > 0 && <details>
        <summary className="cursor-pointer">Approved and rejected ({history.length})</summary>
        <ul className="pp-list">{history.map(p => <li key={p.proposal_id}><ProposalRow proposal={p} names={names} /></li>)}</ul>
      </details>}
    </>
  );
}

function ProposalRow({ proposal, names }: { proposal: StudioProposal; names: ReadonlyMap<string, string | null | undefined> }) {
  return (
    <AppLink
      href={proposalHref(proposal.proposal_id)}
      className={"pp-row" + (proposal.state === "pending" ? " pp-row--waiting" : "")}
    >
      <span className="pp-row-top">
        <span className="pw-pill pw-pill--neutral">{KIND_LABELS[proposal.kind] ?? proposal.kind}</span>
        <StatePill state={proposal.state} />
      </span>
      <span className="pp-row-summary">{proposalSummary(proposal, id => names.get(id))}</span>
      {proposal.state === "failed" && <span className="pp-warn">{proposalFailure(proposal)}</span>}
      <span className="pp-row-meta">
        {proposerLabel(proposal.proposed_by)} · {formatWhen(proposal.proposed_at)}
      </span>
      <span className="pp-row-go" aria-hidden="true">
        <ChevronRight size={20} />
      </span>
      <span className="sr-only">{STATE_LABELS[proposal.state]}</span>
    </AppLink>
  );
}
