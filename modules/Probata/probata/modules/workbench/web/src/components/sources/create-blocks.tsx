// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan region C, step 5; owner C1 2026-11-16: one approval, in blocks).
// Package blocks from any selected file or folder, with a package type (Matt 2026-11-21 01:23-01:24): task searchpkg.
import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  cellOperations,
  platformActivityHref,
  type CellCreateRequest,
  type CellCreated,
  type PackageDestination,
} from "@/lib/platform-workbench-api";
import { AppLink } from "@/lib/router-compat";
import { STUDIO_KEY, studioApi, studioKeys, type StudioCandidateSummary } from "@/lib/studio-client";
import { membershipApi, proposalApi, type SelectedItem, type SelectionExpansion } from "@/lib/studio-membership-client";
import { formatSize } from "@/lib/search-model";
import { nameProblem, proposalErrorText, readErrorText } from "@/lib/studio-proposals";
import { PackageTypeField } from "@/app/proposals/proposal-blocks";
import { CandidateList, candidateName } from "@/components/studio/candidate-list";
import { DetectFolder, RescanCandidates } from "./detect";
import { useApplyPlacement, type ReviewedPlacement } from "./apply-placement";
import { CopyValue } from "@/components/intake/intake-status";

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

const EMPTY_CANDIDATES: ReadonlyMap<string, StudioCandidateSummary> = new Map();

/** Review exact Package destinations before applying to an existing or new Cell. */
export function CreateBlocks({
  target,
  onTarget,
  onPlaced,
  drafts,
  onDrafts,
  onOpen,
  picked = EMPTY_CANDIDATES,
  onPick,
  onOpenPackage,
}: Omit<PackageMembershipProps, "openKey"> & {
  target: string;
  onTarget: (id: string) => void;
  onPlaced: () => void;
  picked?: ReadonlyMap<string, StudioCandidateSummary>;
  onPick?: (next: Map<string, StudioCandidateSummary>) => void;
  onOpenPackage: (cellId: string, packageId: string) => void;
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
  const [creatingCell, setCreatingCell] = useState(false);
  const [cellError, setCellError] = useState("");
  const [preparing, setPreparing] = useState(false);
  const [error, setError] = useState("");
  const [review, setReview] = useState<{
    target: string;
    signature: string;
    revision: string;
    selections: ReviewedPlacement[];
    cell?: CellCreateRequest;
  } | null>(null);
  const placement = useApplyPlacement((cellId) => {
    onPlaced();
    void client.invalidateQueries({ queryKey: studioKeys.listing() });
    void client.invalidateQueries({ queryKey: studioKeys.containerView(cellId) });
    void client.invalidateQueries({ queryKey: [...STUDIO_KEY, "membership", cellId] });
  });
  const busy = preparing || placement.busy;
  const signature = JSON.stringify([
    target,
    newCell,
    name.trim(),
    description.trim(),
    drafts.map(({ key, items, label, package_format }) => [key, items, label, package_format]),
    [...picked.keys()],
  ]);
  const reviewMatches = review?.signature === signature;
  const reviewed = reviewMatches || placement.submitted ? review : null;
  const createdTarget =
    reviewed?.cell && createdCells.some((cell) => cell.cell_id === reviewed.target) ? reviewed.target : null;
  const containers = new Map(createdCells.map((cell) => [cell.cell_id, cell.name]));
  for (const cell of listing.data?.containers ?? []) {
    containers.set(cell.container_id, cell.label || cell.container_id);
  }
  const canReview =
    (!!target || (newCell && /^[A-Za-z0-9_-]+$/.test(name.trim()))) &&
    !busy &&
    !creatingCell &&
    !placement.submitted &&
    picked.size + drafts.length > 0 &&
    drafts.every((d) => d.items.length > 0 && (!d.label.trim() || !nameProblem(d.label, "package")));

  const cellRequest = (): CellCreateRequest => {
    const cellName = name.trim();
    const cellDescription = description.trim() || undefined;
    const identity = JSON.stringify([cellName, cellDescription]);
    const requestKey = createKeys.current.get(identity) ?? crypto.randomUUID();
    createKeys.current.set(identity, requestKey);
    return { name: cellName, description: cellDescription, request_key: requestKey };
  };

  const createCell = async () => {
    if (!name.trim() || creatingCell) return;
    setCreatingCell(true);
    setCellError("");
    try {
      const cell = await cellOperations.create(cellRequest());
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

  const reviewPlacement = async () => {
    if (!canReview) return;
    setPreparing(true);
    setError("");
    setCellError("");
    placement.reset();
    setReview(null);
    try {
      const [manual, detected] = await Promise.all([
        Promise.all(
          drafts.map(async (draft) => {
            const selection = await proposalApi.prepareApply({ request_key: crypto.randomUUID(), items: draft.items });
            return {
              ...selection,
              name: draft.label.trim() || selection.name,
              package_format: draft.package_format || selection.package_format,
            };
          })
        ),
        Promise.all(
          [...picked.keys()].map(async (id) => {
            const candidate = await membershipApi.proposal(id);
            return proposalApi.prepareApply({
              request_key: crypto.randomUUID(),
              candidate_id: candidate.proposal_id,
              proposal_revision: candidate.proposal_revision,
            });
          })
        ),
      ]);
      const selections = [...manual, ...detected].map((selection) => ({
        ...selection,
        requestKey: crypto.randomUUID(),
      }));
      const packages = selections.map(({ name, package_format, requestKey, members }) => ({
        name,
        package_format: package_format || undefined,
        request_key: requestKey,
        members: members.map(({ occurrence_id, shown_version_id }) => ({ occurrence_id, shown_version_id })),
      }));
      const cell = target ? undefined : cellRequest();
      const preview = cell ? await cellOperations.previewNewCellPlacement(cell, packages) : null;
      const revision =
        preview?.index_revision ?? (await cellOperations.index(target, new AbortController().signal)).index_revision;
      const destinations =
        preview ??
        (await cellOperations.previewPlacement(target, {
          expected_membership_revision: revision,
          packages,
        }));
      if (destinations.packages.length !== selections.length) throw new Error("Destination paths are incomplete.");
      setReview({
        target: preview?.cell_id ?? target,
        signature,
        revision,
        cell,
        selections: selections.map((selection, index) => ({ ...selection, destination: destinations.packages[index] })),
      });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not review the selected files.");
    } finally {
      setPreparing(false);
    }
  };

  const applyReviewed = async () => {
    if (!reviewed || creatingCell) return;
    if (reviewed.cell && !placement.submitted) {
      setCreatingCell(true);
      setCellError("");
      try {
        const created = await cellOperations.create(reviewed.cell);
        if (created.cell_id !== reviewed.target) throw new Error("The new Cell differs from the reviewed destination.");
        setCreatedCells((current) => [...current.filter((item) => item.cell_id !== created.cell_id), created]);
        void client.invalidateQueries({ queryKey: studioKeys.listing() });
      } catch (e) {
        setCellError(proposalErrorText(e));
        return;
      } finally {
        setCreatingCell(false);
      }
    }
    await placement.start(reviewed.target, reviewed.revision, reviewed.selections);
  };

  const dismissPlacement = () => {
    if (placement.complete && reviewed?.cell) {
      onTarget(reviewed.target);
      setNewCell(false);
      setName("");
      setDescription("");
    }
    if (reviewMatches) {
      onPick?.(new Map());
      onDrafts([]);
      onOpen(null);
    }
    setReview(null);
    placement.reset();
  };
  return (
    <div className="src-create">
      <div className="src-create__container">
        <label>
          Destination Cell
          <select
            value={createdTarget ?? (!target && newCell ? "new" : target)}
            disabled={creatingCell || busy || placement.submitted}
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
        {!createdTarget && !target && newCell && (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (drafts.length + picked.size === 0) void createCell();
            }}
          >
            <label>
              New Cell name
              <input
                value={name}
                maxLength={512}
                disabled={creatingCell || busy || placement.submitted}
                pattern="\s*[A-Za-z0-9_\-]+\s*"
                title="Use letters, numbers, underscores or hyphens."
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label>
              Description (optional)
              <input
                value={description}
                disabled={creatingCell || busy || placement.submitted}
                onChange={(event) => setDescription(event.target.value)}
              />
            </label>
            {drafts.length + picked.size === 0 && (
              <button type="submit" className="pw-button" disabled={creatingCell || !name.trim()}>
                {creatingCell ? "Creating Cell…" : "Create empty Cell"}
              </button>
            )}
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
      {placement.error && (
        <p role="alert" className="studio-error">
          {placement.error}
        </p>
      )}
      {placement.progress && (
        <p role="status" className="studio-muted">
          {placement.progress}
        </p>
      )}
      {placement.operationId && (
        <AppLink className="pw-button" href={platformActivityHref(placement.operationId)}>
          View placement activity
        </AppLink>
      )}
      {reviewed && (
        <div className="src-placement-review">
          {!placement.submitted && (
            <p className="studio-muted">
              Apply verifies the Package in the Cell. Files already in the Cell stay in place; external originals are retired only after verification.
            </p>
          )}
          {reviewed.selections.map((selection, index) => {
            const receipt = placement.receipts[index];
            const sourceCount = receipt?.source_count ?? selection.members.length;
            const sourcesRemoved = receipt?.sources_removed;
            const moved = Boolean(receipt?.receipt_id) && sourceCount > 0 && sourcesRemoved === sourceCount;
            return (
              <div key={selection.requestKey} className="src-placement-package">
                {receipt ? (
                  <>
                    <p role="status">
                      {receipt.placement_mode === "in_place"
                        ? "Package and .PACK/ verified in place. Original files were not moved or removed."
                        : moved
                          ? `Package and .PACK/ verified in the Cell. Moved ${sourceCount} of ${sourceCount} source ${sourceCount === 1 ? "file" : "files"}.`
                          : "Package and .PACK/ verified in the Cell. Source removal is unconfirmed."}
                    </p>
                    {receipt.receipt_id && (
                      <p className="src-receipt-path">
                        Placement receipt <code>{receipt.receipt_id}</code>
                        <CopyValue value={receipt.receipt_id} label="Placement receipt ID" />
                      </p>
                    )}
                    <PlacementPaths plan={selection.destination} />
                    <button
                      type="button"
                      className="pw-button"
                      onClick={() => onOpenPackage(receipt.cell_id, receipt.package_id)}
                    >
                      Open Package
                    </button>
                  </>
                ) : (
                  <>
                    <PlacementPaths plan={selection.destination} />
                    <details>
                      <summary>
                        {selection.members.length} saved source{" "}
                        {selection.members.length === 1 ? "version" : "versions"}
                      </summary>
                      <ul className="src-draft__list">
                        {selection.members.map((member) => (
                          <li key={member.occurrence_id}>
                            <span>{member.path}</span>
                            <small className="studio-muted">{member.shown_version_id}</small>
                          </li>
                        ))}
                      </ul>
                    </details>
                  </>
                )}
              </div>
            );
          })}
        </div>
      )}
      <div className="src-placement-actions">
        {placement.complete || (placement.mustReview && placement.submitted) ? (
          <button type="button" className="pw-button" onClick={dismissPlacement}>
            Start another Package
          </button>
        ) : reviewed && !placement.mustReview ? (
          <>
            <button
              type="button"
              className="pw-button pw-primary"
              disabled={busy || creatingCell}
              onClick={() => void applyReviewed()}
            >
              {creatingCell || placement.busy ? "Applying…" : placement.error ? "Resume Apply" : "Apply"}
            </button>
            {!placement.submitted && !placement.error && (
              <button type="button" className="pw-button" disabled={busy} onClick={() => setReview(null)}>
                Back to draft
              </button>
            )}
          </>
        ) : (
          <button
            type="button"
            className="pw-button pw-primary"
            disabled={!canReview}
            onClick={() => void reviewPlacement()}
          >
            {preparing ? "Preparing review…" : "Review placement"}
          </button>
        )}
      </div>
    </div>
  );
}

function PlacementPaths({ plan }: { plan: Omit<PackageDestination, "placement_digest"> }) {
  return (
    <div aria-label="Exact destination paths">
      <p className="src-receipt-path">
        <code>{plan.package_path}</code>
        <CopyValue value={plan.package_path} label="Package folder path" />
      </p>
      <ul className="src-draft__list">
        {plan.members.map(({ path, relative_path }) => (
          <li className="src-receipt-path" key={path}>
            <code>{relative_path}</code>
            <CopyValue value={path} label={"full path for " + relative_path} />
          </li>
        ))}
        <li className="src-receipt-path">
          <code>.PACK/</code>
          <CopyValue value={plan.metadata_path} label=".PACK folder path" />
        </li>
      </ul>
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
        <div className="src-candidate-tools">
          {root && <DetectFolder key={`${root}:${folder}`} root={root} folder={folder} />}
          <RescanCandidates />
        </div>
      )}
      <CandidateList
        enabled={open}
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
    </details>
  );
}
