/** The one template every proposal is shown with: its blocks, top to bottom (owner, 2026-11-16 00:22, C1: "Just add
 * more blocks to it. Do it block based ... if you got two packages, we'll show both packages. Just add another
 * another block."; 00:02: the approval page "needs to be a template itself. You shouldn't have to make it every time").
 * Blocks: the container (a new one, with its name, or an existing one), one block per package (its name, its files
 * with a checkbox each and where they land, and a preview), and for older edit/move proposals a change block.
 * Reads: each package's candidate, its current fingerprint, the container head, and file previews. Writes: none; the
 * names Matt types and what he unticks go up through `onEdits`, and Approve sends them.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16.
 */
import { useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Eye } from "lucide-react";
import { StudioFileViewer, packageSource } from "@/components/studio/package-view";
import {
  membershipApi,
  proposalApi,
  type ContainerBlock,
  type PackageBlock,
  type ProposalBlock,
  type StudioProposal,
} from "@/lib/studio-membership-client";
import { landingPath, messageCount, nameProblem, namesEditable, proposalBlocks, type BlockEdits } from "@/lib/studio-proposals";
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
  const open = proposal.state === "pending" || proposal.state === "failed" || proposal.state === "approving";
  const names = open && namesEditable(proposal);
  const packages = open && (proposal.kind === "blocks" || proposal.kind === "adopt_packages");
  const first = blocks[0];
  const container = first && first.block === "container" ? first : null;
  return (
    <div className="pp-blocks">
      {blocks.map((block, index) => {
        if (block.block === "container")
          return (
            <ContainerBlockCard key="container" block={block} editable={names} value={edits.container}
              onChange={(value) => onEdits({ ...edits, container: value })} />
          );
        if (block.block === "package") {
          const own = edits.packages[block.proposal_id] ?? {};
          return (
            <PackageBlockCard key={block.proposal_id} block={block} index={index}
              containerLabel={container?.mode === "create" ? (edits.container ?? container.label ?? "") : container?.container_id ?? ""}
              nameEditable={names} adoptEditable={packages} filesEditable={names} edit={own}
              onChange={(next) => onEdits({ ...edits, packages: { ...edits.packages, [block.proposal_id]: next } })} />
          );
        }
        return <div key={`change-${index}`}>{change(block)}</div>;
      })}
      {proposal.placement_error && (
        <p className="pp-error" role="alert">Where these files would land could not be worked out: {proposal.placement_error}</p>
      )}
    </div>
  );
}

function NameField({ id, label, value, editable, kind, onChange }: {
  id: string; label: string; value: string; editable: boolean; kind: "container" | "package"; onChange: (value: string) => void;
}) {
  const problem = editable ? nameProblem(value, kind) : null;
  if (!editable) return <Fields rows={[[label, value || "(no name)"]]} />;
  return (
    <div className="pp-name">
      <label htmlFor={id}>{label}</label>
      <input id={id} type="text" value={value} spellCheck={false} autoComplete="off" aria-invalid={!!problem}
        onChange={(event) => onChange(event.target.value)} />
      {problem && <small className="pp-error" role="alert">{problem}</small>}
    </div>
  );
}

function ContainerBlockCard({ block, editable, value, onChange }: {
  block: ContainerBlock; editable: boolean; value: string | undefined; onChange: (value: string) => void;
}) {
  const basis = block.basis_enumeration_id ?? "";
  const listing = useQuery({
    queryKey: ["studio", "enumeration", basis, "first"],
    queryFn: ({ signal }) => membershipApi.enumerationPage(basis, { limit: 1 }, signal),
    enabled: !!basis,
    retry: false,
  });
  if (block.mode === "existing")
    return <ContainerCard id={block.container_id ?? ""} title="Into this container" expectedRevision={block.expected_membership_revision ?? undefined} />;
  return (
    <section className="pp-card pp-block" aria-label="New container">
      <h3>New container</h3>
      <NameField id="pp-container-name" label="Container name" value={value ?? block.label ?? ""} editable={editable}
        kind="container" onChange={onChange} />
      {basis && (
        <Fields rows={[["Basis", <code key="b">{basis}</code>],
          ...(listing.data ? [["Listed folder", <code key="f">{listing.data.scope.root_id}/{listing.data.scope.subpath || ""}</code>] as [string, ReactNode],
            ["Entries", listing.data.count.toLocaleString()] as [string, ReactNode]] : [])]} />
      )}
      {basis && listing.isError && <ReadError what="the saved folder listing" error={listing.error} />}
    </section>
  );
}

function PackageBlockCard({ block, index, containerLabel, nameEditable, adoptEditable, filesEditable, edit, onChange }: {
  block: PackageBlock;
  index: number;
  containerLabel: string;
  nameEditable: boolean;
  adoptEditable: boolean;
  filesEditable: boolean;
  edit: { label?: string; adopt?: boolean; excluded?: string[] };
  onChange: (next: { label?: string; adopt?: boolean; excluded?: string[] }) => void;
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
  const source = useMemo(() => packageSource(id, { archives: true }), [id]);
  const c = candidate.data;
  const proposedName = block.label ?? "";
  const name = edit.label ?? proposedName;
  const adopting = edit.adopt !== false;
  const excluded = new Set(edit.excluded ?? []);
  const files = block.files ?? [];
  const count = messageCount(c?.stats);
  const detail = [c?.kind?.replaceAll("_", " "), c?.platform, c?.format,
    count ? `${count.value.toLocaleString()} ${count.label.toLowerCase()}` : null].filter(Boolean).join(" · ");
  const toggleFile = (memberId: string) => {
    const next = new Set(excluded);
    if (next.has(memberId)) next.delete(memberId); else next.add(memberId);
    onChange({ ...edit, excluded: [...next] });
  };
  return (
    <section className={"pp-card pp-block pp-package" + (adopting ? "" : " pp-block--off")} aria-label={`Package ${id}`}>
      <div className="pp-block-head">
        {adoptEditable ? (
          <input type="checkbox" className="pp-check" checked={adopting} aria-label={`Adopt package ${name || id}`}
            onChange={() => onChange({ ...edit, adopt: !adopting })} />
        ) : null}
        <h3>{c?.title || c?.group_key || id}</h3>
        <button type="button" className="pp-preview-button" aria-pressed={previewing} onClick={() => setPreviewing(!previewing)}>
          <Eye size={16} aria-hidden="true" />
          Preview
        </button>
      </div>
      {detail && <p className="pp-note">{detail}</p>}
      {(nameEditable || proposedName) && (
        <NameField id={`pp-package-name-${index}`} label="Package and folder name" value={name} editable={nameEditable && adopting}
          kind="package" onChange={(value) => onChange({ ...edit, label: value })} />
      )}
      {candidate.isError && <ReadError what={`package ${id}`} error={candidate.error} />}
      {c?.adopted_into && <p className="pp-warn">Already adopted into container {c.adopted_into}.</p>}
      {current.data && current.data.proposal_revision !== block.proposal_revision && (
        <p className="pp-warn" role="status">
          This package changed after it was proposed (fingerprint now <code>{current.data.proposal_revision}</code>). Approving is
          expected to be refused for it.
        </p>
      )}
      {files.length > 0 && (
        <ul className="pp-adopt" role="list" aria-label="Files">
          {files.map((file) => {
            const key = file.member_id ?? file.source_uri ?? file.source_path ?? "";
            const ticked = adopting && !excluded.has(file.member_id ?? "");
            const path = landingPath(file.container_relative_path, proposedName, edit.label);
            return (
              <li key={key} className="pp-adopt-row pp-adopt-row--package">
                <div className="pp-adopt-cell pp-adopt-cell--select">
                  {filesEditable && file.member_id ? (
                    <input type="checkbox" className="pp-check" checked={ticked} disabled={!adopting}
                      aria-label={`Adopt file ${file.source_path ?? key}`} onChange={() => toggleFile(file.member_id!)} />
                  ) : <span className="pp-check-spacer" aria-hidden="true" />}
                </div>
                <div className="pp-adopt-text">
                  <strong>{file.source_path ?? file.source_uri ?? key}</strong>
                  <small className="pp-lands-at">
                    {ticked ? <>Lands at: {containerLabel || "(new container)"}/{path ?? "(no safe path)"}</> : "Not adopted"}
                  </small>
                  {ticked && file.collisions.map((other, i) => (
                    <small key={i} className="pp-error" role="alert">
                      {other.source_path ?? other.source_uri} ({other.package_id}{other.already_in_container ? ", already in the container" : ""}) would
                      land at the same path; placement refuses it until one is renamed.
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
          <StudioFileViewer source={source} title={name || c?.title || id} subtitle={c?.source_uri ?? undefined}
            onClose={() => setPreviewing(false)} />
        </div>
      )}
      <Fields rows={[["Package ID", <code key="id">{id}</code>], ["Pinned fingerprint", <code key="p">{block.proposal_revision || "none"}</code>]]} />
    </section>
  );
}
