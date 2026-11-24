// Byline: Codex · GPT-6.1 Sol · 2026-11-16 (optional E1 progress fields).
/** Typed client for the intake selection API: roots, tree, search, containers, packages and package processing.
 * Every call is a same-origin `/api/intake` request; the BFF supplies the actor and matter. Nothing here picks a
 * parser or format: the orchestrator does (ADR-0101 section 10), so no request carries a format.
 * There is one operating mode (Live); no call carries a mode.
 */
import type { Relevance, ReviewPause } from "./review-client";

/** Root kinds the tree can browse: a B2 bucket or the Superindex catalog. */
export type IntakeRootKind = "b2" | "catalog";
export interface IntakeRoot { id: string; label: string; kind: IntakeRootKind }

/** What a tree row is: a folder (B2 prefix), a file, or an archive (zip/tar.gz) that can become a container. */
export type IntakeEntryKind = "folder" | "file" | "archive";
export type IntakeMarkKind = "container" | "package";
export interface IntakeMark { kind: IntakeMarkKind; id: string; name: string }
export interface IntakeEntry {
  name: string; path: string; kind: IntakeEntryKind; size?: number; modified?: string; b2_version?: string; marks: IntakeMark[];
}
export interface IntakeTreePage { root: string; prefix: string; entries: IntakeEntry[]; next_cursor: string | null }
/** One catalog search hit. Unscoped, `path` is the full bucket key and the server also names the configured B2 root that holds it:
 * `root` (its id) and `root_path` (the path relative to that root, the one the tree and the Mark calls use); both are null when no configured root covers the key.
 * Scoped to a root, `path` is already root-relative and neither field is present.
 */
export interface IntakeSearchEntry extends IntakeEntry { root?: string | null; root_path?: string | null }
export interface IntakeSearchPage { root?: string; prefix?: string; entries: IntakeSearchEntry[]; next_cursor?: string | null }

export type ManifestStatus = "pending" | "written" | "credential_missing" | "failed";
export type MemberStatus = "ok" | "changed" | "missing";
export interface IntakeContainerSummary { container_id: string; label: string; root: string; path: string; member_count: number; package_count: number; manifest_status: ManifestStatus }
export interface IntakeContainerList { items: IntakeContainerSummary[]; next_cursor: string | null }
export interface IntakeManifest { status: ManifestStatus; path?: string; revision?: number | string; mismatches: unknown[] }
export interface IntakeContainerMember { path: string; size: number; b2_version: string; archive_entry?: string; status: MemberStatus }
export interface IntakePackageSummary { package_id: string; name: string; member_count: number }
export interface IntakeContainerDetail {
  container: IntakeContainerSummary | Record<string, unknown>;
  packages: IntakePackageSummary[]; manifest: IntakeManifest; members: IntakeContainerMember[]; members_next_cursor: string | null;
}
export interface IntakeStep { name: string; state: string; detail?: string }
/** Marking workflow progress. `pollers` and `activity_pollers` are live Temporal DescribeTaskQueue counts, or null when the lookup failed (never a faked 0). */
export interface IntakeContainerWorkflow { state: string; steps: IntakeStep[]; pollers?: number | null; activity_pollers?: number | null }

export interface MarkContainerBody { root: string; path: string; label?: string; request_key: string }
export interface MarkPackageBody { name: string; members: Array<{ path: string }>; request_key: string }
export interface MarkContainerReceipt { container_id: string; workflow_id: string }
export interface MarkPackageReceipt { package_id: string; workflow_id: string }
export interface ProcessReceipt { workflow_id: string }

/** The orchestrator's routing decision for one member; `needs_parser` means no parser is registered for it yet. */
export type ProcessRoute = "sbv" | "duckdb" | "deferred_embedded_material" | "needs_parser";
export interface PackageProcessMember {
  path: string; b2_version: string; detected_format: string; route: ProcessRoute; step: string;
  /** Unit-catalog occurrence and version ids: the reader selects by these, not by path or B2 version. */
  occurrence_id?: string; version_id?: string;
  record_count?: number; generation_id?: string; error?: string;
  /** The count the source itself declares (e.g. the SMS XML root `count=`), when the format has one. */
  native_count?: number;
  verify_result?: "verified" | "partial" | "mismatch";
  verify_message?: string;
  /** E1 per-file state from engine/packageprocess/types.go:164; absent on legacy runs. */
  file_key?: string; stage?: string; pause?: ReviewPause; revision?: number; waiting_since?: string;
  source_type?: string; plan_ref?: string; batch_key?: string; relevance?: Relevance; decisions?: string[]; stage_error?: string;
  /** Separately retained context products; canonical extraction stays readable if this later step fails. */
  context_products?: { status: string; container_id: string; publication_ids: string[]; counts: Record<string, number> };
  context_products_error?: string;
}
/** Package process run. `pollers` is the live worker count on the run's task queue, or null when the lookup failed. */
export interface PackageProcessStatus {
  package_id: string; state: string; temporal_status: string; members: PackageProcessMember[]; pollers?: number | null; error?: string;
  platform_store?: string; registry_version?: string; brain_stages_enabled?: boolean; reminder_error?: string;
}

/** Text for a run that is open while no worker polls its queue, or null when workers are present or the count is unknown.
 * Inputs: the run's open flag and its `pollers` count. Output: the owner-facing warning or null. Effects: none.
 */
export function noWorkerWarning(open: boolean, pollers: number | null | undefined): string | null {
  return open && pollers === 0 ? "Queued: no worker is polling this run's task queue. It will not progress until a worker starts." : null;
}

/** Record count text with the source's declared count, flagging a difference.
 * Inputs: a process member. Output: `{text, mismatch}`; text is "—" until a count exists. Effects: none.
 */
export function recordCountText(member: PackageProcessMember): { text: string; mismatch: boolean } {
  if (member.record_count === undefined) return { text: "—", mismatch: false };
  const got = member.record_count.toLocaleString("en-US");
  if (member.native_count === undefined) return { text: got, mismatch: false };
  const mismatch = member.native_count !== member.record_count;
  return { text: `${got} of ${member.native_count.toLocaleString("en-US")} declared`, mismatch };
}

/** Error from the intake BFF that keeps the HTTP status and the parsed upstream body. */
export class IntakeError extends Error {
  constructor(message: string, public readonly status: number, public readonly body: unknown = undefined) { super(message); this.name = "IntakeError"; }
}

/** Pull a readable message out of a FastAPI-style error body without hiding the upstream detail. */
function detailText(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return `${detail} (${status})`;
  if (detail && typeof detail === "object") {
    const message = (detail as { message?: unknown }).message;
    return `${typeof message === "string" ? message : JSON.stringify(detail)} (${status})`;
  }
  return `Intake request failed (${status})`;
}

/** Send one JSON request to the intake BFF; non-2xx raises IntakeError with status and body. */
async function intakeCall<T>(path: string, init: { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal } = {}): Promise<T> {
  const response = await fetch(`/api/intake${path}`, {
    method: init.method ?? "GET", credentials: "same-origin", signal: init.signal,
    headers: { ...(init.body === undefined ? {} : { "Content-Type": "application/json" }), ...init.headers },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
  });
  const text = await response.text();
  let body: unknown = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = { detail: text.slice(0, 500) }; }
  if (!response.ok) throw new IntakeError(detailText(body, response.status), response.status, body);
  return body as T;
}

/** Build a query string from defined, non-empty values only. */
function query(values: Record<string, string | undefined>): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) params.set(key, value);
  const text = params.toString();
  return text ? `?${text}` : "";
}

/** List the roots the tree can browse (B2 buckets and the catalog). Read only. */
export function listIntakeRoots(signal?: AbortSignal): Promise<IntakeRoot[]> { return intakeCall("/roots", { signal }); }

/** Read one page of one folder's entries, including the container/package marks on each entry. Read only; `cursor` is the previous `next_cursor`. */
export function readIntakeTree(args: { root: string; prefix?: string; cursor?: string }, signal?: AbortSignal): Promise<IntakeTreePage> {
  return intakeCall(`/tree${query({ root: args.root, prefix: args.prefix, cursor: args.cursor })}`, { signal });
}

/** Search entries by name or label within a root (or all roots when `root` is omitted). Read only.
 * A page holds at most the server's page size; pass its `next_cursor` back as `cursor` for the next page (null at the end).
 */
export function searchIntake(args: { q: string; root?: string; cursor?: string }, signal?: AbortSignal): Promise<IntakeSearchPage> {
  return intakeCall(`/search${query({ q: args.q, root: args.root, cursor: args.cursor })}`, { signal });
}

/** Mark a folder or archive as a container.
 * Inputs: the marking body. Output: the receipt; a server refusal is raised as an `IntakeError` carrying its real text.
 * Effects: POST with `Idempotency-Key` = `request_key`; writes a catalog mark and a manifest next to the files, and moves, copies and deletes nothing.
 */
export function markContainer(body: MarkContainerBody, signal?: AbortSignal): Promise<MarkContainerReceipt> {
  return intakeCall(`/containers`, { method: "POST", body, headers: { "Idempotency-Key": body.request_key }, signal });
}

/** Mark a named subset of one container's members as a package.
 * Inputs: the container id and the marking body. Output: the receipt, or the server's refusal as an `IntakeError`.
 * Effects: POST with `Idempotency-Key` = `request_key`; writes a package manifest, moves nothing.
 */
export function markPackage(containerId: string, body: MarkPackageBody, signal?: AbortSignal): Promise<MarkPackageReceipt> {
  return intakeCall(`/containers/${encodeURIComponent(containerId)}/packages`, { method: "POST", body, headers: { "Idempotency-Key": body.request_key }, signal });
}

/** List marked containers, newest first by the server's order. Read only. */
export function listIntakeContainers(cursor?: string, signal?: AbortSignal): Promise<IntakeContainerList> {
  return intakeCall(`/containers${query({ cursor })}`, { signal });
}

/** Read one container with its packages, manifest status and one page of members. Read only. */
export function readIntakeContainer(containerId: string, membersCursor?: string, signal?: AbortSignal): Promise<IntakeContainerDetail> {
  return intakeCall(`/containers/${encodeURIComponent(containerId)}${query({ members_cursor: membersCursor })}`, { signal });
}

/** Read the marking workflow (manifest write) steps for one container. Read only; poll while `state` is open. */
export function readContainerWorkflow(containerId: string, workflowId: string, signal?: AbortSignal): Promise<IntakeContainerWorkflow> {
  return intakeCall(`/containers/${encodeURIComponent(containerId)}/workflow/${encodeURIComponent(workflowId)}`, { signal });
}

/** Start processing one package.
 * Inputs: the package id and the request key. Output: the workflow receipt, or the server's refusal as an `IntakeError`.
 * Effects: POST with `Idempotency-Key` = `request_key`; starts a Temporal workflow. The body carries no format: the orchestrator picks parsers.
 */
export function startPackageProcess(packageId: string, requestKey: string, signal?: AbortSignal): Promise<ProcessReceipt> {
  return intakeCall(`/packages/${encodeURIComponent(packageId)}/process`, { method: "POST", body: { request_key: requestKey }, headers: { "Idempotency-Key": requestKey }, signal });
}

/** The newest processing run of a package, or null when it has none. Read only; the run is the saved state. */
export function readLatestPackageRun(packageId: string, signal?: AbortSignal): Promise<{ workflow_id: string | null }> {
  return intakeCall(`/packages/${encodeURIComponent(packageId)}/process`, { signal });
}

/** Read one package process run with per-member format, route, step, record count and error. Read only. */
export function readPackageProcess(packageId: string, workflowId: string, signal?: AbortSignal): Promise<PackageProcessStatus> {
  return intakeCall(`/packages/${encodeURIComponent(packageId)}/process/${encodeURIComponent(workflowId)}`, { signal });
}

/** True while a process or marking run can still change.
 * Inputs: the run state from the BFF. Output: false for every closed state, true otherwise, so polling never stops early.
 * Closed: any `completed*` state (the package run reports `completed_with_issues`, the container run `completed_with_warnings`),
 * plus failed, succeeded, canceled, terminated and timed_out.
 */
export function runIsOpen(state: string | undefined): boolean {
  if (!state) return false;
  const s = state.toLowerCase();
  if (s.startsWith("completed")) return false;
  return !["failed", "succeeded", "canceled", "cancelled", "terminated", "timed_out"].includes(s);
}

/** Whether a marking workflow read means the mark is settled, so the surface can refetch what the mark changed.
 * Inputs: the latest workflow read (or undefined before the first read) and whether the read failed. Output: true once the run is in a closed state, or when the read failed (a refetch is then the best that can be done).
 * Effects: none. Choose it with `usePolledRun` to decide when to refresh after Mark container or Mark package, which only start a workflow (HTTP 202) and have persisted nothing yet.
 */
export function markingSettled(run: Pick<IntakeContainerWorkflow, "state"> | undefined, failed: boolean): boolean {
  return failed || (run !== undefined && !runIsOpen(run.state));
}

/** Query keys to invalidate when a marking workflow settles: the container list, plus the detail of the container the mark changed.
 * Inputs: the kind of mark and the ids the receipt gave (`id` is the container id for a container mark; a package mark also names its `containerId`). Output: the TanStack Query keys.
 * Effects: none. The browse tree is refreshed separately because it is not a query.
 */
export function markingRefreshKeys(mark: { kind: "container" | "package"; id: string; containerId?: string }): string[][] {
  const containerId = mark.kind === "container" ? mark.id : mark.containerId;
  return [["intake-containers"], ...(containerId ? [["intake-container", containerId]] : [])];
}

/** Name the URL parameter that remembers the last process workflow for one package. */
export function packageProcessParam(packageId: string): string { return `wf_${packageId}`; }

/** Mint a request key for an idempotent write. */
export function newRequestKey(): string { return crypto.randomUUID(); }

/** Link a member into the workspace reader with the exact package/member/version/generation pins.
 * Inputs: the package id and one process member. Output: reader params, or null until the member has a generation, occurrence and version id.
 * The link does not wait for "verified"; a member may carry a note in `error` (a partial decode) and stays readable with the note shown beside it.
 * The package id is the reader's `context_unit`; the catalog `occurrence_id` and `version_id` are its `occurrence` and `version`
 * (the reader resolves by these, so a member without them gets no link rather than a broken one).
 */
export function memberReaderParams(packageId: string, member: PackageProcessMember): Record<string, string> | null {
  if (!member.generation_id || !member.occurrence_id || !member.version_id) return null;
  return { view: "reader", context_unit: packageId, occurrence: member.occurrence_id, version: member.version_id, generation: member.generation_id };
}

/** Human label for a route; `needs_parser` is a state, not a choice. */
export function routeLabel(route: ProcessRoute): string {
  switch (route) {
    case "sbv": return "SBV parser";
    case "duckdb": return "DuckDB template";
    case "deferred_embedded_material": return "Embedded material (deferred)";
    case "needs_parser": return "Needs a parser";
  }
}
