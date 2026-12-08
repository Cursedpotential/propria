// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan region C, step 5; owner C1 2026-11-16: one approval, in blocks).
// Package blocks from any selected file or folder, with a package type (Matt 2026-11-21 01:23-01:24): task searchpkg.
import "@/app/proposals/proposals.css";
import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { cellOperations, type CellCreated } from "@/lib/platform-workbench-api";
import { studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
import {
  membershipApi,
  proposalApi,
  type SelectedItem,
  type SelectionExpansion,
  type StudioProposal,
} from "@/lib/studio-membership-client";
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
import { DetectFolder, RescanCandidates } from "./detect";

/** A package block Matt is building from rows he selected: the items, his package and folder name, his package type. */
export interface PackageDraft {
  key: string;
  items: SelectedItem[];
  label: string;
  package_format: string;
  boundaryBefore?: SelectionExpansion;
}

type PackageMembershipProps = {
  drafts: PackageDraft[];
  onDrafts: (next: PackageDraft[]) => void;
  openKey: string | null;
  onOpen: (key: string | null) => void;
};

export function PackageMembership({ drafts, onDrafts, openKey, onOpen }: PackageMembershipProps) {
  return drafts.map((draft, index) => (
    <DraftBlock
      key={draft.key}
      draft={draft}
      index={index}
      open={draft.key === openKey}
      onOpen={() => onOpen(draft.key)}
      onChange={(next) => onDrafts(drafts.map((item) => (item.key === draft.key ? { ...item, ...next } : item)))}
      onRemove={() => {
        onDrafts(drafts.filter((item) => item.key !== draft.key));
        if (openKey === draft.key) onOpen(null);
      }}
    />
  ));
}

/** Create an empty Cell, then submit packages for the existing Studio review and approval. */
export function CreateBlocks({
  target,
  onTarget,
  drafts,
  onDrafts,
  onOpen,
  picked,
  onPick,
}: Omit<PackageMembershipProps, "openKey"> & {
  target: string;
  onTarget: (id: string) => void;
  picked: Map<string, StudioCandidateSummary>;
  onPick: (next: Map<string, StudioCandidateSummary>) => void;
}) {
  const client = useQueryClient();
  const listing = useQuery({
    queryKey: studioKeys.listing(),
    queryFn: ({ signal }) => studioApi.containerListing(signal),
  });
  const [name, setName] = useState("");
  const [newCell, setNewCell] = useState(false);
  const [description, setDescription] = useState("");
  const [createdCells, setCreatedCells] = useState<CellCreated[]>([]);
  const createKeys = useRef(new Map<string, string>());
  const placementKeys = useRef(new Map<string, string>());
  const [creatingCell, setCreatingCell] = useState(false);
  const [cellError, setCellError] = useState("");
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
  const containers = new Map(createdCells.map((cell) => [cell.cell_id, cell.name]));
  for (const cell of listing.data?.containers ?? []) {
    containers.set(cell.container_id, cell.label || cell.container_id);
  }
  const canReview =
    !!target &&
    !busy &&
    !creatingCell &&
    picked.size + drafts.length > 0 &&
    drafts.every((d) => d.items.length > 0 && (!d.label.trim() || !nameProblem(d.label, "package")));

  const createCell = async () => {
    const cellName = name.trim();
    if (!cellName || creatingCell) return;
    const cellDescription = description.trim() || undefined;
    const identity = JSON.stringify([cellName, cellDescription]);
    const requestKey = createKeys.current.get(identity) ?? crypto.randomUUID();
    createKeys.current.set(identity, requestKey);
    setCreatingCell(true);
    setCellError("");
    try {
      const cell = await cellOperations.create({
        name: cellName,
        description: cellDescription,
        request_key: requestKey,
      });
      setCreatedCells((current) => [...current.filter((item) => item.cell_id !== cell.cell_id), cell]);
      onTarget(cell.cell_id);
      setNewCell(false);
      setName("");
      setDescription("");
      void client.invalidateQueries({ queryKey: studioKeys.listing() });
    } catch (e) {
      setCellError(e instanceof Error ? e.message : "Cell creation failed.");
    } finally {
      setCreatingCell(false);
    }
  };

  /** Record the block proposal: the cell block first, then the selected-item blocks, then one block per candidate. */
  const reviewPlacement = async () => {
    if (!canReview) return;
    setBusy(true);
    setError("");
    try {
      const packages = await Promise.all([...picked.keys()].map((id) => membershipApi.proposal(id)));
      const head = {
        block: "container",
        mode: "existing",
        container_id: target,
        expected_membership_revision: (await membershipApi.membership(target, { limit: 1 })).membership_revision,
      };
      const blocks: Parameters<typeof proposalApi.proposeBlocks>[0]["blocks"] = [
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
      ];
      const identity = JSON.stringify(blocks);
      const requestKey = placementKeys.current.get(identity) ?? crypto.randomUUID();
      placementKeys.current.set(identity, requestKey);
      const made: StudioProposal = await proposalApi.proposeBlocks({ request_key: requestKey, blocks });
      setEdits(NO_EDITS);
      setProposalId(made.proposal_id);
    } catch (e) {
      setError(proposalErrorText(e));
    } finally {
      setBusy(false);
    }
  };
  const closeReview = () => {
    setProposalId(null);
    setEdits(NO_EDITS);
    setError("");
  };
  const reset = () => {
    closeReview();
    onPick(new Map());
    onDrafts([]);
    onOpen(null);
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
          <button type="button" className="pw-button" onClick={closeReview}>
            Back
          </button>
        </div>
      );
    const p = proposal.data;
    return (
      <div className="src-create">
        {p.state === "pending" && (
          <button type="button" className="pw-button" onClick={closeReview}>
            Back to draft
          </button>
        )}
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
          Destination Cell
          <select
            value={!target && newCell ? "new" : target}
            disabled={creatingCell || busy}
            onChange={(event) => {
              const value = event.target.value;
              setNewCell(value === "new");
              onTarget(value === "new" ? "" : value);
            }}
          >
            <option value="">Choose a Cell</option>
            {[...containers].map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
            <option value="new">New Cell…</option>
          </select>
        </label>
        {!target && newCell && (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void createCell();
            }}
          >
            <label>
              New Cell name
              <input
                value={name}
                maxLength={512}
                disabled={creatingCell}
                pattern="\s*[A-Za-z0-9_\-]+\s*"
                title="Use letters, numbers, underscores or hyphens."
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label>
              Description (optional)
              <input
                value={description}
                disabled={creatingCell}
                onChange={(event) => setDescription(event.target.value)}
              />
            </label>
            <button type="submit" className="pw-button" disabled={creatingCell || !name.trim()}>
              {creatingCell ? "Creating Cell…" : "Create Cell"}
            </button>
            {cellError && (
              <p role="alert" className="studio-error">
                {cellError}
              </p>
            )}
          </form>
        )}
      </div>
      {listing.isError && (
        <p role="alert" className="studio-error">
          Couldn’t load Cells.{" "}
          <button type="button" className="studio-link" onClick={() => void listing.refetch()}>
            Retry
          </button>
        </p>
      )}
      {error && (
        <p role="alert" className="studio-error">
          {error}
        </p>
      )}
      <div>
        <button
          type="button"
          className="pw-button pw-primary"
          disabled={!canReview}
          onClick={() => void reviewPlacement()}
        >
          {busy ? "Preparing review…" : "Review placement"}
        </button>
      </div>
    </div>
  );
}

export function CandidateMembership({
  candidate,
  onRemove,
}: {
  candidate: StudioCandidateSummary;
  onRemove: () => void;
}) {
  return (
    <div className="src-picked-candidate">
      <div>
        <strong>{candidateName(candidate)}</strong>
        <small>
          {candidate.members_total.toLocaleString()} {candidate.members_total === 1 ? "file" : "files"} in candidate
          Package
        </small>
      </div>
      <button type="button" className="studio-link" onClick={onRemove}>
        Remove
      </button>
    </div>
  );
}

/** The active package receives checked rows. Its read-only expansion lists files and marks dependents. */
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
  const title = draft.label || draft.items[0]?.path.split("/").at(-1) || `Package ${index + 1}`;
  return (
    <section className={"pp-card src-draft" + (open ? " src-draft--open" : "")} aria-label={`Package ${index + 1}`}>
      <div className="pp-block-head">
        {open ? (
          <h3>{title}</h3>
        ) : (
          <button type="button" className="studio-link" onClick={onOpen}>
            {title}
          </button>
        )}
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
      {open && (
        <>
          <div className="pp-name">
            <label htmlFor={`src-draft-name-${draft.key}`}>Package name</label>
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
          <details className="src-package-options">
            <summary>Package options</summary>
            <PackageTypeField
              id={`src-draft-type-${draft.key}`}
              value={draft.package_format}
              editable
              onChange={(value) => onChange({ package_format: value })}
            />
          </details>
          {draft.items.length === 0 && <p className="studio-muted">Check an item in the picker to add it here.</p>}
          {draft.items.length > 0 && (
            <details className="src-package-options">
              <summary>Manual picks ({draft.items.length})</summary>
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
                        onChange({ items: draft.items.filter((i) => i !== item), boundaryBefore: undefined });
                      }}
                    >
                      Remove
                    </button>
                  </li>
                ))}
              </ul>
            </details>
          )}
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
              {draft.items.length === 1 && (
                <FolderBoundary
                  item={draft.items[0]}
                  expansion={data}
                  before={draft.boundaryBefore}
                  onChange={(item) => onChange({ items: [item], boundaryBefore: data })}
                />
              )}
              <strong className="src-members-count">
                {data.file_count.toLocaleString()} {data.file_count === 1 ? "file" : "files"} in proposed Package{" "}
                <small>{formatSize(data.bytes)}</small>
              </strong>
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
        </>
      )}
    </section>
  );
}

function expandedPaths(expansion: SelectionExpansion) {
  return expansion.files.map((file) => [expansion.root_id, expansion.folder, file.path].filter(Boolean).join("/"));
}

function FolderBoundary({
  item,
  expansion,
  before,
  onChange,
}: {
  item: SelectedItem;
  expansion: SelectionExpansion;
  before?: SelectionExpansion;
  onChange: (item: SelectedItem) => void;
}) {
  const [showChildren, setShowChildren] = useState(false);
  const paths = expandedPaths(expansion);
  const fullPath = `${item.root_id}/${item.path}`;
  const parent = item.path.split("/").slice(0, -1).join("/");
  const canNarrow = paths.some((path) => path.startsWith(`${fullPath}/`));
  const children = useQuery({
    queryKey: studioKeys.tree(item.root_id, item.path),
    queryFn: () => studioApi.tree(item.root_id, item.path),
    enabled: showChildren && canNarrow,
  });
  const folders = children.data?.entries.filter((entry) => entry.kind === "dir" && !entry.name.startsWith("."));
  const previous = before && !before.truncated && !expansion.truncated ? expandedPaths(before) : undefined;
  const earlierPaths = new Set(previous);
  const currentPaths = new Set(paths);
  const added = previous ? paths.filter((path) => !earlierPaths.has(path)) : [];
  const removed = previous ? previous.filter((path) => !currentPaths.has(path)) : [];
  return (
    <div className="src-boundary">
      <p className="studio-muted" title={fullPath}>
        {fullPath}
      </p>
      <div className="src-boundary-actions">
        {parent && (
          <button type="button" className="pw-button" onClick={() => onChange({ ...item, path: parent })}>
            Use parent folder
          </button>
        )}
        {canNarrow && (
          <button
            type="button"
            className="pw-button"
            aria-expanded={showChildren}
            onClick={() => setShowChildren(!showChildren)}
          >
            Choose a child folder
          </button>
        )}
      </div>
      {showChildren && canNarrow && (
        <label className="src-field">
          Child folder
          <select
            value=""
            disabled={!folders?.length}
            onChange={(event) => {
              if (!event.target.value) return;
              setShowChildren(false);
              onChange({ ...item, path: event.target.value });
            }}
          >
            <option value="">
              {children.isPending ? "Loading folders…" : folders?.length ? "Choose a folder" : "No child folders"}
            </option>
            {folders?.map((folder) => (
              <option key={folder.path} value={folder.path}>
                {folder.name}
              </option>
            ))}
          </select>
          {children.isError && (
            <small role="alert" className="studio-error">
              {readErrorText(children.error)}
            </small>
          )}
        </label>
      )}
      {before && !previous && (
        <p className="studio-muted">The file list is partial. The total below reflects the new boundary.</p>
      )}
      {previous && (
        <div className="src-boundary-diff" aria-label="Membership changes">
          <div>
            <strong>Added ({added.length})</strong>
            <ul>
              {added.map((path) => (
                <li key={path}>{path}</li>
              ))}
            </ul>
          </div>
          <div>
            <strong>Removed ({removed.length})</strong>
            <ul>
              {removed.map((path) => (
                <li key={path}>{path}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}

/** The paged candidate list with a checkbox per row that adds or removes a package block. Candidates already adopted into a
 * cell cannot be added again. */
export function CandidatePackagePicker({
  picked,
  onPick,
  root,
  folder,
}: {
  picked: Map<string, StudioCandidateSummary>;
  onPick: (next: Map<string, StudioCandidateSummary>) => void;
  root: string;
  folder: string;
}) {
  const [open, setOpen] = useState(false);
  return (
    <details className="src-candidate-picker" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Candidate Packages{picked.size ? ` (${picked.size} selected)` : ""}</summary>
      {open && (
        <>
          <div className="src-candidate-tools">
            {root && <DetectFolder key={`${root}:${folder}`} root={root} folder={folder} />}
            <RescanCandidates />
          </div>
          <CandidateList
            enabled
            compact
            isChecked={(id) => picked.has(id)}
            isDisabled={(row) => !!row.adopted_into && !picked.has(row.candidate_package_id)}
            onToggleRow={(row) => {
              const next = new Map(picked);
              if (next.has(row.candidate_package_id)) next.delete(row.candidate_package_id);
              else next.set(row.candidate_package_id, row);
              onPick(next);
            }}
          />
        </>
      )}
    </details>
  );
}
