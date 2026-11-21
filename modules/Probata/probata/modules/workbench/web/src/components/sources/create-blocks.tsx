// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan region C, step 5; owner C1 2026-11-16: one approval, in blocks).
import "@/app/proposals/proposals.css";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
import { membershipApi, proposalApi, type StudioProposal } from "@/lib/studio-membership-client";
import { NO_EDITS, PROPOSALS_KEY, proposalErrorText, type BlockEdits } from "@/lib/studio-proposals";
import { ProposalBlocks } from "@/app/proposals/proposal-blocks";
import { Decision } from "@/app/proposals/proposal-detail";
import { CandidateList, candidateName } from "@/components/studio/candidate-list";
import { RescanCandidates } from "./detect";

/** Region C: create a container, or add to one, with one package block per candidate, in the block template from `/proposals`.
 * First the container block (a new container and its name, or an existing container from one dropdown) and the candidates
 * Matt adds; Create records one block proposal (`POST /proposals/blocks`). The proposal then shows in the same template as
 * `/proposals`: each package with its files, a checkbox each and a preview, names editable, and Approve (one approval,
 * `POST /proposals/{id}/approve`, Matt's identity only). The two hard rules (never split a file; keep dependent files
 * together) are checked by the template and again by the server. Detectors only suggest: nothing is adopted until Approve.
 * Inputs: `target` (empty for a new container) and `onTarget`: the one container selector of the region, shared with the
 * selected-files block. Effects: membership proposal and head reads at Create, one proposal write, then Approve or Reject.
 */
export function CreateBlocks({ target, onTarget }: { target: string; onTarget: (id: string) => void }) {
  const listing = useQuery({ queryKey: studioKeys.listing(), queryFn: ({ signal }) => studioApi.containerListing(signal) });
  const [name, setName] = useState("");
  const [picked, setPicked] = useState<Map<string, StudioCandidateSummary>>(new Map());
  const [listOpen, setListOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [proposalId, setProposalId] = useState<string | null>(null);
  const [edits, setEdits] = useState<BlockEdits>(NO_EDITS);
  const proposal = useQuery({
    queryKey: [...PROPOSALS_KEY, "one", proposalId ?? ""],
    queryFn: ({ signal }) => proposalApi.get(proposalId ?? "", signal),
    enabled: !!proposalId, retry: false,
    refetchInterval: (query) => (query.state.data?.state === "approving" ? 5_000 : false),
  });
  const containers = listing.data?.containers ?? [];
  const canCreate = !busy && (target ? picked.size > 0 : !!name.trim() || picked.size > 0);

  /** Record the block proposal: the container block first, then one package block per added candidate. */
  const create = async () => {
    setBusy(true); setError("");
    try {
      const packages = await Promise.all([...picked.keys()].map((id) => membershipApi.proposal(id)));
      const head = target
        ? { block: "container", mode: "existing", container_id: target, expected_membership_revision: (await membershipApi.membership(target, { limit: 1 })).membership_revision }
        : { block: "container", mode: "create", ...(name.trim() ? { label: name.trim() } : {}) };
      const made: StudioProposal = await proposalApi.proposeBlocks({
        request_key: crypto.randomUUID(),
        blocks: [head, ...packages.map((p) => ({ block: "package", proposal_id: p.proposal_id, proposal_revision: p.proposal_revision }))],
      });
      setEdits(NO_EDITS); setProposalId(made.proposal_id);
    } catch (e) { setError(proposalErrorText(e)); }
    finally { setBusy(false); }
  };
  const reset = () => { setProposalId(null); setPicked(new Map()); setName(""); setEdits(NO_EDITS); setError(""); };

  if (proposalId) {
    if (proposal.isPending) return <p role="status" className="studio-muted">Loading…</p>;
    if (proposal.isError) return <div role="alert"><p className="studio-error">{proposalErrorText(proposal.error)}</p><button type="button" className="pw-button" onClick={reset}>Back</button></div>;
    const p = proposal.data;
    return <div className="src-create">
      <Decision proposal={p} edits={edits} />
      <ProposalBlocks proposal={p} edits={edits} onEdits={setEdits} change={() => null} />
      {(p.state === "approved" || p.state === "rejected") && <button type="button" className="pw-button" onClick={reset}>New</button>}
    </div>;
  }
  return <div className="src-create">
    <div className="src-create__container">
      <label>Container<select value={target} onChange={(event) => onTarget(event.target.value)}>
        <option value="">New container</option>
        {containers.map((c) => <option key={c.container_id} value={c.container_id}>{c.label || c.container_id}</option>)}
      </select></label>
      {!target && <label>Name<input value={name} maxLength={512} onChange={(event) => setName(event.target.value)} /></label>}
    </div>
    {[...picked.values()].map((candidate) => <div key={candidate.candidate_package_id} className="pp-card src-create__package">
      <strong className="studio-ellipsis" title={candidate.source_uri ?? undefined}>{candidateName(candidate)}</strong>
      <small>{candidate.kind ?? "—"} · {candidate.members_total.toLocaleString("en-US")} files</small>
      <button type="button" className="studio-link" onClick={() => setPicked((current) => { const next = new Map(current); next.delete(candidate.candidate_package_id); return next; })}>Remove</button>
    </div>)}
    <details onToggle={(event) => setListOpen((event.currentTarget as HTMLDetailsElement).open)}>
      <summary>Candidates</summary>
      <RescanCandidates />
      <CandidateListPicker enabled={listOpen} picked={picked} onPick={setPicked} />
    </details>
    {error && <p role="alert" className="studio-error">{error}</p>}
    <div><button type="button" className="pw-button pw-primary" disabled={!canCreate} onClick={() => void create()}>{busy ? "Creating…" : "Create"}</button></div>
  </div>;
}

/** The paged candidate list with a checkbox per row that adds or removes a package block. Candidates already adopted into a
 * container cannot be added again. */
function CandidateListPicker({ enabled, picked, onPick }: {
  enabled: boolean; picked: Map<string, StudioCandidateSummary>; onPick: (next: Map<string, StudioCandidateSummary>) => void;
}) {
  return <CandidateList enabled={enabled}
    isChecked={(id) => picked.has(id)}
    isDisabled={(row) => !!row.adopted_into && !picked.has(row.candidate_package_id)}
    onToggleRow={(row) => { const next = new Map(picked); if (next.has(row.candidate_package_id)) next.delete(row.candidate_package_id); else next.set(row.candidate_package_id, row); onPick(next); }} />;
}
