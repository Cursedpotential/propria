/** Plain-words reading of Cell Studio proposals for Matt's review screen (`/proposals`).
 * Pure functions only: no fetch, no React, so the smoke tests load them directly. The server decides who may
 * approve (Matt only); nothing here grants or infers permission.
 * Byline: Claude Code · Opus 5.5 · 2026-11-12. Blocks (one template for every proposal, names Matt types, unticked
 * files; owner 2026-11-16 C1/C4): Claude Code · Opus 5.5 · 2026-11-16. Name template gaps, the name guard (A-Z a-z 0-9 _ -),
 * rename proposals and resource-file exemptions: Claude Code · Opus 5.5 · 2026-11-16 (task studio).
 */
import type {
  BlockApproval,
  PackageBlock,
  ProposalBlock,
  SelectionBlock,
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
  create_container: "Create cell",
  adopt_packages: "Adopt packages",
  edit_membership: "Edit membership",
  reassign_package: "Move package",
  blocks: "Cell and packages",
  rename: "Rename",
};
export const STATE_LABELS: Record<StudioProposalState, string> = {
  pending: "Waiting for you",
  approving: "Being carried out",
  failed: "Failed",
  approved: "Approved",
  rejected: "Rejected",
};

const text = (value: unknown): string => (typeof value === "string" ? value : "");
const list = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);
const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

/** Pending first, then failed (approvable again), approved, rejected; newest first within each. Does not mutate the input. */
export function sortProposals(proposals: readonly StudioProposal[]): StudioProposal[] {
  return [...proposals].sort(
    (a, b) =>
      (STATE_ORDER[a.state] ?? 9) - (STATE_ORDER[b.state] ?? 9) ||
      text(b.proposed_at).localeCompare(text(a.proposed_at)) ||
      a.proposal_id.localeCompare(b.proposal_id)
  );
}

/** How many proposals still need a decision. Failed attempts stay in history. */
export function waitingCount(proposals: readonly StudioProposal[]): number {
  return proposals.filter((p) => p.state === "pending").length;
}

/** One sentence saying what approving would do, from the proposal's own request. */
export function proposalFailure(proposal: StudioProposal): string {
  const error = proposal.error;
  if (proposal.state !== "failed") return "";
  if (error?.step === "move" && error.code === "move_not_started")
    return "This approval added the Package listing, but the file move didn’t start. Check the current Cell before submitting again.";
  if (error?.code === "stale_membership_revision")
    return "Packages added. Placement stopped because Cell membership changed. Review the current Cell.";
  if (error?.code === "workflow_unavailable")
    return "The workflow did not return a result. Check Activity before submitting again.";
  return text(error?.message).replace(/ ?Approve again to retry\.$/, "") || "Approval failed.";
}

export function canEditProposal(proposal: StudioProposal) {
  return proposal.state === "pending" || (proposal.state === "failed" && proposal.error?.step !== "move");
}

export function proposalSummary(
  proposal: StudioProposal,
  cellName?: (id: string) => string | null | undefined
): string {
  const request = proposal.request ?? {};
  const cell = (id: string) => cellName?.(id) || (cellName ? "the destination Cell" : `Cell ${id}`);
  switch (proposal.kind) {
    case "create_container": {
      const label = text(request.label) || "(no name)";
      return `Create a new, empty cell named “${label}”${text(request.basis_enumeration_id) ? ", citing a saved folder listing as its basis" : ""}. No files are adopted or moved.`;
    }
    case "adopt_packages": {
      const extras = changeCounts(request);
      return `Place ${plural(list(request.packages).length, "Package")} in ${cell(proposal.target)}${extras ? `, with ${extras}` : ""}.`;
    }
    case "edit_membership":
      return `Change what ${cell(proposal.target)} holds: ${changeCounts(request) || "no changes listed"}. Excluded files stay where they are.`;
    case "reassign_package":
      return `Move Package ${proposal.target} from ${cell(text(request.source_container_id))} to ${cell(text(request.target_container_id))}${text(request.reason) ? ` (“${text(request.reason)}”)` : ""}.`;
    case "blocks": {
      const blocks = list(request.blocks) as Array<Record<string, unknown>>;
      const head = blocks[0] ?? {};
      const packages = blocks.length - 1;
      const where =
        head.mode === "create" ? `a new Cell “${text(head.label) || "(no name)"}”` : cell(text(head.container_id));
      return packages
        ? `Place ${packages === 1 && text(blocks[1].label) ? text(blocks[1].label) : plural(packages, "Package")} in ${where}.`
        : `Create ${where}. No files are adopted or moved.`;
    }
    case "rename": {
      const parts = [
        text(request.container_label) ? `name cell ${proposal.target} “${text(request.container_label)}”` : "",
        list(request.packages).length ? `rename ${plural(list(request.packages).length, "package folder")}` : "",
      ].filter(Boolean);
      return `${parts.join(" and ").replace(/^./, (c) => c.toUpperCase()) || "Rename nothing"}. File names stay as they are; no file moves.`;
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
  if (e.operation === "remove_package") return `Remove package ${text(e.package_id)} from the cell`;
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
  if (subject.startsWith("authentik-sa:")) return "Agent (Authentik service account)";
  if (subject.startsWith("tailscale-device:")) return "Tailnet device";
  if (subject.startsWith("keycloak:")) return "Owner sign-in";
  if (subject.startsWith("tailscale:")) return "Tailnet sign-in";
  if (subject === "desktop-owner") return "Desktop owner";
  return "Signed-in user";
}

/** The best message count the detector recorded for a package, labelled for what it actually counts; null when none. */
export function messageCount(
  stats: Record<string, unknown> | null | undefined
): { label: string; value: number } | null {
  const s = stats ?? {};
  const pick: Array<[string, string]> = [
    ["message_count", "Messages"],
    ["answer_count", "Answers"],
    ["mapping_nodes", "Message nodes"],
  ];
  for (const [key, label] of pick)
    if (typeof s[key] === "number" && Number.isFinite(s[key])) return { label, value: s[key] as number };
  return null;
}

/** A failed approve or reject in plain words. Keyed on the server's error code first: a 409 can also be a revision
 * conflict, which leaves the proposal `failed` and approvable again, not "already decided". */
export function proposalErrorText(error: unknown): string {
  const e = (error ?? {}) as ProposalErrorLike;
  const message = text(e.message) || "Cell Studio did not say why.";
  const details = e.details ?? {};
  if (e.status === 403)
    return "Only Matt can approve or reject proposals. This sign-in is not Matt's, so nothing was changed.";
  if (e.code === "proposal_decided") return `Already decided: ${message}. Nothing was changed.`;
  if (e.status === 404) return "This proposal no longer exists.";
  if (e.code === "create_step_failed") {
    const undone = list(details.rolled_back).map(String).join(", ");
    return `Approval ran, but the “${text(details.step) || "unknown"}” step failed: ${message}.${undone ? ` Undone: ${undone}.` : ""} The proposal is marked failed; you can approve it again after the cause is fixed.`;
  }
  if (e.status === 409)
    return `Approval was refused because something changed since it was proposed: ${message}. The proposal is marked failed; you can approve it again or reject it.`;
  if (e.status === 422) return `The proposal's request is invalid: ${message}.`;
  return e.status ? `Cell Studio returned ${e.status}: ${message}` : message;
}

/** What an approval produced, in words: the created cell, the committed revision, the receipt. */
export function approvalResultText(result: Record<string, unknown> | null | undefined): string {
  const r = result ?? {};
  const parts = [];
  if (text(r.container_id)) parts.push(`cell ${text(r.container_id)}`);
  if (typeof r.membership_revision === "number") parts.push(`membership revision ${r.membership_revision}`);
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
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

/** A failed read in plain words, with the server's own reason (any error carrying a numeric `status`). */
export function readErrorText(error: unknown): string {
  const e = (error ?? {}) as ProposalErrorLike;
  if (typeof e.status === "number" && e.status > 0)
    return `Cell Studio returned ${e.status}: ${text(e.message) || "no reason given"}`;
  return text(e.message) ? `Cell Studio could not be reached: ${text(e.message)}` : "Cell Studio could not be reached.";
}

/** What Approve sends for an adoption Matt narrowed: the pinned packages he kept, in proposal order; undefined when he
 * kept them all (approve as proposed). Owner, 2026-11-13 02:17: "the point in the check boxes is to be able to modify
 * and approve". The server only narrows: it refuses a package the proposal does not pin, and an empty subset. */
export function approveSelection(
  pinned: readonly string[],
  unticked: readonly string[]
): { packages: string[] } | undefined {
  if (!unticked.length) return undefined;
  const dropped = new Set(unticked);
  return { packages: pinned.filter((id) => !dropped.has(id)) };
}

/** What Matt changed on the page, block by block: the names he typed, the packages and files he unticked.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (owner C1: "Just add more blocks to it"). */
export interface BlockEdits {
  container?: string;
  /** Keyed by a candidate's `proposal_id` or a selection block's `selection_id`; `package_format` is the package type
   * Matt chose (2026-11-21). */
  packages: Record<string, { label?: string; adopt?: boolean; excluded?: string[]; package_format?: string }>;
  /** New packages Matt makes at approval (split, merge, whole export, higher folder), in the order he added them. */
  composes?: Array<{ key: string; label: string }>;
  /** File key -> the new package (compose key) it moves to; it leaves its candidate. */
  moved?: Record<string, string>;
}
export const NO_EDITS: BlockEdits = { packages: {} };

/** Folders that, by name alone, hold what every file beside them depends on; the same list as
 * `membership.DEPENDENT_FOLDERS`. Generic content names (photos, media, files ...) are not here (S5b). */
const DEPENDENT_FOLDERS = new Set(["attachments", ".derived"]);
/** Media folders inside a thread folder: they bind only to the message files beside them (`membership.THREAD_MEDIA_FOLDERS`). */
const THREAD_MEDIA_FOLDERS = new Set([
  "photos",
  "videos",
  "audio",
  "gifs",
  "files",
  "images",
  "stickers",
  "media",
  "voice_messages",
]);
const MESSAGE_FILE = /^messages?[_-]?\d*\.(?:json|html?)$/i;
const ARCHIVE_SUFFIXES = [".tar.gz", ".tgz", ".zip", ".tar", ".7z", ".rar"];

/** An archive's name without its suffix (`mydata~1.zip` -> `mydata~1`), or null for a non-archive. */
function archiveStem(name: string): string | null {
  const suffix = ARCHIVE_SUFFIXES.find((s) => name.toLowerCase().endsWith(s));
  return suffix ? name.slice(0, -suffix.length) : null;
}

/** Files that depend on each other and must stay in one package; the same rules as `membership.dependency_groups`.
 * HARD RULES (owner 2026-11-16 02:05, docs/OWNER-RULES.md top): never split a file; never rip apart a dependent file
 * structure (a file and the folders that depend on it stay in the same package). (a) A folder beside a file named
 * after the file's stem binds to that file, except an archive's extracted copy (`mydata~1.zip` beside `mydata~1/`, a
 * second representation, not a dependency); (b) `attachments/` and `.derived/` bind to every file beside them;
 * (c) a media folder binds only to the message files beside it. Pure. Narrowed in S5b, Claude Code · Opus 5.5 ·
 * 2026-11-16. */
export function dependencyGroups(paths: readonly string[]): string[][] {
  const files = [...new Set(paths.map((p) => p.replace(/^\/+|\/+$/g, "")).filter(Boolean))].sort();
  const parent = new Map(files.map((p) => [p, p]));
  const find = (p: string): string => {
    let r = p;
    while (parent.get(r) !== r) r = parent.get(r)!;
    parent.set(p, r);
    return r;
  };
  const union = (a: string, b: string) => {
    const ra = find(a),
      rb = find(b);
    if (ra !== rb) parent.set(rb, ra);
  };
  const byDir = new Map<string, string[]>();
  const under = new Map<string, { dir: string; folder: string; files: string[] }>();
  for (const path of files) {
    const parts = path.split("/");
    const dir = parts.slice(0, -1).join("/");
    byDir.set(dir, [...(byDir.get(dir) ?? []), path]);
    for (let depth = 0; depth < parts.length - 1; depth++) {
      const key = parts.slice(0, depth).join("/") + "\u0000" + parts[depth];
      const entry = under.get(key) ?? { dir: parts.slice(0, depth).join("/"), folder: parts[depth], files: [] };
      entry.files.push(path);
      under.set(key, entry);
    }
  }
  for (const { dir, folder, files: below } of under.values()) {
    // Resource files are never bound (`membership.dependency_groups`, task studio).
    const beside = (byDir.get(dir) ?? []).filter((p) => !isResource(p));
    const low = folder.toLowerCase();
    for (const path of beside) {
      const name = path.split("/").at(-1) ?? "";
      const stem = name.startsWith(".") ? name : name.split(".")[0];
      const bound = DEPENDENT_FOLDERS.has(low)
        ? true
        : THREAD_MEDIA_FOLDERS.has(low)
          ? MESSAGE_FILE.test(name)
          : archiveStem(name) === folder
            ? false
            : !!stem && (folder === stem || [".", "_", " ", "-"].some((sep) => folder.startsWith(stem + sep)));
      if (bound) for (const other of below) union(path, other);
    }
  }
  const groups = new Map<string, string[]>();
  for (const path of files) groups.set(find(path), [...(groups.get(find(path)) ?? []), path]);
  return [...groups.values()].filter((g) => g.length > 1);
}

/** Where every file of the proposal ends up under Matt's edits: package name (candidate or new) or null (not
 * adopted). Keyed by file key. Pure. */
export function fileHomes(
  blocks: readonly ProposalBlock[],
  edits: BlockEdits
): Map<string, { home: string | null; path: string; uri: string }> {
  const composes = new Map((edits.composes ?? []).map((c, i) => [c.key, c.label || `new package ${i + 1}`]));
  const out = new Map<string, { home: string | null; path: string; uri: string }>();
  for (const b of blocks) {
    if (b.block !== "package" && b.block !== "selection") continue;
    const id = blockId(b);
    const e = edits.packages[id] ?? {};
    const name = e.label ?? b.label ?? id;
    for (const f of b.files ?? []) {
      if (!f.member_id) continue;
      const to = edits.moved?.[f.member_id];
      const home =
        to && composes.has(to)
          ? `new:${composes.get(to)}`
          : e.adopt === false || e.excluded?.includes(f.member_id)
            ? null
            : `pkg:${name}`;
      out.set(f.member_id, { home, path: f.source_path ?? "", uri: f.source_uri ?? f.member_id });
    }
  }
  return out;
}

/** The key of a package-like block: a candidate's `proposal_id`, a selection's `selection_id`. Pure. */
export function blockId(block: PackageBlock | SelectionBlock): string {
  return block.block === "selection" ? block.selection_id : block.proposal_id;
}

/** The page's own check of the two HARD RULES before Approve: a refusal in words, or null. The server checks again.
 * (1) never split a file: one file stays whole in one package; (2) never rip apart a dependent file structure. Pure. */
export function boundaryProblem(blocks: readonly ProposalBlock[], edits: BlockEdits): string | null {
  const homes = fileHomes(blocks, edits);
  const byUri = new Map<string, string>();
  for (const { home, path, uri } of homes.values()) {
    if (!home) continue;
    const seen = byUri.get(uri);
    if (seen && seen !== home) return `One file would be in two packages: ${path}. A file stays whole in one package.`;
    byUri.set(uri, home);
  }
  const byPath = new Map([...homes.values()].map((h) => [h.path.replace(/^\/+|\/+$/g, ""), h.home]));
  for (const group of dependencyGroups([...byPath.keys()])) {
    const placed = group.map((p) => byPath.get(p) ?? null);
    const named = new Set(placed.filter(Boolean));
    if (!named.size) continue;
    if (named.size > 1 || placed.includes(null))
      return `These files depend on each other and must stay in one package: ${group.slice(0, 6).join(", ")}${group.length > 6 ? " …" : ""}.`;
  }
  return null;
}

/** Where a file of a new package lands: the package's name as its folder, then the path below the files' common folder
 * (the same rule as `membership.container_path` with a folder). Pure. */
export function composedPath(path: string, allPaths: readonly string[], name: string): string {
  const parts = path.split("/").filter(Boolean);
  const files = [...new Set(allPaths.filter(Boolean))].sort();
  if (files.length <= 1 || !files.includes(path)) return `${name}/${parts.at(-1) ?? path}`;
  const dirs = files.map((f) => f.split("/").filter(Boolean).slice(0, -1));
  let common = 0;
  while (dirs.every((d) => d.length > common && d[common] === dirs[0][common])) common++;
  return [name, ...parts.slice(common)].join("/");
}

/** Every folder above the proposal's files, for "add everything under this folder" to a new package. Pure. */
export function folderChoices(paths: readonly string[]): string[] {
  const out = new Set<string>();
  for (const p of paths) {
    const parts = p.split("/").filter(Boolean);
    for (let i = 1; i < parts.length; i++) out.add(parts.slice(0, i).join("/"));
  }
  return [...out].sort();
}

/** The proposal's blocks: the server's `blocks`, or (an older server) blocks read from the request. Pure. */
export function proposalBlocks(proposal: StudioProposal): ProposalBlock[] {
  if (Array.isArray(proposal.blocks) && proposal.blocks.length) return proposal.blocks;
  const r = proposal.request ?? {};
  if (proposal.kind === "create_container")
    return [
      {
        block: "container",
        mode: "create",
        label: text(r.label),
        basis_enumeration_id: text(r.basis_enumeration_id) || null,
      },
    ];
  if (proposal.kind === "adopt_packages")
    return [
      {
        block: "container",
        mode: "existing",
        container_id: proposal.target,
        expected_membership_revision:
          typeof r.expected_membership_revision === "number" ? r.expected_membership_revision : null,
      },
      ...list(r.packages).map((pin) => {
        const p = (pin ?? {}) as Record<string, unknown>;
        return {
          block: "package" as const,
          proposal_id: text(p.proposal_id),
          proposal_revision: text(p.proposal_revision),
        };
      }),
    ];
  return [{ block: "change", kind: proposal.kind, target: proposal.target, request: r }];
}

/** Whether Matt can type names and untick single files on this proposal (block proposals only; older adoptions keep
 * their package checkboxes). Pure. */
export function namesEditable(proposal: StudioProposal): boolean {
  return proposal.kind === "blocks" || proposal.kind === "rename";
}

/** The package blocks Matt is keeping, and how many there are in all. Pure. */
export function keptPackages(blocks: readonly ProposalBlock[], edits: BlockEdits): { kept: string[]; total: number } {
  const ids = blocks.filter((b): b is PackageBlock => b.block === "package").map((b) => b.proposal_id);
  return { kept: ids.filter((id) => edits.packages[id]?.adopt !== false), total: ids.length };
}

/** What Approve sends: for a block proposal only what Matt changed (names typed, packages and files unticked); for an
 * older adoption the packages he kept; undefined when nothing changed (approve as proposed). Pure. */
export function approvalBody(
  proposal: StudioProposal,
  edits: BlockEdits
): { packages: string[] } | { blocks: BlockApproval[] } | undefined {
  const blocks = proposalBlocks(proposal);
  if (proposal.kind === "adopt_packages") {
    const { kept, total } = keptPackages(blocks, edits);
    const pinned = blocks.filter((b): b is PackageBlock => b.block === "package").map((b) => b.proposal_id);
    return kept.length === total
      ? undefined
      : approveSelection(
          pinned,
          pinned.filter((id) => !kept.includes(id))
        );
  }
  if (proposal.kind === "rename") {
    // The names Matt typed over the proposed ones (`proposals.approve_rename`); nothing else changes on a rename.
    const renamed: BlockApproval[] = [];
    for (const b of blocks) {
      if (b.block !== "rename") continue;
      if (b.target === "container" && edits.container !== undefined && edits.container !== (b.label ?? ""))
        renamed.push({ block: "container", label: edits.container });
      const typed = b.target === "package" && b.proposal_id ? edits.packages[b.proposal_id]?.label : undefined;
      if (b.target === "package" && b.proposal_id && typed !== undefined && typed !== (b.label ?? ""))
        renamed.push({ block: "package", proposal_id: b.proposal_id, label: typed });
    }
    return renamed.length ? { blocks: renamed } : undefined;
  }
  if (proposal.kind !== "blocks") return undefined;
  const out: BlockApproval[] = [];
  const head = blocks[0];
  if (
    head?.block === "container" &&
    head.mode === "create" &&
    edits.container !== undefined &&
    edits.container !== (head.label ?? "")
  )
    out.push({ block: "container", label: edits.container });
  for (const b of blocks) {
    if (b.block !== "package") continue;
    const e = edits.packages[b.proposal_id];
    if (!e) continue;
    const item: Extract<BlockApproval, { block: "package" }> = { block: "package", proposal_id: b.proposal_id };
    if (e.label !== undefined && e.label !== (b.label ?? "")) item.label = e.label;
    if (e.adopt === false) item.adopt = false;
    if (e.excluded?.length) item.exclude_member_ids = [...e.excluded].sort();
    if (e.package_format && e.package_format !== (b.package_format ?? b.sniffed_format ?? ""))
      item.package_format = e.package_format;
    if (Object.keys(item).length > 2) out.push(item);
  }
  for (const b of blocks) {
    if (b.block !== "selection") continue;
    const e = edits.packages[b.selection_id];
    if (!e) continue;
    const item: Extract<BlockApproval, { block: "selection" }> = { block: "selection", selection_id: b.selection_id };
    if (e.label !== undefined && e.label !== (b.label ?? "")) item.label = e.label;
    if (e.adopt === false) item.adopt = false;
    if (e.excluded?.length) item.exclude_member_ids = [...e.excluded].sort();
    if (e.package_format && e.package_format !== (b.package_format ?? "")) item.package_format = e.package_format;
    if (Object.keys(item).length > 2) out.push(item);
  }
  for (const c of edits.composes ?? []) {
    const ids = Object.entries(edits.moved ?? {})
      .filter(([, to]) => to === c.key)
      .map(([id]) => id)
      .sort();
    if (ids.length) out.push({ block: "compose", label: c.label, member_ids: ids });
  }
  return out.length ? { blocks: out } : undefined;
}

/** Where a file lands once Matt renames its package: the server computed `path` with the proposed name as the first
 * folder; a typed name replaces that folder. Pure. */
export function landingPath(
  path: string | null | undefined,
  proposedName: string | null | undefined,
  typedName: string | undefined
): string | null {
  if (!path) return null;
  if (typedName === undefined || !proposedName || typedName === proposedName) return path;
  return path.startsWith(proposedName + "/") ? `${typedName}/${path.slice(proposedName.length + 1)}` : path;
}

/** The longest cell or package/folder name (`name_templates.json` `max_length`, read by `naming.py`). */
export const NAME_MAX_LENGTH = 100;

/** Why a typed cell or package/folder name would be refused, in words, or null when it is usable. Pure.
 * The same guard as the server's `naming.name_problem` (Matt 2026-11-16 10:29-10:30: '.' becomes '_'; names never
 * break a file system): only letters, digits, `_` and `-`, at most `NAME_MAX_LENGTH` characters. Surrounding spaces
 * are trimmed (the server strips them too); a name that differs from another only by letter case is refused by the
 * server (409 `name_taken`). The `kind` argument is kept for callers; both kinds follow one rule. */
export function nameProblem(name: string | undefined, kind: "container" | "package"): string | null {
  void kind;
  if (name === undefined) return null;
  const n = name.trim();
  if (!n) return "Type a name.";
  if (n.length > NAME_MAX_LENGTH) return `Up to ${NAME_MAX_LENGTH} characters (this one has ${n.length}).`;
  const bad = [...new Set(n.replace(/[A-Za-z0-9_-]/g, ""))].map((c) => (c === " " ? "space" : `'${c}'`));
  return bad.length
    ? `Only letters, digits, '_' and '-' are allowed; not ${bad.join(", ")}. Use '_' in place of '.'.`
    : null;
}

/** Export-app resource files, by name (the same table as the kit's `resource_files.json`): never bound to a folder
 * beside them, never members of the backup's package (Matt 2026-11-16 11:20: "That's a resource file / It has a
 * different home"). Pure. The invented drive-comments "own candidate" pattern was removed (Matt never said it; those
 * files are undecided): Claude Code · Fable 5.2 · 2026-11-19. */
const RESOURCE_NAMES = new Set(["sms.js", "sms_bc.css", "sms_bubble.css", "sms_themes.xsl"]);
const RESOURCE_PATTERN = /^(?:sms|calls)(?:_[A-Za-z0-9]+)*\.(?:js|css|xsl)$/i;
export function isResource(path: string): boolean {
  const name = path.split("/").at(-1) ?? "";
  return RESOURCE_NAMES.has(name.toLowerCase()) || RESOURCE_PATTERN.test(name);
}

/** The Approve button's words: "Approve", or "Approve 1 of 2" when Matt kept part of an adoption. */
export function approveLabel(kept: number, total: number): string {
  return kept < total ? `Approve ${kept} of ${total}` : "Approve";
}

/** The name of the file a cell entry stands for: the last segment of its current container path, else of its
 * source locator's path (decoded). Pure. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio). */
export function sourceFileName(
  containerPath: string | null | undefined,
  sourceLocator: string | null | undefined
): string {
  const from = (p: string) =>
    p
      .replace(/[?#].*$/, "")
      .replace(/\/+$/, "")
      .split("/")
      .at(-1) ?? "";
  if (containerPath) return from(containerPath);
  const raw = from(sourceLocator ?? "");
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw;
  }
}

/** Why a typed cell path would rename the file, or null when only its folder part changes (an empty path keeps
 * the layout rule). Matt 2026-11-16 11:24: "You don't rename the files. You make the folder you are creating for the
 * package." The server refuses the same (`file_rename_refused`). Pure. */
export function fileRenameProblem(path: string | undefined, originalName: string): string | null {
  const p = (path ?? "").trim().replace(/\/+$/, "");
  if (!p || !originalName) return null;
  const name = p.split("/").at(-1) ?? "";
  return name === originalName ? null : `A file keeps its own name (${originalName}); change only the folder above it.`;
}
