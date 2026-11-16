/** Plain-words reading of Container Studio proposals for Matt's review screen (`/proposals`).
 * Pure functions only: no fetch, no React, so the smoke tests load them directly. The server decides who may
 * approve (Matt only); nothing here grants or infers permission.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12. Blocks (one template for every proposal, names Matt types, unticked
 * files; owner 2026-11-16 C1/C4): Claude Code · Opus 5.5 · 2026-11-16.
 */
import type {
  BlockApproval,
  PackageBlock,
  ProposalBlock,
  StudioProposal,
  StudioProposalKind,
  StudioProposalState,
} from "./studio-membership-client";

/** The error fields the review screen reads; `MembershipApiError` carries all of them. */
export interface ProposalErrorLike {
  status?: number;
  code?: string;
  message?: string;
  details?: Record<string, unknown>;
}

const STATE_ORDER: Record<StudioProposalState, number> = {
  pending: 0,
  failed: 1,
  approving: 2,
  approved: 3,
  rejected: 4,
};
export const KIND_LABELS: Record<StudioProposalKind, string> = {
  create_container: "Create container",
  adopt_packages: "Adopt packages",
  edit_membership: "Edit membership",
  reassign_package: "Move package",
  blocks: "Container and packages",
};
export const STATE_LABELS: Record<StudioProposalState, string> = {
  pending: "Waiting for you",
  approving: "Being carried out",
  failed: "Failed, can retry",
  approved: "Approved",
  rejected: "Rejected",
};

const text = (value: unknown): string =>
  typeof value === "string" ? value : "";
const list = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);
const plural = (n: number, one: string, many = `${one}s`) =>
  `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

/** Pending first, then failed (approvable again), approved, rejected; newest first within each. Does not mutate the input. */
export function sortProposals(
  proposals: readonly StudioProposal[],
): StudioProposal[] {
  return [...proposals].sort(
    (a, b) =>
      (STATE_ORDER[a.state] ?? 9) - (STATE_ORDER[b.state] ?? 9) ||
      text(b.proposed_at).localeCompare(text(a.proposed_at)) ||
      a.proposal_id.localeCompare(b.proposal_id),
  );
}

/** How many proposals still wait on Matt (pending or failed). */
export function waitingCount(proposals: readonly StudioProposal[]): number {
  return proposals.filter((p) => p.state === "pending" || p.state === "failed")
    .length;
}

/** One sentence saying what approving would do, from the proposal's own request. */
export function proposalSummary(proposal: StudioProposal): string {
  const request = proposal.request ?? {};
  switch (proposal.kind) {
    case "create_container": {
      const label = text(request.label) || "(no name)";
      return `Create a new, empty container named “${label}”${text(request.basis_enumeration_id) ? ", citing a saved folder listing as its basis" : ""}. No files are adopted or moved.`;
    }
    case "adopt_packages": {
      const extras = changeCounts(request);
      return `Adopt ${plural(list(request.packages).length, "package")} into container ${proposal.target}${extras ? `, with ${extras}` : ""}. Files stay where they are.`;
    }
    case "edit_membership":
      return `Change what container ${proposal.target} holds: ${changeCounts(request) || "no changes listed"}. Excluded files stay where they are.`;
    case "reassign_package":
      return `Move package ${proposal.target} from container ${text(request.source_container_id)} to container ${text(request.target_container_id)}${text(request.reason) ? ` (“${text(request.reason)}”)` : ""}.`;
    case "blocks": {
      const blocks = list(request.blocks) as Array<Record<string, unknown>>;
      const head = blocks[0] ?? {};
      const packages = blocks.length - 1;
      const where = head.mode === "create" ? `a new container “${text(head.label) || "(no name)"}”` : `container ${text(head.container_id)}`;
      return packages
        ? `Adopt ${plural(packages, "package")} into ${where}. Files stay where they are.`
        : `Create ${where}. No files are adopted or moved.`;
    }
    default:
      return `Unknown proposal kind “${String((proposal as { kind?: unknown }).kind)}”.`;
  }
}

/** "2 file decisions and 1 layout edit", or "" when the request has neither. */
export function changeCounts(request: Record<string, unknown>): string {
  const parts = [];
  const decisions = list(request.member_decisions).length,
    edits = list(request.edits).length;
  if (decisions) parts.push(plural(decisions, "file decision"));
  if (edits) parts.push(plural(edits, "layout edit"));
  return parts.join(" and ");
}

/** One membership decision in words. */
export function decisionText(decision: unknown): string {
  const d = (decision ?? {}) as Record<string, unknown>;
  const what = text(d.association_id)
    ? `association ${text(d.association_id)}`
    : `listed file ${text(d.entry_id) || "(unnamed)"}`;
  return `${d.decision === "exclude" ? "Exclude" : "Include"} ${what}`;
}

/** One layout edit in words. */
export function editText(edit: unknown): string {
  const e = (edit ?? {}) as Record<string, unknown>;
  if (e.operation === "remove_package")
    return `Remove package ${text(e.package_id)} from the container`;
  if (e.operation === "set_relative_path")
    return e.path === null || e.path === undefined
      ? `Clear the folder path of association ${text(e.association_id)}`
      : `Put association ${text(e.association_id)} at “${text(e.path)}”`;
  if (e.operation === "create_package")
    return `Make a new package “${text(e.label)}” from ${plural(list(e.member_entry_ids).length, "listed file")}`;
  return `Unknown edit “${text(e.operation)}”`;
}

/** Who proposed it, by the identity prefix the Workbench sign-in assigns. */
export function proposerLabel(subject: string): string {
  if (subject.startsWith("keycloak-sa:")) return "Agent (service account)";
  if (subject.startsWith("authentik-sa:"))
    return "Agent (Authentik service account)";
  if (subject.startsWith("tailscale-device:")) return "Tailnet device";
  if (subject.startsWith("keycloak:")) return "Keycloak sign-in";
  if (subject.startsWith("tailscale:")) return "Tailnet sign-in";
  if (subject === "desktop-owner") return "Desktop owner";
  return "Signed-in user";
}

/** The best message count the detector recorded for a package, labelled for what it actually counts; null when none. */
export function messageCount(
  stats: Record<string, unknown> | null | undefined,
): { label: string; value: number } | null {
  const s = stats ?? {};
  const pick: Array<[string, string]> = [
    ["message_count", "Messages"],
    ["answer_count", "Answers"],
    ["mapping_nodes", "Message nodes"],
  ];
  for (const [key, label] of pick)
    if (typeof s[key] === "number" && Number.isFinite(s[key]))
      return { label, value: s[key] as number };
  return null;
}

/** A failed approve or reject in plain words. Keyed on the server's error code first: a 409 can also be a revision
 * conflict, which leaves the proposal `failed` and approvable again, not "already decided". */
export function proposalErrorText(error: unknown): string {
  const e = (error ?? {}) as ProposalErrorLike;
  const message = text(e.message) || "Container Studio did not say why.";
  const details = e.details ?? {};
  if (e.status === 403)
    return "Only Matt can approve or reject proposals. This sign-in is not Matt's, so nothing was changed.";
  if (e.code === "proposal_decided")
    return `Already decided: ${message}. Nothing was changed.`;
  if (e.status === 404) return "This proposal no longer exists.";
  if (e.code === "create_step_failed") {
    const undone = list(details.rolled_back).map(String).join(", ");
    return `Approval ran, but the “${text(details.step) || "unknown"}” step failed: ${message}.${undone ? ` Undone: ${undone}.` : ""} The proposal is marked failed; you can approve it again after the cause is fixed.`;
  }
  if (e.status === 409)
    return `Approval was refused because something changed since it was proposed: ${message}. The proposal is marked failed; you can approve it again or reject it.`;
  if (e.status === 422) return `The proposal's request is invalid: ${message}.`;
  return e.status
    ? `Container Studio returned ${e.status}: ${message}`
    : message;
}

/** What an approval produced, in words: the created container, the committed revision, the receipt. */
export function approvalResultText(
  result: Record<string, unknown> | null | undefined,
): string {
  const r = result ?? {};
  const parts = [];
  if (text(r.container_id)) parts.push(`container ${text(r.container_id)}`);
  if (typeof r.membership_revision === "number")
    parts.push(`membership revision ${r.membership_revision}`);
  if (text(r.receipt_id)) parts.push(`receipt ${text(r.receipt_id)}`);
  return parts.length ? parts.join(", ") : "no result recorded";
}

/** The review screen's own URL for one proposal (used for links Matt opens on his phone). */
export function proposalHref(id: string): string {
  return `/proposals/${encodeURIComponent(id)}`;
}

/** The proposal ID from a `/proposals/<id>` path; "" on the list. */
export function proposalIdFromPath(pathname: string): string {
  const match = /^\/proposals\/([^/]+)\/?$/.exec(pathname);
  if (!match) return "";
  try {
    return decodeURIComponent(match[1]);
  } catch {
    return "";
  }
}

/** Query key root for proposal reads; under the Studio root so Studio invalidations refresh it too. */
export const PROPOSALS_KEY = ["studio", "proposals"] as const;

/** A local date and time, or the raw value when it does not parse. */
export function formatWhen(value: string | null | undefined): string {
  if (!value) return "time not recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

/** A failed read in plain words, with the server's own reason (any error carrying a numeric `status`). */
export function readErrorText(error: unknown): string {
  const e = (error ?? {}) as ProposalErrorLike;
  if (typeof e.status === "number" && e.status > 0) return `Container Studio returned ${e.status}: ${text(e.message) || "no reason given"}`;
  return text(e.message) ? `Container Studio could not be reached: ${text(e.message)}` : "Container Studio could not be reached.";
}

/** What Approve sends for an adoption Matt narrowed: the pinned packages he kept, in proposal order; undefined when he
 * kept them all (approve as proposed). Owner, 2026-11-13 02:17: "the point in the check boxes is to be able to modify
 * and approve". The server only narrows: it refuses a package the proposal does not pin, and an empty subset. */
export function approveSelection(pinned: readonly string[], unticked: readonly string[]): { packages: string[] } | undefined {
  if (!unticked.length) return undefined;
  const dropped = new Set(unticked);
  return { packages: pinned.filter((id) => !dropped.has(id)) };
}

/** What Matt changed on the page, block by block: the names he typed, the packages and files he unticked.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (owner C1: "Just add more blocks to it"). */
export interface BlockEdits {
  container?: string;
  packages: Record<string, { label?: string; adopt?: boolean; excluded?: string[] }>;
}
export const NO_EDITS: BlockEdits = { packages: {} };

/** The proposal's blocks: the server's `blocks`, or (an older server) blocks read from the request. Pure. */
export function proposalBlocks(proposal: StudioProposal): ProposalBlock[] {
  if (Array.isArray(proposal.blocks) && proposal.blocks.length) return proposal.blocks;
  const r = proposal.request ?? {};
  if (proposal.kind === "create_container")
    return [{ block: "container", mode: "create", label: text(r.label), basis_enumeration_id: text(r.basis_enumeration_id) || null }];
  if (proposal.kind === "adopt_packages")
    return [
      { block: "container", mode: "existing", container_id: proposal.target, expected_membership_revision: typeof r.expected_membership_revision === "number" ? r.expected_membership_revision : null },
      ...list(r.packages).map((pin) => {
        const p = (pin ?? {}) as Record<string, unknown>;
        return { block: "package" as const, proposal_id: text(p.proposal_id), proposal_revision: text(p.proposal_revision) };
      }),
    ];
  return [{ block: "change", kind: proposal.kind, target: proposal.target, request: r }];
}

/** Whether Matt can type names and untick single files on this proposal (block proposals only; older adoptions keep
 * their package checkboxes). Pure. */
export function namesEditable(proposal: StudioProposal): boolean {
  return proposal.kind === "blocks";
}

/** The package blocks Matt is keeping, and how many there are in all. Pure. */
export function keptPackages(blocks: readonly ProposalBlock[], edits: BlockEdits): { kept: string[]; total: number } {
  const ids = blocks.filter((b): b is PackageBlock => b.block === "package").map((b) => b.proposal_id);
  return { kept: ids.filter((id) => edits.packages[id]?.adopt !== false), total: ids.length };
}

/** What Approve sends: for a block proposal only what Matt changed (names typed, packages and files unticked); for an
 * older adoption the packages he kept; undefined when nothing changed (approve as proposed). Pure. */
export function approvalBody(proposal: StudioProposal, edits: BlockEdits): { packages: string[] } | { blocks: BlockApproval[] } | undefined {
  const blocks = proposalBlocks(proposal);
  if (proposal.kind === "adopt_packages") {
    const { kept, total } = keptPackages(blocks, edits);
    const pinned = blocks.filter((b): b is PackageBlock => b.block === "package").map((b) => b.proposal_id);
    return kept.length === total ? undefined : approveSelection(pinned, pinned.filter((id) => !kept.includes(id)));
  }
  if (proposal.kind !== "blocks") return undefined;
  const out: BlockApproval[] = [];
  const head = blocks[0];
  if (head?.block === "container" && head.mode === "create" && edits.container !== undefined && edits.container !== (head.label ?? ""))
    out.push({ block: "container", label: edits.container });
  for (const b of blocks) {
    if (b.block !== "package") continue;
    const e = edits.packages[b.proposal_id];
    if (!e) continue;
    const item: Extract<BlockApproval, { block: "package" }> = { block: "package", proposal_id: b.proposal_id };
    if (e.label !== undefined && e.label !== (b.label ?? "")) item.label = e.label;
    if (e.adopt === false) item.adopt = false;
    if (e.excluded?.length) item.exclude_member_ids = [...e.excluded].sort();
    if (Object.keys(item).length > 2) out.push(item);
  }
  return out.length ? { blocks: out } : undefined;
}

/** Where a file lands once Matt renames its package: the server computed `path` with the proposed name as the first
 * folder; a typed name replaces that folder. Pure. */
export function landingPath(path: string | null | undefined, proposedName: string | null | undefined, typedName: string | undefined): string | null {
  if (!path) return null;
  if (typedName === undefined || !proposedName || typedName === proposedName) return path;
  return path.startsWith(proposedName + "/") ? `${typedName}/${path.slice(proposedName.length + 1)}` : path;
}

/** Why a typed package/folder name would be refused, in words, or null when it is usable (the server checks again). Pure. */
export function nameProblem(name: string | undefined, kind: "container" | "package"): string | null {
  if (name === undefined) return null;
  const n = name.trim();
  if (!n) return "Type a name.";
  if (kind === "container") return n.length > 512 ? "Up to 512 characters." : null;
  if (n.length > 200) return "Up to 200 characters.";
  if (/[/\\:]/.test(n) || [...n].some((c) => c.charCodeAt(0) < 32)) return "No slashes, colons or control characters.";
  if (n === "." || n === ".." || n === ".propria") return "Not a usable folder name.";
  return null;
}

/** The Approve button's words: "Approve", or "Approve 1 of 2" when Matt kept part of an adoption. */
export function approveLabel(kept: number, total: number): string {
  return kept < total ? `Approve ${kept} of ${total}` : "Approve";
}
