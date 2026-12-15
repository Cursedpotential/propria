/** The one template every proposal is shown with: its blocks, top to bottom (owner, 2026-11-16 00:22, C1: "Just add
 * more blocks to it. Do it block based ... if you got two packages, we'll show both packages. Just add another
 * another block."; 00:02: the approval page "needs to be a template itself. You shouldn't have to make it every time").
 * Blocks: the cell (a new one, with its name, or an existing one), one block per package (its name, its files
 * with a checkbox each and where they land, and a preview), and for older edit/move proposals a change block.
 * Reads: each package's candidate, its current fingerprint, the cell head, and file previews. Writes: none; the
 * names Matt types and what he unticks go up through `onEdits`, and Approve sends them.
 * Reshaping (owner 2026-11-16 02:05): detector output is only candidates. Matt may untick files, move files into a
 * New package (a split), move whole packages into one (a merge, the whole export), or add every file under a folder
 * (a higher folder level), then name each result. HARD RULES shown as a refusal before Approve and enforced again by
 * the server: (1) never split a file: one file stays whole in one package; (2) never rip apart a dependent file
 * structure: a file and the folders that depend on it stay in the same package (`boundaryProblem`).
 * Byline: Claude Code · Opus 5.5 · 2026-11-16. Selection blocks (a package from files and folders Matt selected, its
 * dependents marked) and the package type selector on every package block: Claude Code · Opus 5.5 · 2026-11-21.
 */
import { useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Eye } from "lucide-react";
import {
  StudioFileViewer,
  packageSource,
  selectionSource,
  type PreviewMembership,
} from "@/components/studio/package-view";
import {
  membershipApi,
  proposalApi,
  type ContainerBlock,
  type PackageBlock,
  type ProposalPlacement,
  type ProposalBlock,
  type RenameBlock,
  type SelectionBlock,
  type StudioProposal,
} from "@/lib/studio-membership-client";
import {
  boundaryProblem,
  composedPath,
  folderChoices,
  landingPath,
  messageCount,
  nameProblem,
  namesEditable,
  proposalBlocks,
  canEditProposal,
  type BlockEdits,
} from "@/lib/studio-proposals";
import { ContainerCard, Fields, ReadError } from "./proposal-parts";
import "@/components/studio/studio.css";

export function ProposalBlocks({
  proposal,
  edits,
  onEdits,
  change,
}: {
  proposal: StudioProposal;
  edits: BlockEdits;
  onEdits: (next: BlockEdits) => void;
  /** How an older edit or move proposal's change block is drawn. */
  change: (block: Extract<ProposalBlock, { block: "change" }>) => ReactNode;
}) {
  const blocks = proposalBlocks(proposal);
  // "approving" stays open: if its run never finished, Matt approves again (the server refuses while one is running).
  const open = canEditProposal(proposal);
  const names = open && namesEditable(proposal);
  const packages = open && (proposal.kind === "blocks" || proposal.kind === "adopt_packages");
  const first = blocks[0];
  const container = first && first.block === "container" ? first : null;
  const containerLabel =
    container?.mode === "create" ? (edits.container ?? container.label ?? "") : (container?.container_id ?? "");
  const composes = edits.composes ?? [];
  const moved = edits.moved ?? {};
  const allFiles = blocks.flatMap((b) => (b.block === "package" || b.block === "selection" ? (b.files ?? []) : []));
  const problem = names ? boundaryProblem(blocks, edits) : null;
  const move = (ids: string[], to: string | null) => {
    const next = { ...moved };
    for (const id of ids)
      if (to) next[id] = to;
      else delete next[id];
    onEdits({ ...edits, moved: next });
  };
  return (
    <div className="pp-blocks">
      {problem && (
        <p className="pp-error" role="alert">
          {problem}
        </p>
      )}
      {blocks.map((block, index) => {
        if (block.block === "container")
          return (
            <ContainerBlockCard
              key="container"
              checkRevision={open}
              block={block}
              editable={names}
              value={edits.container}
              onChange={(value) => onEdits({ ...edits, container: value })}
            />
          );
        if (block.block === "package") {
          const own = edits.packages[block.proposal_id] ?? {};
          return (
            <PackageBlockCard
              key={block.proposal_id}
              block={block}
              index={index}
              containerLabel={containerLabel}
              nameEditable={names}
              adoptEditable={packages}
              filesEditable={names}
              edit={own}
              composes={names ? composes : []}
              moved={moved}
              onMove={move}
              onChange={(next) => onEdits({ ...edits, packages: { ...edits.packages, [block.proposal_id]: next } })}
            />
          );
        }
        if (block.block === "selection") {
          const own = edits.packages[block.selection_id] ?? {};
          return (
            <SelectionBlockCard
              key={block.selection_id}
              proposalId={proposal.proposal_id}
              block={block}
              index={index}
              containerLabel={containerLabel}
              editable={names}
              edit={own}
              onChange={(next) => onEdits({ ...edits, packages: { ...edits.packages, [block.selection_id]: next } })}
            />
          );
        }
        if (block.block === "rename") {
          const key = block.target === "container" ? "container" : (block.proposal_id ?? `rename-${index}`);
          const value = block.target === "container" ? edits.container : edits.packages[key]?.label;
          return (
            <RenameBlockCard
              key={`rename-${key}`}
              block={block}
              editable={names}
              value={value}
              onChange={(next) =>
                block.target === "container"
                  ? onEdits({ ...edits, container: next })
                  : onEdits({
                      ...edits,
                      packages: { ...edits.packages, [key]: { ...edits.packages[key], label: next } },
                    })
              }
            />
          );
        }
        return <div key={`change-${index}`}>{change(block)}</div>;
      })}
      {names &&
        composes.map((compose, index) => (
          <ComposeBlockCard
            key={compose.key}
            compose={compose}
            index={index}
            containerLabel={containerLabel}
            files={allFiles.filter((f) => f.member_id && moved[f.member_id] === compose.key)}
            allFiles={allFiles}
            onName={(label) =>
              onEdits({ ...edits, composes: composes.map((c) => (c.key === compose.key ? { ...c, label } : c)) })
            }
            onMove={move}
          />
        ))}
      {names && (
        <button
          type="button"
          className="pp-more"
          onClick={() => onEdits({ ...edits, composes: [...composes, { key: `new-${Date.now()}`, label: "" }] })}
        >
          New package
        </button>
      )}
      {proposal.placement_error && (
        <p className="pp-error" role="alert">
          Where these files would land could not be worked out: {proposal.placement_error}
        </p>
      )}
    </div>
  );
}

/** What Matt changed on one package block: name, adopt, unticked files, package type. */
type PackageEdit = { label?: string; adopt?: boolean; excluded?: string[]; package_format?: string };

function NameField({
  id,
  label,
  value,
  editable,
  kind,
  onChange,
}: {
  id: string;
  label: string;
  value: string;
  editable: boolean;
  kind: "container" | "package";
  onChange: (value: string) => void;
}) {
  const problem = editable ? nameProblem(value, kind) : null;
  if (!editable) return <Fields rows={[[label, value || "(no name)"]]} />;
  return (
    <div className="pp-name">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        value={value}
        spellCheck={false}
        autoComplete="off"
        aria-invalid={!!problem}
        onChange={(event) => onChange(event.target.value)}
      />
      {problem && (
        <small className="pp-error" role="alert">
          {problem}
        </small>
      )}
    </div>
  );
}

/** The inputs Matt's naming template is missing for a block, as one field row; nothing when the template was filled.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio: missing inputs shown as a gap, never guessed). */
function TemplateGaps({ gaps }: { gaps: readonly string[] | undefined }) {
  if (!gaps?.length) return null;
  return <Fields rows={[["Missing", gaps.join(", ")]]} />;
}

/** One block of a rename proposal: the cell or adopted package, its current name and the new one (editable
 * while open). Only the cell's name and the package's folder change; every file keeps its own name.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio). */
function RenameBlockCard({
  block,
  editable,
  value,
  onChange,
}: {
  block: RenameBlock;
  editable: boolean;
  value: string | undefined;
  onChange: (value: string) => void;
}) {
  const id = block.proposal_id ?? "";
  const current = useQuery({
    queryKey: ["studio", "candidate-package", id, 5],
    queryFn: ({ signal }) => proposalApi.candidatePackage(id, 5, signal),
    enabled: block.target === "package" && !!id,
    retry: false,
    staleTime: 60_000,
  });
  if (block.target === "container")
    return (
      <section className="pp-card pp-block" aria-label="Rename cell">
        <ContainerCard
          id={block.container_id}
          title="Cell"
          expectedRevision={editable ? block.expected_membership_revision : undefined}
        />
        {block.label !== null && block.label !== undefined && (
          <NameField
            id="pp-rename-container"
            label="New cell name"
            value={value ?? block.label}
            editable={editable}
            kind="container"
            onChange={onChange}
          />
        )}
      </section>
    );
  return (
    <section className="pp-card pp-block" aria-label={`Rename package ${id}`}>
      <h3>{current.data?.title || current.data?.group_key || id}</h3>
      <Fields rows={[["Package", <code key="p">{id}</code>]]} />
      <NameField
        id={`pp-rename-${id}`}
        label="New package and folder name"
        value={value ?? block.label ?? ""}
        editable={editable}
        kind="package"
        onChange={onChange}
      />
    </section>
  );
}

function ContainerBlockCard({
  checkRevision,
  block,
  editable,
  value,
  onChange,
}: {
  checkRevision: boolean;
  block: ContainerBlock;
  editable: boolean;
  value: string | undefined;
  onChange: (value: string) => void;
}) {
  const basis = block.basis_enumeration_id ?? "";
  const listing = useQuery({
    queryKey: ["studio", "enumeration", basis, "first"],
    queryFn: ({ signal }) => membershipApi.enumerationPage(basis, { limit: 1 }, signal),
    enabled: !!basis,
    retry: false,
  });
  if (block.mode === "existing")
    return (
      <ContainerCard
        id={block.container_id ?? ""}
        title={checkRevision ? "Into this cell" : "Destination Cell"}
        expectedRevision={checkRevision ? block.expected_membership_revision : undefined}
      />
    );
  return (
    <section className="pp-card pp-block" aria-label="New cell">
      <h3>New cell</h3>
      <NameField
        id="pp-container-name"
        label="Cell name"
        value={value ?? block.label ?? ""}
        editable={editable}
        kind="container"
        onChange={onChange}
      />
      <TemplateGaps gaps={block.name_suggestion?.gaps} />
      {basis && (
        <Fields
          rows={[
            ["Basis", <code key="b">{basis}</code>],
            ...(listing.data
              ? [
                  [
                    "Listed folder",
                    <code key="f">
                      {listing.data.scope.root_id}/{listing.data.scope.subpath || ""}
                    </code>,
                  ] as [string, ReactNode],
                  ["Entries", listing.data.count.toLocaleString()] as [string, ReactNode],
                ]
              : []),
          ]}
        />
      )}
      {basis && listing.isError && <ReadError what="the saved folder listing" error={listing.error} />}
    </section>
  );
}

function previewMembership(
  files: ProposalPlacement[],
  available: boolean,
  adopting: boolean,
  excluded: ReadonlySet<string>,
  toggle: (id: string) => void,
  moved?: Record<string, string>
): PreviewMembership {
  const memberIds = new Map<string, string>();
  const omitted = new Set<string>();
  const ambiguous = new Set<string>();
  for (const file of files) {
    if (!file.member_id || !file.source_path) continue;
    if (memberIds.has(file.source_path)) ambiguous.add(file.source_path);
    memberIds.set(file.source_path, file.member_id);
    if (!adopting || excluded.has(file.member_id) || moved?.[file.member_id]) omitted.add(file.source_path);
  }
  for (const path of ambiguous) memberIds.delete(path);
  return { memberIds, excluded: omitted, onToggle: available && adopting ? toggle : undefined };
}

function PackageBlockCard({
  block,
  index,
  containerLabel,
  nameEditable,
  adoptEditable,
  filesEditable,
  edit,
  onChange,
  composes,
  moved,
  onMove,
}: {
  block: PackageBlock;
  index: number;
  containerLabel: string;
  nameEditable: boolean;
  adoptEditable: boolean;
  filesEditable: boolean;
  edit: PackageEdit;
  onChange: (next: PackageEdit) => void;
  /** New packages a file of this block can move to (empty: no move selector). */
  composes: Array<{ key: string; label: string }>;
  moved: Record<string, string>;
  onMove: (memberIds: string[], to: string | null) => void;
}) {
  const id = block.proposal_id;
  const [previewing, setPreviewing] = useState(false);
  const candidate = useQuery({
    queryKey: ["studio", "candidate-package", id, 5],
    queryFn: ({ signal }) => proposalApi.candidatePackage(id, 5, signal),
    enabled: !!id,
    retry: false,
    staleTime: 60_000,
  });
  const current = useQuery({
    queryKey: ["studio", "membership-proposal", id],
    queryFn: ({ signal }) => membershipApi.proposal(id, signal),
    enabled: !!id,
    retry: false,
  });
  const source = useMemo(() => packageSource(id), [id]);
  const c = candidate.data;
  const proposedName = block.label ?? "";
  const name = edit.label ?? proposedName;
  const adopting = edit.adopt !== false;
  const excluded = new Set(edit.excluded ?? []);
  const files = block.files ?? [];
  const count = messageCount(c?.stats);
  const detail = [
    c?.kind?.replaceAll("_", " "),
    c?.platform,
    c?.format,
    count ? `${count.value.toLocaleString()} ${count.label.toLowerCase()}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  const toggleFile = (memberId: string) => {
    const next = new Set(excluded);
    if (next.has(memberId)) next.delete(memberId);
    else next.add(memberId);
    onChange({ ...edit, excluded: [...next] });
  };
  const membership = previewMembership(files, filesEditable, adopting, excluded, toggleFile, moved);
  return (
    <section
      className={"pp-card pp-block pp-package" + (adopting ? "" : " pp-block--off")}
      aria-label={`Package ${id}`}
    >
      <div className="pp-block-head">
        {adoptEditable ? (
          <input
            type="checkbox"
            className="pp-check"
            checked={adopting}
            aria-label={`Adopt package ${name || id}`}
            onChange={() => onChange({ ...edit, adopt: !adopting })}
          />
        ) : null}
        <h3>{c?.title || c?.group_key || id}</h3>
        <button
          type="button"
          className="pp-preview-button"
          aria-pressed={previewing}
          onClick={() => setPreviewing(!previewing)}
        >
          <Eye size={16} aria-hidden="true" />
          Preview
        </button>
      </div>
      {detail && <p className="pp-note">{detail}</p>}
      {(nameEditable || proposedName) && (
        <NameField
          id={`pp-package-name-${index}`}
          label="Package and folder name"
          value={name}
          editable={nameEditable && adopting}
          kind="package"
          onChange={(value) => onChange({ ...edit, label: value })}
        />
      )}
      <TemplateGaps gaps={block.name_suggestion?.gaps} />
      <PackageTypeField
        id={`pp-package-type-${index}`}
        value={edit.package_format ?? block.package_format ?? block.sniffed_format ?? ""}
        editable={nameEditable && adopting}
        onChange={(value) => onChange({ ...edit, package_format: value })}
      />
      {candidate.isError && <ReadError what={`package ${id}`} error={candidate.error} />}
      {c?.adopted_into && <p className="pp-warn">Already adopted into cell {c.adopted_into}.</p>}
      {current.data && current.data.proposal_revision !== block.proposal_revision && (
        <p className="pp-warn" role="status">
          This package changed after it was proposed (fingerprint now <code>{current.data.proposal_revision}</code>).
          Approving is expected to be refused for it.
        </p>
      )}
      {composes.length > 0 && files.some((f) => f.member_id) && (
        <div className="pp-name">
          <label htmlFor={`pp-move-all-${index}`}>Move every file to</label>
          <select
            id={`pp-move-all-${index}`}
            value=""
            onChange={(event) =>
              onMove(
                files.flatMap((f) => (f.member_id ? [f.member_id] : [])),
                event.target.value || null
              )
            }
          >
            <option value="">—</option>
            {composes.map((c, i) => (
              <option key={c.key} value={c.key}>
                {c.label || `New package ${i + 1}`}
              </option>
            ))}
          </select>
        </div>
      )}
      {files.length > 0 && (
        <ul className="pp-adopt" role="list" aria-label="Files">
          {files.map((file) => {
            const key = file.member_id ?? file.source_uri ?? file.source_path ?? "";
            const to = file.member_id ? moved[file.member_id] : undefined;
            const target = composes.findIndex((c) => c.key === to);
            const ticked = adopting && !excluded.has(file.member_id ?? "") && target < 0;
            const path = landingPath(file.container_relative_path, proposedName, edit.label);
            if (target >= 0)
              return (
                <li key={key} className="pp-adopt-row pp-adopt-row--package">
                  <span className="pp-check-spacer" aria-hidden="true" />
                  <div className="pp-adopt-text">
                    <strong>{file.source_path ?? file.source_uri ?? key}</strong>
                    <small className="pp-lands-at">
                      Moved to {composes[target].label || `New package ${target + 1}`}
                    </small>
                  </div>
                </li>
              );
            return (
              <li key={key} className="pp-adopt-row pp-adopt-row--package">
                <div className="pp-adopt-cell pp-adopt-cell--select">
                  {filesEditable && file.member_id ? (
                    <input
                      type="checkbox"
                      className="pp-check"
                      checked={ticked}
                      disabled={!adopting}
                      aria-label={`Adopt file ${file.source_path ?? key}`}
                      onChange={() => toggleFile(file.member_id!)}
                    />
                  ) : (
                    <span className="pp-check-spacer" aria-hidden="true" />
                  )}
                </div>
                <div className="pp-adopt-text">
                  <strong>{file.source_path ?? file.source_uri ?? key}</strong>
                  <small className="pp-lands-at">
                    {ticked ? (
                      <>
                        Lands at: {containerLabel || "(new cell)"}/{path ?? "(no safe path)"}
                      </>
                    ) : (
                      "Not adopted"
                    )}
                  </small>
                  {composes.length > 0 && file.member_id && (
                    <select
                      aria-label={`Move ${file.source_path ?? key} to a new package`}
                      value=""
                      onChange={(event) => event.target.value && onMove([file.member_id!], event.target.value)}
                    >
                      <option value="">Move to…</option>
                      {composes.map((c, i) => (
                        <option key={c.key} value={c.key}>
                          {c.label || `New package ${i + 1}`}
                        </option>
                      ))}
                    </select>
                  )}
                  {ticked &&
                    file.collisions.map((other, i) => (
                      <small key={i} className="pp-error" role="alert">
                        {other.source_path ?? other.source_uri} ({other.package_id}
                        {other.already_in_container ? ", already in the cell" : ""}) would land at the same path;
                        placement refuses it until one is renamed.
                      </small>
                    ))}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {previewing && (
        <div className="pp-viewer">
          {current.isPending ? (
            <p className="pp-note" role="status">
              Checking the proposed file list…
            </p>
          ) : current.isError ? (
            <ReadError what="the proposed file list" error={current.error} />
          ) : current.data?.proposal_revision !== block.proposal_revision ? (
            <p className="pp-warn" role="status">
              This candidate changed. Review a fresh proposal to preview the files that would be adopted.
            </p>
          ) : (
            <>
              {filesEditable && adopting && (
                <p className="pp-note">
                  Uncheck a file to leave it out. ZIPs stay whole; their entries are preview-only.
                </p>
              )}
              <StudioFileViewer
                source={source}
                title={name || c?.title || id}
                subtitle={c?.source_uri ?? undefined}
                onClose={() => setPreviewing(false)}
                membership={membership}
              />
            </>
          )}
        </div>
      )}
      <Fields
        rows={[
          ["Package ID", <code key="id">{id}</code>],
          ["Pinned fingerprint", <code key="p">{block.proposal_revision || "none"}</code>],
        ]}
      />
    </section>
  );
}

/** The one package type selector: the format registry's IDs (`GET /package-types`), read when the page opens; the type
 * decides the parse plan (owner 2026-11-21 01:19). A value the registry does not list (a detector's older name) is shown
 * as it is. Read-only when not editable. Byline: Claude Code · Opus 5.5 · 2026-11-21. */
export function PackageTypeField({
  id,
  value,
  editable,
  onChange,
}: {
  id: string;
  value: string;
  editable: boolean;
  onChange: (value: string) => void;
}) {
  const types = useQuery({
    queryKey: ["studio", "package-types"],
    queryFn: ({ signal }) => proposalApi.packageTypes(signal),
    staleTime: 60_000,
    retry: false,
  });
  const ids = (types.data?.types ?? []).map((t) => t.id);
  if (!editable) return <Fields rows={[["Package type", value || "(none)"]]} />;
  return (
    <div className="pp-name">
      <label htmlFor={id}>Package type</label>
      <select
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        disabled={!types.data?.configured}
      >
        <option value="">Choose…</option>
        {value && !ids.includes(value) && <option value={value}>{value}</option>}
        {ids.map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))}
      </select>
      {types.isError && <ReadError what="the package types" error={types.error} />}
      {types.data && !types.data.configured && (
        <small className="pp-error" role="alert">
          {types.data.error ?? "No package types configured."}
        </small>
      )}
    </div>
  );
}

/** A package made from files and folders Matt selected (Search or Browse): its name, its type, and its files, each
 * with a checkbox and where it lands; files that came in because the selection depends on them are marked Dependent.
 * Byline: Claude Code · Opus 5.5 · 2026-11-21. */
function SelectionBlockCard({
  proposalId,
  block,
  index,
  containerLabel,
  editable,
  edit,
  onChange,
}: {
  proposalId: string;
  block: SelectionBlock;
  index: number;
  containerLabel: string;
  editable: boolean;
  edit: PackageEdit;
  onChange: (next: PackageEdit) => void;
}) {
  const [previewing, setPreviewing] = useState(false);
  const source = useMemo(() => selectionSource(proposalId, block.selection_id), [proposalId, block.selection_id]);
  const proposedName = block.label ?? "";
  const name = edit.label ?? proposedName;
  const adopting = edit.adopt !== false;
  const excluded = new Set(edit.excluded ?? []);
  const files = block.files ?? [];
  const toggleFile = (memberId: string) => {
    const next = new Set(excluded);
    if (next.has(memberId)) next.delete(memberId);
    else next.add(memberId);
    onChange({ ...edit, excluded: [...next] });
  };
  return (
    <section
      className={"pp-card pp-block pp-package" + (adopting ? "" : " pp-block--off")}
      aria-label={`Package ${name || index}`}
    >
      <div className="pp-block-head">
        {editable && (
          <input
            type="checkbox"
            className="pp-check"
            checked={adopting}
            aria-label={`Adopt package ${name || index}`}
            onChange={() => onChange({ ...edit, adopt: !adopting })}
          />
        )}
        <h3>{name || block.items.map((i) => i.path.split("/").at(-1)).join(", ")}</h3>
        <button
          type="button"
          className="pp-preview-button"
          aria-pressed={previewing}
          onClick={() => setPreviewing(!previewing)}
        >
          <Eye size={16} aria-hidden="true" /> Preview
        </button>
      </div>
      <p className="pp-note">
        {block.root_id}/{block.folder} · {block.file_count.toLocaleString("en-US")} files
      </p>
      <NameField
        id={`pp-selection-name-${index}`}
        label="Package and folder name"
        value={name}
        editable={editable && adopting}
        kind="package"
        onChange={(value) => onChange({ ...edit, label: value })}
      />
      <PackageTypeField
        id={`pp-selection-type-${index}`}
        value={edit.package_format ?? block.package_format ?? ""}
        editable={editable && adopting}
        onChange={(value) => onChange({ ...edit, package_format: value })}
      />
      {previewing && (
        <div className="pp-viewer">
          {editable && adopting && (
            <p className="pp-note">Uncheck a file to leave it out. ZIPs stay whole; their entries are preview-only.</p>
          )}
          <StudioFileViewer
            source={source}
            title={name || "Proposed package"}
            expected={block.file_count}
            membership={previewMembership(files, editable, adopting, excluded, toggleFile)}
            onClose={() => setPreviewing(false)}
          />
        </div>
      )}
      {files.length > 0 && (
        <ul className="pp-adopt" role="list" aria-label="Files">
          {files.map((file) => {
            const key = file.member_id ?? file.source_path ?? "";
            const ticked = adopting && !excluded.has(file.member_id ?? "");
            const path = landingPath(file.container_relative_path, proposedName, edit.label);
            return (
              <li key={key} className="pp-adopt-row pp-adopt-row--package">
                <div className="pp-adopt-cell pp-adopt-cell--select">
                  {editable && file.member_id ? (
                    <input
                      type="checkbox"
                      className="pp-check"
                      checked={ticked}
                      disabled={!adopting}
                      aria-label={`Adopt file ${file.source_path ?? key}`}
                      onChange={() => toggleFile(file.member_id!)}
                    />
                  ) : (
                    <span className="pp-check-spacer" aria-hidden="true" />
                  )}
                </div>
                <div className="pp-adopt-text">
                  <strong>{file.source_path ?? key}</strong>
                  {file.dependent && <small className="pp-note">Dependent</small>}
                  <small className="pp-lands-at">
                    {ticked ? (
                      <>
                        Lands at: {containerLabel || "(new cell)"}/{path ?? "(no safe path)"}
                      </>
                    ) : (
                      "Not adopted"
                    )}
                  </small>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** A package Matt makes at approval: its name, the files moved into it (a split or a merge), and "add every file under
 * a folder" for the whole export or a higher folder level. Its files land under its name (`composedPath`). The two
 * HARD RULES (never split a file; never rip apart a dependent file structure) are checked over the whole layout.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (owner 02:05). */
function ComposeBlockCard({
  compose,
  index,
  containerLabel,
  files,
  allFiles,
  onName,
  onMove,
}: {
  compose: { key: string; label: string };
  index: number;
  containerLabel: string;
  files: ProposalPlacement[];
  allFiles: ProposalPlacement[];
  onName: (label: string) => void;
  onMove: (memberIds: string[], to: string | null) => void;
}) {
  const paths = files.map((f) => f.source_path ?? "");
  const folders = folderChoices(allFiles.map((f) => f.source_path ?? ""));
  return (
    <section className="pp-card pp-block pp-package" aria-label={`New package ${index + 1}`}>
      <div className="pp-block-head">
        <h3>New package {index + 1}</h3>
        {files.length > 0 && (
          <button
            type="button"
            className="pp-cancel"
            onClick={() =>
              onMove(
                files.flatMap((f) => (f.member_id ? [f.member_id] : [])),
                null
              )
            }
          >
            Put its files back
          </button>
        )}
      </div>
      <NameField
        id={`pp-compose-name-${index}`}
        label="Package and folder name"
        value={compose.label}
        editable
        kind="package"
        onChange={onName}
      />
      {folders.length > 0 && (
        <div className="pp-name">
          <label htmlFor={`pp-compose-folder-${index}`}>Add every file under</label>
          <select
            id={`pp-compose-folder-${index}`}
            value=""
            onChange={(event) => {
              const folder = event.target.value;
              if (folder)
                onMove(
                  allFiles.flatMap((f) =>
                    f.member_id && (f.source_path ?? "").startsWith(folder + "/") ? [f.member_id] : []
                  ),
                  compose.key
                );
            }}
          >
            <option value="">—</option>
            {folders.map((folder) => (
              <option key={folder} value={folder}>
                {folder}/
              </option>
            ))}
          </select>
        </div>
      )}
      {files.length === 0 && <p className="pp-note">No files yet.</p>}
      {files.length > 0 && (
        <ul className="pp-adopt" role="list" aria-label="Files">
          {files.map((file) => (
            <li key={file.member_id} className="pp-adopt-row pp-adopt-row--package">
              <span className="pp-check-spacer" aria-hidden="true" />
              <div className="pp-adopt-text">
                <strong>{file.source_path ?? file.source_uri}</strong>
                <small className="pp-lands-at">
                  Lands at: {containerLabel || "(new cell)"}/
                  {composedPath(file.source_path ?? "", paths, compose.label || `new-package-${index + 1}`)}
                </small>
                <button type="button" className="pp-cancel" onClick={() => onMove([file.member_id!], null)}>
                  Put back
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
