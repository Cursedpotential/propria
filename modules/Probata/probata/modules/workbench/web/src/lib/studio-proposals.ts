/** Plain-words reading of Container Studio proposals for Matt's review screen (`/proposals`).
 * Pure functions only: no fetch, no React, so the smoke tests load them directly. The server decides who may
 * approve (Matt only); nothing here grants or infers permission.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12.
 */
import type {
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
  approved: 2,
  rejected: 3,
};
export const KIND_LABELS: Record<StudioProposalKind, string> = {
  create_container: "Create container",
  adopt_packages: "Adopt packages",
  edit_membership: "Edit membership",
  reassign_package: "Move package",
};
export const STATE_LABELS: Record<StudioProposalState, string> = {
  pending: "Waiting for you",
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

/** One line of the adoption review: a ZIP (one checkbox for the whole archive, its conversations listed under it), a
 * loose package (its own checkbox), or a conversation inside a ZIP (listed and previewable, no checkbox of its own).
 * Owner, 2026-11-12 23:25: "zip would be a zip level checkbox". */
export interface AdoptionRow {
  id: string;
  kind: "zip" | "package" | "conversation";
  label: string;
  /** The packages this row adopts: every package from the ZIP, or the one package. */
  packageIds: string[];
  /** The package and ZIP entry the preview opens; for a ZIP, the first package with the whole archive listed. */
  previewPackageId: string;
  previewEntry?: string;
  candidate?: { title: string | null; kind: string | null; platform: string | null; source_uri: string | null; record_pointer: string | null; members?: Array<{ path: string }>; stats?: Record<string, unknown> };
  subRows?: AdoptionRow[];
}

/** Group an adoption's pinned packages: packages naming a record inside the same ZIP share one ZIP row; others stand alone.
 * Inputs: pinned package IDs in proposal order and the candidates read so far (missing ones become plain package rows).
 * Output: rows in proposal order of first appearance. Pure. */
export function adoptionRows(packageIds: readonly string[], candidates: ReadonlyMap<string, AdoptionRow["candidate"] | undefined>): AdoptionRow[] {
  const rows: AdoptionRow[] = [];
  const zips = new Map<string, AdoptionRow>();
  for (const id of packageIds) {
    const c = candidates.get(id);
    const pointer = c?.record_pointer ?? "";
    const archive = pointer.startsWith("zip:/") ? c?.source_uri ?? c?.members?.[0]?.path ?? "" : "";
    const label = c?.title || id;
    if (!archive) {
      rows.push({ id: `package:${id}`, kind: "package", label, packageIds: [id], previewPackageId: id, candidate: c });
      continue;
    }
    let zip = zips.get(archive);
    if (!zip) {
      const name = decodeURIComponent(archive.split("/").at(-1) || archive);
      zip = { id: `zip:${archive}`, kind: "zip", label: name, packageIds: [], previewPackageId: id, subRows: [] };
      zips.set(archive, zip);
      rows.push(zip);
    }
    zip.packageIds.push(id);
    zip.subRows!.push({ id: `conversation:${id}`, kind: "conversation", label, packageIds: [id], previewPackageId: id,
      previewEntry: pointer.slice("zip:/".length), candidate: c });
  }
  return rows;
}

/** What Approve sends for an adoption Matt narrowed: the pinned packages he kept, in proposal order; undefined when he
 * kept them all (approve as proposed). Owner, 2026-11-13 02:17: "the point in the check boxes is to be able to modify
 * and approve". The server only narrows: it refuses a package the proposal does not pin, and an empty subset. */
export function approveSelection(pinned: readonly string[], unticked: readonly string[]): { packages: string[] } | undefined {
  if (!unticked.length) return undefined;
  const dropped = new Set(unticked);
  return { packages: pinned.filter((id) => !dropped.has(id)) };
}

/** The Approve button's words: "Approve", or "Approve 1 of 2" when Matt kept part of an adoption. */
export function approveLabel(kept: number, total: number): string {
  return kept < total ? `Approve ${kept} of ${total}` : "Approve";
}
