/** Revisioned Studio membership commands and complete saved-selection reads.
 * Inputs are server-owned proposal/observation IDs and caller-owned request keys. Reads and explicit metadata
 * writes use the existing same-origin Studio mount; nothing here dispatches processing or moves source bytes.
 * Agent proposals and Matt's approve/reject (`proposalApi`, the reads it resolves targets with): Claude Code · Opus 5.5 · 2026-11-12.
 * Proposal `placement` (where an adoption's files land): Claude Code · Opus 5.5 · 2026-11-13.
 * Block proposals, the `approving` state and block approvals (S4): Claude Code · Opus 5.5 · 2026-11-16.
 */
import { STUDIO_API_BASE, StudioApiError, type StudioPackage } from "./studio-client";

export interface MembershipFinding {
  code: string;
  message?: string;
  [key: string]: unknown;
}
export interface MembershipSourceRef {
  source_occurrence_id: string;
  identity_basis: "upstream" | "studio_observation";
  source_version_id: string | null;
  provider_version: string | null;
  source_locator: string;
  observation_id: string;
  version_state: "pinned" | "observed_unpinned" | "missing" | "unreadable";
  internal_locator: { kind: string; value: string; entry_ordinal?: number } | null;
  size: number | null;
}
export interface MembershipEntry {
  association_id: string;
  package_id: string | null;
  source: MembershipSourceRef;
  role: string;
  required: boolean;
  decision: "include" | "exclude";
  decision_origin: string;
  container_relative_path: string | null;
}
export interface MembershipPackageSummary {
  package_id: string;
  package_revision: number;
  label: string | null;
}
export interface MembershipCounts {
  packages: number;
  included_associations: number;
  included_objects: number;
  excluded: number;
}
export interface MembershipPage {
  container_id: string;
  membership_revision: number;
  membership_revision_id: string;
  entries: MembershipEntry[];
  packages: MembershipPackageSummary[];
  counts: MembershipCounts;
  findings: MembershipFinding[];
  next_cursor: string | null;
}
export interface MembershipEnumerationRequest {
  request_key: string;
  root_id: string;
  subpath?: string;
  scope: "direct" | "recursive";
  include_hidden?: boolean;
}
export interface MembershipEnumerationEntry {
  unit_id: string;
  enumeration_id: string;
  container_id: null;
  package_id: null;
  uri: string;
  path: string;
  role: string;
  kind: "file" | "directory" | "symlink";
  selectable: boolean;
  payload: {
    uri: string;
    path: string;
    kind: string;
    size: number;
    version_id: null;
    metadata: { modified_ns: number };
  };
}
export interface MembershipEnumerationPage {
  enumeration_id: string;
  scope: MembershipEnumerationRequest;
  state: "listing" | "complete" | "partial";
  coverage: "complete" | "partial" | "incomplete";
  count: number;
  observation_basis: string;
  findings: MembershipFinding[];
  entries: MembershipEnumerationEntry[];
  source_files_modified: false;
  next_cursor: string | null;
}
export interface MembershipHead {
  container_id: string;
  membership_revision: number;
  membership_revision_id: string;
  parent_revision_id: string;
  package_revisions: Array<{ package_id: string; revision: number }>;
  counts: MembershipCounts;
  findings: MembershipFinding[];
}
export interface MembershipWriteResult extends MembershipHead {
  heads: MembershipHead[];
  receipt_id: string;
  idempotent: boolean;
  source_files_modified: false;
  projection: { state: "not_requested" };
}
export interface MembershipProposal {
  proposal_id: string;
  proposal_revision: string;
  package: StudioPackage & { owner_container_id?: string | null; package_revision?: number };
  owner_container_id: string | null;
}
export type MembershipDecision = (
  { association_id: string; entry_id?: never } | { entry_id: string; association_id?: never }
) & {
  decision: "include" | "exclude";
};
export type MembershipEdit =
  | { operation: "remove_package"; package_id: string }
  | { operation: "set_relative_path"; association_id: string; path: string | null }
  | { operation: "create_package"; label: string; member_entry_ids: string[] };
export interface MembershipCommand {
  request_key: string;
  expected_membership_revision: number;
  member_decisions?: MembershipDecision[];
  edits?: MembershipEdit[];
}
export interface MembershipCreateCommand {
  request_key: string;
  label: string;
  basis_enumeration_id?: string;
}
export interface MembershipReassignCommand {
  request_key: string;
  source_container_id: string;
  target_container_id: string;
  expected_source_revision: number;
  expected_target_revision: number;
  expected_package_revision: number;
  reason?: string;
}
export interface MembershipBundle {
  contract: "container-studio.membership/v1";
  container_id: string;
  membership_revision: number;
  membership_revision_id: string;
  membership_digest: string;
  manifest_digest: string;
  packages: Array<{ package_id: string; package_revision: number; definition: Record<string, unknown> }>;
  included_associations: MembershipEntry[];
  physical_source_refs: MembershipSourceRef[];
  exclusions_ref: string;
  counts: MembershipCounts;
  findings: MembershipFinding[];
  source_files_modified: false;
}
export interface MembershipErrorDetails {
  code: string;
  message: string;
  current_revision?: number;
  expected_revision?: number;
  [key: string]: unknown;
}

/** Preserve the backend's structured conflict so the UI can retain pending work and offer review.
 * Input: HTTP status and domain detail. Output: typed error. No effects or automatic retries.
 */
export class MembershipApiError extends StudioApiError {
  readonly code: string;
  readonly details: MembershipErrorDetails;
  constructor(status: number, details: MembershipErrorDetails) {
    super(status, details.message);
    this.name = "MembershipApiError";
    this.code = details.code;
    this.details = details;
  }
}

const object = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === "object" && !Array.isArray(value);
const invalid = (message: string) => new MembershipApiError(502, { code: "invalid_membership_response", message });
const pathId = (id: string) => encodeURIComponent(id);

/** Perform exactly one same-origin membership request and surface domain/validation failures.
 * Inputs: route, optional command and abort signal. Output: parsed JSON. Only a supplied command writes;
 * a lost acknowledgement is left to the caller to retry with the same request key and identical body.
 */
async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  signal?.throwIfAborted();
  const response = await fetch(`${STUDIO_API_BASE}${path}`, {
    method: body === undefined ? "GET" : "POST",
    credentials: "same-origin",
    headers:
      body === undefined
        ? { Accept: "application/json" }
        : { Accept: "application/json", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  const raw = await response.text();
  signal?.throwIfAborted();
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    data = undefined;
  }
  if (!response.ok) {
    const domain = object(data) && object(data.error) ? data.error : undefined;
    if (domain && typeof domain.code === "string" && typeof domain.message === "string") {
      throw new MembershipApiError(response.status, domain as MembershipErrorDetails);
    }
    const detail = object(data) ? data.detail : undefined;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail
              .map((item) =>
                object(item) && typeof item.msg === "string"
                  ? `${Array.isArray(item.loc) ? item.loc.join(".") : "Request"}: ${item.msg}`
                  : "Invalid request"
              )
              .join("; ")
          : `Membership request failed (${response.status})`;
    throw new MembershipApiError(response.status, { code: "http_error", message, detail });
  }
  if (!object(data)) throw invalid("Membership endpoint did not return a JSON object.");
  return data as T;
}

/** Encode optional paging values without converting absent values to literal strings. No effects. */
function query(options: { revision?: number; after?: string; limit?: number }): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(options)) if (value !== undefined) params.set(key, String(value));
  return params.size ? `?${params}` : "";
}

/** Compare the exact saved scope, including its request identity, without depending on object key order. */
function sameScope(left: MembershipEnumerationRequest, right: MembershipEnumerationRequest): boolean {
  return (
    left.request_key === right.request_key &&
    left.root_id === right.root_id &&
    left.subpath === right.subpath &&
    left.scope === right.scope &&
    left.include_hidden === right.include_hidden
  );
}

/** Reject a scope or status change between pages before exposing a supposedly complete selection. */
function checkEnumeration(first: MembershipEnumerationPage, page: MembershipEnumerationPage): void {
  if (
    !object(page) ||
    !Array.isArray(page.entries) ||
    !object(page.scope) ||
    typeof page.enumeration_id !== "string" ||
    !Number.isSafeInteger(page.count) ||
    page.count < 0 ||
    !(page.next_cursor === null || typeof page.next_cursor === "string")
  ) {
    throw invalid("Enumeration page is missing its saved scope, entries, count or cursor.");
  }
  if (
    page.enumeration_id !== first.enumeration_id ||
    !sameScope(first.scope, page.scope) ||
    page.count !== first.count ||
    page.coverage !== first.coverage ||
    page.state !== first.state ||
    page.observation_basis !== first.observation_basis
  ) {
    throw invalid("Enumeration changed while reading its saved pages. Review a new enumeration.");
  }
}

/** Reject a membership page from another head, container, or count. No source reads or writes. */
function checkMembership(first: MembershipPage, page: MembershipPage): void {
  if (
    !object(page) ||
    !Array.isArray(page.entries) ||
    !Array.isArray(page.packages) ||
    !object(page.counts) ||
    typeof page.container_id !== "string" ||
    typeof page.membership_revision_id !== "string" ||
    !Number.isSafeInteger(page.membership_revision) ||
    page.membership_revision < 1 ||
    !(page.next_cursor === null || typeof page.next_cursor === "string")
  )
    throw invalid("Membership page is missing its revision, entries, counts or cursor.");
  if (
    page.container_id !== first.container_id ||
    page.membership_revision !== first.membership_revision ||
    page.membership_revision_id !== first.membership_revision_id ||
    Object.keys(first.counts).some(
      (key) => first.counts[key as keyof MembershipCounts] !== page.counts[key as keyof MembershipCounts]
    )
  ) {
    throw invalid("Membership revision changed between pages. Pending selections have not been altered.");
  }
}

/** Validate terminal paging and unique record IDs; never silently deduplicate an incomplete selection. */
function mergedEntries<T>(
  pages: Array<{ entries: T[]; next_cursor: string | null }>,
  identity: (entry: T) => string
): T[] {
  const result: T[] = [],
    ids = new Set<string>(),
    cursors = new Set<string>();
  for (let i = 0; i < pages.length; i++) {
    const page = pages[i];
    if ((i === pages.length - 1) !== (page.next_cursor === null))
      throw invalid("Saved pages do not end at a terminal cursor.");
    if (page.next_cursor !== null) {
      if (!page.next_cursor || cursors.has(page.next_cursor))
        throw invalid("Saved paging cursor repeated; selection is incomplete.");
      cursors.add(page.next_cursor);
    }
    for (const entry of page.entries) {
      const id = identity(entry);
      if (!id || ids.has(id)) throw invalid("Saved pages contain a missing or repeated record identity.");
      ids.add(id);
      result.push(entry);
    }
  }
  return result;
}

/** Combine already-read saved enumeration pages; preserve partial coverage and reject missing/duplicate rows.
 * Pure function for callers retaining pages. It neither lists a directory nor upgrades partial coverage.
 */
export function mergeEnumerationPages(pages: MembershipEnumerationPage[]): MembershipEnumerationPage {
  const first = pages[0];
  if (!first) throw invalid("No enumeration pages were supplied.");
  for (const page of pages) checkEnumeration(first, page);
  const entries = mergedEntries(pages, (entry) => entry.unit_id);
  if (entries.length !== first.count) throw invalid("Enumeration row count does not match the saved scope.");
  return { ...first, entries, next_cursor: null };
}

/** Combine exact-revision membership pages, retaining exclusions and rejecting incomplete reads.
 * Pure function; never rebases to a newer head or changes the caller's pending decisions.
 */
export function mergeMembershipPages(pages: MembershipPage[]): MembershipPage {
  const first = pages[0];
  if (!first) throw invalid("No membership pages were supplied.");
  for (const page of pages) checkMembership(first, page);
  const entries = mergedEntries(pages, (entry) => entry.association_id);
  if (entries.length !== first.counts.included_associations + first.counts.excluded)
    throw invalid("Membership row count does not match its revision.");
  return { ...first, entries, next_cursor: null };
}

/** Read cursor pages to completion, preserving cancellation and rejecting cycles before another request.
 * Inputs: first saved page, reader and validator. Output: validated pages. Effects: GET reads only.
 */
async function collect<T extends { next_cursor: string | null }>(
  first: T,
  read: (cursor: string) => Promise<T>,
  validate: (page: T) => void,
  signal?: AbortSignal
): Promise<T[]> {
  signal?.throwIfAborted();
  validate(first);
  const pages = [first],
    seen = new Set<string>();
  let cursor = first.next_cursor;
  while (cursor !== null) {
    signal?.throwIfAborted();
    if (!cursor || seen.has(cursor)) throw invalid("Saved paging cursor repeated; selection is incomplete.");
    seen.add(cursor);
    const page = await read(cursor);
    signal?.throwIfAborted();
    validate(page);
    pages.push(page);
    cursor = page.next_cursor;
  }
  return pages;
}

/** Explicit Studio membership operations; request keys and conflict review stay with the caller. */
export const membershipApi = {
  /** Save an authorized directory enumeration; no discovery, acceptance or file mutation. */
  enumerate: (body: MembershipEnumerationRequest, signal?: AbortSignal) =>
    request<MembershipEnumerationPage>("/membership/enumerations", body, signal),
  /** Read one saved enumeration page; no live relisting. */
  enumerationPage: (id: string, options: { after?: string; limit?: number } = {}, signal?: AbortSignal) =>
    request<MembershipEnumerationPage>(`/membership/enumerations/${pathId(id)}${query(options)}`, undefined, signal),
  /** Complete a saved enumeration without accepting any entry or claiming partial coverage is complete. */
  allEnumeration: async (first: MembershipEnumerationPage, signal?: AbortSignal): Promise<MembershipEnumerationPage> =>
    mergeEnumerationPages(
      await collect(
        first,
        (after) => membershipApi.enumerationPage(first.enumeration_id, { after, limit: 1000 }, signal),
        (page) => checkEnumeration(first, page),
        signal
      )
    ),
  /** Create an empty working cell; an optional enumeration basis never implies membership. */
  create: (body: MembershipCreateCommand, signal?: AbortSignal) =>
    request<MembershipWriteResult>("/containers", body, signal),
  /** Read the exact saved proposal fingerprint, which remains a string in acceptance requests. */
  proposal: (id: string, signal?: AbortSignal) =>
    request<MembershipProposal>(`/membership/proposals/${pathId(id)}`, undefined, signal),
  /** Read one exact membership page; an omitted revision resolves the head on this request only. */
  membership: (id: string, options: { revision?: number; after?: string; limit?: number } = {}, signal?: AbortSignal) =>
    request<MembershipPage>(`/containers/${pathId(id)}/membership${query(options)}`, undefined, signal),
  /** Freeze the first returned revision and read every remaining page, including exclusions. */
  allMembership: async (id: string, signal?: AbortSignal, revision?: number): Promise<MembershipPage> => {
    const first = await membershipApi.membership(id, { revision, limit: 1000 }, signal);
    return mergeMembershipPages(
      await collect(
        first,
        (after) => membershipApi.membership(id, { revision: first.membership_revision, after, limit: 1000 }, signal),
        (page) => checkMembership(first, page),
        signal
      )
    );
  },
  /** Save individual membership/layout edits against the caller's reviewed head. */
  edit: (id: string, body: MembershipCommand, signal?: AbortSignal) =>
    request<MembershipWriteResult>(`/containers/${pathId(id)}/membership`, body, signal),
  /** Atomically transfer one package owner using both reviewed cell heads and its package revision. */
  reassign: (id: string, body: MembershipReassignCommand, signal?: AbortSignal) =>
    request<MembershipWriteResult>(`/packages/${pathId(id)}/reassign`, body, signal),
  /** Read one frozen revision's complete manifest; does not dispatch processing or placement. */
  bundle: (id: string, revision: number, signal?: AbortSignal) =>
    request<MembershipBundle>(`/containers/${pathId(id)}/membership/${revision}/bundle`, undefined, signal),
};

/** What an agent (or Matt) asked Cell Studio to do; it runs only when Matt approves it (`cs_proposal`).
 * `blocks` (2026-11-16, owner C1): one cell block plus any number of package blocks, approved together. */
export type StudioProposalKind =
  "create_container" | "adopt_packages" | "edit_membership" | "reassign_package" | "blocks" | "rename";
/** `approving`: Matt's decision is stored and the approval workflow is carrying it out (2026-11-16). */
export type StudioProposalState = "pending" | "approving" | "approved" | "rejected" | "failed";
/** What Matt's naming template made of a block (`naming.suggest_names`): the name, or the inputs it is missing
 * (`gaps`), never a guess. Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio). */
export interface NameSuggestion {
  value: string | null;
  gaps: string[];
  inputs?: Record<string, unknown>;
}
/** The cell block: create a new cell (named) or use an existing one. Byline: Claude Code · Opus 5.5 · 2026-11-16. */
export interface ContainerBlock {
  block: "container";
  mode: "create" | "existing";
  label?: string | null;
  basis_enumeration_id?: string | null;
  container_id?: string | null;
  expected_membership_revision?: number | null;
  name_suggestion?: NameSuggestion | null;
}
/** One package block: a candidate package, its suggested package/folder name and (on read) the files it would land. */
export interface PackageBlock {
  block: "package";
  proposal_id: string;
  proposal_revision: string;
  label?: string | null;
  exclude_member_ids?: string[];
  files?: ProposalPlacement[];
  name_suggestion?: NameSuggestion | null;
  /** The format its detector recorded (read), so the package type selector starts on it; one field, `package_format`. */
  sniffed_format?: string | null;
  /** The package type Matt chose (a format registry ID). */
  package_format?: string | null;
}
/** A package made from files and folders Matt selected in Search or Browse (`proposals.validate_blocks`, 2026-11-21):
 * the server expanded the items to include every file that depends on them, and lists them in `files` (each marked
 * `dependent` when it came in because of that). Byline: Claude Code · Opus 5.5 · 2026-11-21. */
export interface SelectionBlock {
  block: "selection";
  selection_id: string;
  enumeration_id: string;
  root_id: string;
  folder: string;
  items: SelectedItem[];
  file_count: number;
  label?: string | null;
  package_format?: string | null;
  files?: Array<ProposalPlacement & { dependent?: boolean; size?: number | null }>;
}
/** One file or folder Matt selected: an authorized root and the path inside it. */
export interface SelectedItem {
  root_id: string;
  path: string;
}
/** What a package made from items holds (`POST /selections/expand`, read-only): files capped for display, counts complete. */
export interface SelectionExpansion {
  root_id: string;
  folder: string;
  include: string[];
  items: SelectedItem[];
  files: Array<{ path: string; size: number; dependent: boolean }>;
  file_count: number;
  bytes: number;
  truncated: boolean;
}
/** The package types (`GET /package-types`): the format registry's IDs, read from the file when asked. */
export interface PackageTypeList {
  configured: boolean;
  version: string | null;
  types: Array<{ id: string; route: string | null; source_type: string | null; aliases: string[] }>;
  error?: string;
}
/** An older edit or move proposal, shown as text inside the one template. */
export interface ChangeBlock {
  block: "change";
  kind: StudioProposalKind;
  target: string;
  request: Record<string, unknown>;
}
/** A rename proposal's block (`proposals.blocks_of`): the new name of the cell (`target` "container") or of one
 * adopted package and its folder (`target` "package", `proposal_id` = the package ID). File names never change.
 * Byline: Claude Code · Opus 5.5 · 2026-11-16 (task studio). */
export interface RenameBlock {
  block: "rename";
  target: "container" | "package";
  container_id: string;
  proposal_id?: string | null;
  label?: string | null;
  expected_membership_revision?: number | null;
}
export type ProposalBlock = ContainerBlock | PackageBlock | SelectionBlock | ChangeBlock | RenameBlock;
/** What Approve sends for a block proposal: only the names Matt changed and what he unticked. */
export type BlockApproval =
  | { block: "container"; label: string }
  | {
      block: "package";
      proposal_id: string;
      label?: string;
      adopt?: boolean;
      exclude_member_ids?: string[];
      package_format?: string;
    }
  /** A package made from Matt's selection: its name, its type, unticked files. */
  | {
      block: "selection";
      selection_id: string;
      label?: string;
      adopt?: boolean;
      exclude_member_ids?: string[];
      package_format?: string;
    }
  /** A new package Matt makes from files of the proposal: a split, a merge, the whole export or a higher folder. */
  | { block: "compose"; label: string; member_ids: string[] };
export interface StudioProposal {
  proposal_id: string;
  kind: StudioProposalKind;
  /** Cell ID (adopt, edit), package ID (reassign), or empty (create). */
  target: string;
  /** The body the direct route would take, with its `request_key`. */
  request: Record<string, unknown>;
  fingerprint: string;
  proposed_by: string;
  proposed_at: string;
  state: StudioProposalState;
  decided_by?: string | null;
  decided_at?: string | null;
  approved_by?: string | null;
  result?: Record<string, unknown> | null;
  error?: Record<string, unknown> | null;
  /** What Matt approved when he approved it in part; `request` stays the original. */
  approved_request?: Record<string, unknown>;
  /** Adoption only: where each file of each package would land in the cell, and collisions (2026-11-13). */
  placement?: ProposalPlacement[];
  placement_error?: string;
  /** Every proposal read as blocks, older kinds included; the page renders only these (2026-11-16). */
  blocks?: ProposalBlock[];
  /** Matt's stored decisions, oldest first; each one is carried out by the approval workflow. */
  decisions?: Array<{ decision_id: string; action: "approve" | "reject"; decided_by: string; decided_at?: string }>;
  /** The approval workflow as last noted on the proposal (started, or why not). */
  workflow?: Record<string, unknown> | null;
  /** 24-hour reminders counted while it waited. */
  reminders?: number;
  last_reminded_at?: string | null;
}
/** One file of an adoption proposal: its cell path (the package's own name, no scan folders) and its source.
 * `collisions` names every other source that would sit at the same path; placement refuses those until one is renamed.
 * Byline: Claude Code · Opus 5.5 · 2026-11-13. */
export interface ProposalPlacement {
  package_id: string;
  /** The file's key: what Approve names when Matt unticks it (2026-11-16). */
  member_id?: string;
  /** The package/folder name the path was computed with. */
  label?: string | null;
  excluded?: boolean;
  container_id: string;
  container_relative_path: string | null;
  source_path: string | null;
  source_uri: string | null;
  collisions: Array<{
    package_id: string | null;
    source_path: string | null;
    source_uri: string | null;
    already_in_container: boolean | null;
  }>;
  error?: string;
}
export interface StudioProposalPage {
  proposals: StudioProposal[];
  next_cursor: string | null;
}
/** Approve's answer: the command's own result (the created cell or the committed revision) plus the decided proposal. */
export interface StudioProposalApproval {
  proposal: StudioProposal;
  container_id?: string;
  membership_revision?: number;
  membership_revision_id?: string;
  receipt_id?: string;
  [key: string]: unknown;
}
/** A member file or record range of a package (`/candidates/...` and `/documents/...` reads). */
export interface StudioDocumentMember {
  uri: string;
  role: string;
  path: string;
  record_pointer?: string | null;
}
export interface CoverageCounts {
  expected_count?: number | null;
  present_count?: number | null;
  unresolved_count?: number | null;
  relocated_candidates?: number | null;
}
export interface ExportCoverage {
  state: "not_verified" | "checked" | "limited" | "unresolved";
  basis: "catalog_only" | "stored_detector_scan";
  checks: Array<
    CoverageCounts & { section: "root_sections" | "chat_history" | "snap_history" | "memories" | "takeout_index" }
  >;
  findings: Array<CoverageCounts & { code: string }>;
  findings_truncated: boolean;
}
export interface ExportFormCandidate {
  candidate_package_id: string;
  name: string;
  form: "archive" | "extracted";
}
/** A detector's suggested package (`GET /candidates/candidate_packages/{id}`). */
export interface StudioCandidatePackage {
  candidate_package_id: string;
  candidate_container_id: string | null;
  kind: string | null;
  group_key: string | null;
  title: string | null;
  platform: string | null;
  format: string | null;
  context_only: boolean;
  record_pointer: string | null;
  source_uri: string | null;
  members_total: number;
  tags: string[];
  adopted_into: string | null;
  identity: Record<string, unknown>;
  stats: Record<string, unknown>;
  members: StudioDocumentMember[];
  members_truncated: boolean;
  detector_provider?: string | null;
  export_coverage?: ExportCoverage | null;
  related_export_forms?: ExportFormCandidate[];
  related_export_forms_truncated?: boolean;
}
/** A package Matt adopted (`GET /documents/packages/{id}`). */
export interface StudioAdoptedPackage extends Omit<StudioCandidatePackage, "candidate_package_id" | "adopted_into"> {
  package_id: string;
  container_id: string;
}
/** A cell Matt created (`GET /documents/containers/{id}`), packages cut to what was asked for. */
export interface StudioCreatedContainer {
  container: {
    container_id: string;
    label: string;
    membership_revision: number | null;
    package_count: number;
    tags: string[];
  };
  packages_truncated: boolean;
}

/** Proposal review: list, read, and Matt's approve/reject; plus the reads that show what a proposal would touch.
 * Approve and reject require Matt's identity on the server (403 for anyone else, agents included); nothing here
 * approves on its own, and a failed approve leaves the proposal `failed` for another try.
 */
export type PrepareApplySelection = { request_key: string } & (
  { items: SelectedItem[] } | { candidate_id: string; proposal_revision: string }
);

export type PreparedApplySelection = {
  name: string;
  package_format?: string | null;
  members: { path: string; size: number; occurrence_id: string; shown_version_id: string }[];
};

export const proposalApi = {
  /** One page of proposals, ordered by ID; optionally one state. */
  page: (options: { state?: StudioProposalState; after?: string; limit?: number } = {}, signal?: AbortSignal) => {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(options))
      if (value !== undefined && value !== "") params.set(key, String(value));
    return request<StudioProposalPage>(`/proposals${params.size ? `?${params}` : ""}`, undefined, signal);
  },
  /** Every proposal, following cursors; stops on a repeated cursor instead of looping. */
  all: async (signal?: AbortSignal): Promise<StudioProposal[]> => {
    const items: StudioProposal[] = [],
      seen = new Set<string>();
    let after: string | null = "";
    while (after !== null) {
      const page: StudioProposalPage = await proposalApi.page({ after, limit: 500 }, signal);
      if (!Array.isArray(page.proposals)) throw invalid("Proposal list did not return proposals.");
      items.push(...page.proposals);
      after = page.next_cursor;
      if (after !== null && (!after || seen.has(after)))
        throw invalid("Proposal paging cursor repeated; the list is incomplete.");
      if (after !== null) seen.add(after);
    }
    return items;
  },
  /** One proposal with the command it would run. */
  get: (id: string, signal?: AbortSignal) => request<StudioProposal>(`/proposals/${pathId(id)}`, undefined, signal),
  /** Matt approves: his decision is stored, then the approval workflow carries it out. Errors keep the server's code (403, proposal_decided, create_step_failed, conflicts).
   * `selection` approves an older adoption in part (`packages`), or a block proposal with the names he typed and what he unticked (`blocks`); the server only narrows, never widens. */
  approve: (id: string, selection?: { packages?: string[] } | { blocks: BlockApproval[] }) =>
    request<StudioProposalApproval>(`/proposals/${pathId(id)}/approve`, selection ?? {}),
  /** Propose a cell block and its package blocks (`POST /proposals/blocks`); nothing changes until Matt approves.
   * Package blocks name candidate packages by their membership proposal (`proposal_id`, `proposal_revision`); a block without a
   * `label` takes Matt's naming template on the server. Sources region C, Claude Code · Opus 5.5 · 2026-11-21. */
  proposeBlocks: (body: { request_key: string; blocks: Array<Record<string, unknown>> }) =>
    request<StudioProposal>("/proposals/blocks", body),
  /** The package types Matt can assign (the format registry's IDs). Read-only. */
  packageTypes: (signal?: AbortSignal) => request<PackageTypeList>("/package-types", undefined, signal),
  /** Where a search hit's B2 key sits under the authorized roots (`{root_id, path, kind}`); 404 when no root shows it. */
  locate: (key: string, signal?: AbortSignal) =>
    request<{ root_id: string; path: string; kind: "file" | "directory" }>(
      `/vault/locate?${new URLSearchParams({ key })}`,
      undefined,
      signal
    ),
  /** What a package made from these items holds, dependents included. Read-only (names and sizes). */
  expandSelection: (items: SelectedItem[], signal?: AbortSignal) =>
    request<SelectionExpansion>("/selections/expand", { items }, signal),
  prepareApply: (selection: PrepareApplySelection) =>
    request<PreparedApplySelection>("/selections/prepare-apply", selection),
  /** Matt rejects: nothing the proposal named is written. */
  reject: (id: string) => request<StudioProposal>(`/proposals/${pathId(id)}/reject`, {}),
  /** A detector's suggested package with up to `memberLimit` members. */
  candidatePackage: (id: string, memberLimit = 50, signal?: AbortSignal) =>
    request<StudioCandidatePackage>(
      `/candidates/candidate_packages/${pathId(id)}?member_limit=${memberLimit}`,
      undefined,
      signal
    ),
  /** A package Matt adopted, with up to `memberLimit` members. */
  adoptedPackage: (id: string, memberLimit = 50, signal?: AbortSignal) =>
    request<StudioAdoptedPackage>(`/documents/packages/${pathId(id)}?member_limit=${memberLimit}`, undefined, signal),
  /** A cell Matt created: label and head revision (one package row at most). */
  container: (id: string, signal?: AbortSignal) =>
    request<StudioCreatedContainer>(`/documents/containers/${pathId(id)}?package_limit=1`, undefined, signal),
};
