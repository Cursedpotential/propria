// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan region C, step 5; owner C1 2026-11-16: one approval, in blocks).
// Package blocks from any selected file or folder, with a package type (Matt 2026-11-21 01:23-01:24): task searchpkg.
import "@/app/proposals/proposals.css";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
import { membershipApi, proposalApi, type SelectedItem, type StudioProposal } from "@/lib/studio-membership-client";
import { formatSize } from "@/lib/search-model";
import {
  NO_EDITS,
  PROPOSALS_KEY,
  nameProblem,
  proposalErrorText,
  readErrorText,
  type BlockEdits,
} from "@/lib/studio-proposals";
import { PackageTypeField, ProposalBlocks } from "@/app/proposals/proposal-blocks";
import { Decision } from "@/app/proposals/proposal-detail";
import { CandidateList, candidateName } from "@/components/studio/candidate-list";
import { RescanCandidates } from "./detect";

/** A package block Matt is building from rows he selected: the items, his package and folder name, his package type. */
export interface PackageDraft {
  key: string;
  items: SelectedItem[];
  label: string;
  package_format: string;
}

/** Region C: create a cell, or add to one, with one package block per selected item set or candidate, in the block
 * template from `/proposals`. First the cell block (a new cell and its name, or an existing cell from one
 * dropdown), the package blocks from Search and Browse (`drafts`: each with its name, its package type and the files it
 * holds, dependents included, from `POST /selections/expand`), and the candidates Matt adds; Create records one block
 * proposal (`POST /proposals/blocks`). The proposal then shows in the same template as `/proposals`: each package with its
 * files, a checkbox each, names and types editable, and Approve (one approval, `POST /proposals/{id}/approve`, Matt's
 * identity only). The two hard rules (never split a file; keep dependent files together) are checked by the template and
 * again by the server. Nothing is adopted until Approve, and nothing moves.
 * Inputs: `target` (empty for a new cell) and `onTarget`, the region's one cell selector; `drafts`, `onDrafts`,
 * `openKey` and `onOpen`, the package blocks the data rows add to. Effects: read-only expansions while building; at Create,
 * membership proposal and head reads and one proposal write; then Approve or Reject.
 */
export function CreateBlocks({
  target,
  onTarget,
  drafts,
  onDrafts,
  openKey,
  onOpen,
}: {
  target: string;
  onTarget: (id: string) => void;
  drafts: PackageDraft[];
  onDrafts: (next: PackageDraft[]) => void;
  openKey: string | null;
  onOpen: (key: string | null) => void;
}) {
  const listing = useQuery({
    queryKey: studioKeys.listing(),
    queryFn: ({ signal }) => studioApi.containerListing(signal),
  });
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
    enabled: !!proposalId,
    retry: false,
    refetchInterval: (query) => (query.state.data?.state === "approving" ? 5_000 : false),
  });
  const containers = listing.data?.containers ?? [];
  const blocks = picked.size + drafts.length;
  // A new cell needs its name, unless a candidate's naming template can suggest one.
  const canCreate =
    !busy && (target ? blocks > 0 : !!name.trim() || picked.size > 0) && drafts.every((d) => d.items.length > 0);
  const change = (key: string, next: Partial<PackageDraft>) =>
    onDrafts(drafts.map((d) => (d.key === key ? { ...d, ...next } : d)));

  /** Record the block proposal: the cell block first, then the selected-item blocks, then one block per candidate. */
  const create = async () => {
    setBusy(true);
    setError("");
    try {
      const packages = await Promise.all([...picked.keys()].map((id) => membershipApi.proposal(id)));
      const head = target
        ? {
            block: "container",
            mode: "existing",
            container_id: target,
            expected_membership_revision: (await membershipApi.membership(target, { limit: 1 })).membership_revision,
          }
        : { block: "container", mode: "create", ...(name.trim() ? { label: name.trim() } : {}) };
      const made: StudioProposal = await proposalApi.proposeBlocks({
        request_key: crypto.randomUUID(),
        blocks: [
          head,
          ...drafts.map((d) => ({
            block: "selection",
            items: d.items,
            ...(d.label.trim() ? { label: d.label.trim() } : {}),
            ...(d.package_format ? { package_format: d.package_format } : {}),
          })),
          ...packages.map((p) => ({
            block: "package",
            proposal_id: p.proposal_id,
            proposal_revision: p.proposal_revision,
          })),
        ],
      });
      setEdits(NO_EDITS);
      setProposalId(made.proposal_id);
    } catch (e) {
      setError(proposalErrorText(e));
    } finally {
      setBusy(false);
    }
  };
  const reset = () => {
    setProposalId(null);
    setPicked(new Map());
    onDrafts([]);
    onOpen(null);
    setName("");
    setEdits(NO_EDITS);
    setError("");
  };

  if (proposalId) {
    if (proposal.isPending)
      return (
        <p role="status" className="studio-muted">
          Loading…
        </p>
      );
    if (proposal.isError)
      return (
        <div role="alert">
          <p className="studio-error">{proposalErrorText(proposal.error)}</p>
          <button type="button" className="pw-button" onClick={reset}>
            Back
          </button>
        </div>
      );
    const p = proposal.data;
    return (
      <div className="src-create">
        <Decision proposal={p} edits={edits} />
        <ProposalBlocks proposal={p} edits={edits} onEdits={setEdits} change={() => null} />
        {(p.state === "approved" || p.state === "rejected") && (
          <button type="button" className="pw-button" onClick={reset}>
            New
          </button>
        )}
      </div>
    );
  }
  return (
    <div className="src-create">
      <div className="src-create__container">
        <label>
          Cell
          <select value={target} onChange={(event) => onTarget(event.target.value)}>
            <option value="">New cell</option>
            {containers.map((c) => (
              <option key={c.container_id} value={c.container_id}>
                {c.label || c.container_id}
              </option>
            ))}
          </select>
        </label>
        {!target && (
          <label>
            Name
            <input value={name} maxLength={512} onChange={(event) => setName(event.target.value)} />
          </label>
        )}
      </div>
      {drafts.map((draft, index) => (
        <DraftBlock
          key={draft.key}
          draft={draft}
          index={index}
          open={draft.key === openKey}
          onOpen={() => onOpen(draft.key)}
          onChange={(next) => change(draft.key, next)}
          onRemove={() => {
            onDrafts(drafts.filter((d) => d.key !== draft.key));
            if (openKey === draft.key) onOpen(null);
          }}
        />
      ))}
      {[...picked.values()].map((candidate) => (
        <div key={candidate.candidate_package_id} className="pp-card src-create__package">
          <strong className="studio-ellipsis" title={candidate.source_uri ?? undefined}>
            {candidateName(candidate)}
          </strong>
          <small>
            {candidate.kind ?? "—"} · {candidate.members_total.toLocaleString("en-US")} files
          </small>
          <button
            type="button"
            className="studio-link"
            onClick={() =>
              setPicked((current) => {
                const next = new Map(current);
                next.delete(candidate.candidate_package_id);
                return next;
              })
            }
          >
            Remove
          </button>
        </div>
      ))}
      <details onToggle={(event) => setListOpen((event.currentTarget as HTMLDetailsElement).open)}>
        <summary>Candidates</summary>
        <RescanCandidates />
        <CandidateListPicker enabled={listOpen} picked={picked} onPick={setPicked} />
      </details>
      {error && (
        <p role="alert" className="studio-error">
          {error}
        </p>
      )}
      <div>
        <button type="button" className="pw-button pw-primary" disabled={!canCreate} onClick={() => void create()}>
          {busy ? "Creating…" : "Create"}
        </button>
      </div>
    </div>
  );
}

/** One package block from selected rows: its name, its package type, the selected items (each removable) and the files
 * the package holds, dependents marked, from the read-only expansion. The open block is the one Add to package fills. */
function DraftBlock({
  draft,
  index,
  open,
  onOpen,
  onChange,
  onRemove,
}: {
  draft: PackageDraft;
  index: number;
  open: boolean;
  onOpen: () => void;
  onChange: (next: Partial<PackageDraft>) => void;
  onRemove: () => void;
}) {
  const expansion = useQuery({
    queryKey: ["studio", "selection-expand", draft.items],
    queryFn: ({ signal }) => proposalApi.expandSelection(draft.items, signal),
    enabled: draft.items.length > 0,
    retry: false,
    staleTime: 30_000,
  });
  const problem = draft.label ? nameProblem(draft.label, "package") : null;
  const data = expansion.data;
  return (
    <section
      className={"pp-card src-draft" + (open ? " src-draft--open" : "")}
      aria-label={`Package ${index + 1}`}
      onClick={onOpen}
    >
      <div className="pp-block-head">
        <h3>{draft.label || draft.items[0]?.path.split("/").at(-1) || `Package ${index + 1}`}</h3>
        <button
          type="button"
          className="studio-link"
          onClick={(event) => {
            event.stopPropagation();
            onRemove();
          }}
        >
          Remove package
        </button>
      </div>
      <div className="pp-name">
        <label htmlFor={`src-draft-name-${draft.key}`}>Package and folder name</label>
        <input
          id={`src-draft-name-${draft.key}`}
          value={draft.label}
          spellCheck={false}
          autoComplete="off"
          aria-invalid={!!problem}
          onChange={(event) => onChange({ label: event.target.value })}
        />
        {problem && (
          <small className="pp-error" role="alert">
            {problem}
          </small>
        )}
      </div>
      <PackageTypeField
        id={`src-draft-type-${draft.key}`}
        value={draft.package_format}
        editable
        onChange={(value) => onChange({ package_format: value })}
      />
      <ul className="src-draft__list" role="list" aria-label="Selected">
        {draft.items.map((item) => (
          <li key={`${item.root_id}:${item.path}`}>
            <strong className="studio-mono">
              {item.root_id}/{item.path}
            </strong>
            <button
              type="button"
              className="studio-link"
              onClick={(event) => {
                event.stopPropagation();
                onChange({ items: draft.items.filter((i) => i !== item) });
              }}
            >
              Remove
            </button>
          </li>
        ))}
      </ul>
      {expansion.isPending && draft.items.length > 0 && (
        <p role="status" className="studio-muted">
          Listing files…
        </p>
      )}
      {expansion.isError && (
        <p role="alert" className="studio-error">
          {readErrorText(expansion.error)}
        </p>
      )}
      {data && (
        <>
          <p className="pp-note">
            {data.file_count.toLocaleString("en-US")} files · {formatSize(data.bytes)}
          </p>
          <ul className="src-draft__list src-draft__files" role="list" aria-label="Files">
            {data.files.map((f) => (
              <li key={f.path}>
                <span>{f.path}</span>
                {f.dependent && <small className="pp-note">Dependent</small>}
              </li>
            ))}
          </ul>
          {data.truncated && (
            <p role="status" className="studio-muted">
              First {data.files.length.toLocaleString("en-US")} files shown.
            </p>
          )}
        </>
      )}
    </section>
  );
}

/** The paged candidate list with a checkbox per row that adds or removes a package block. Candidates already adopted into a
 * cell cannot be added again. */
function CandidateListPicker({
  enabled,
  picked,
  onPick,
}: {
  enabled: boolean;
  picked: Map<string, StudioCandidateSummary>;
  onPick: (next: Map<string, StudioCandidateSummary>) => void;
}) {
  return (
    <CandidateList
      enabled={enabled}
      isChecked={(id) => picked.has(id)}
      isDisabled={(row) => !!row.adopted_into && !picked.has(row.candidate_package_id)}
      onToggleRow={(row) => {
        const next = new Map(picked);
        if (next.has(row.candidate_package_id)) next.delete(row.candidate_package_id);
        else next.set(row.candidate_package_id, row);
        onPick(next);
      }}
    />
  );
}
