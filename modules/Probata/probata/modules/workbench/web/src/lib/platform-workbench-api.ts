// Draft Workbench mapping for the December 2 Platform OpenAPI handoff.
// SMS paths are published in Platform OpenAPI. The new review schemas are draft.
import { apiFetch } from "./api-client";

const segment = (value: string | number) => encodeURIComponent(value);

function operation<Status extends "published" | "planned" | "missing">(
  status: Status,
  method: "GET" | "POST" | "PUT",
  path: string
) {
  return { status, method, path } as const;
}

export const platformWorkbenchApi = {
  smsReview: operation("published", "GET", "/v1/sms/review"),
  smsSources: operation("published", "GET", "/v1/sms/sources"),
  smsProcess: operation("published", "POST", "/v1/sms/sources/{source_id}/process"),
  smsThreads: operation("published", "GET", "/v1/sms/sources/{source_id}/threads"),
  smsDecisions: operation("published", "PUT", "/v1/sms/thread-decisions"),
  smsStart: operation("published", "POST", "/v1/sms/runs"),
  smsRuns: operation("published", "GET", "/v1/sms/runs"),
  smsRun: operation("published", "GET", "/v1/sms/runs/{run_id}"),
  smsMessages: operation("published", "GET", "/v1/sms/runs/{run_id}/messages"),
  smsAttachments: operation("published", "GET", "/v1/sms/runs/{run_id}/attachments"),
  smsAttachmentContent: operation("published", "GET", "/v1/sms/runs/{run_id}/attachments/{index}/content"),
  smsHolder: operation("missing", "PUT", "/v1/sms/runs/{run_id}/holder"),
  sourceRoots: operation("planned", "GET", "/v1/sources/roots"),
  sourceTree: operation("planned", "GET", "/v1/sources/tree"),
  sourceOccurrence: operation("planned", "GET", "/v1/sources/occurrences/{occurrence_id}"),
  cells: operation("planned", "GET", "/v1/cells"),
  cell: operation("planned", "GET", "/v1/cells/{cell_id}"),
  cellCreate: operation("planned", "POST", "/v1/cells"),
  cellPackageApply: operation("planned", "POST", "/v1/cells/{cell_id}/packages"),
  cellPackagePreview: operation("published", "POST", "/v1/cells/{cell_id}/packages/placement-preview"),
  newCellPlacementPreview: operation("published", "POST", "/v1/cells/placement-preview"),
  cellIndex: operation("planned", "GET", "/v1/cells/{cell_id}/index"),
  package: operation("planned", "GET", "/v1/packages/{package_id}"),
  activities: operation("published", "GET", "/v1/activity"),
  activity: operation("published", "GET", "/v1/activity/{workflow_id}"),
  extractionStart: operation("planned", "POST", "/v1/extraction/runs"),
  extractionRun: operation("planned", "GET", "/v1/extraction/runs/{id}"),
  reviewQueue: operation("planned", "GET", "/v1/review/queue"),
  reviewCandidates: operation("planned", "GET", "/v1/review/candidates"),
  reviewCandidate: operation("planned", "GET", "/v1/review/candidates/{id}"),
  reviewDecision: operation("planned", "POST", "/v1/review/candidates/{id}/decision"),
} as const;

export type PlatformError = { error: string; detail: string };
export type PlatformActivity = {
  workflow_id: string;
  run_id: string;
  workflow_type: string;
  status: string | null;
  started_at: string | null;
  closed_at: string | null;
  pending_activities?: { activity_type: string; attempt: number; last_failure: string | null }[];
  error?: string | null;
  result?: unknown;
};

export type ActivityFilter = "running" | "failed" | "open_or_failed";
export const PLATFORM_ACTIVITY_KEY = ["platform-activity"] as const;

export function listPlatformActivity(status: ActivityFilter, signal: AbortSignal) {
  const query = new URLSearchParams({ status });
  return apiFetch<{ items: PlatformActivity[]; truncated: boolean }>(
    `${platformWorkbenchApi.activities.path}?${query}`,
    { signal }
  );
}

export function platformActivityHref(operationId: string) {
  return `/activity?${new URLSearchParams({ operation: operationId })}`;
}

export function readPlatformActivity(operationId: string, signal: AbortSignal) {
  const path = platformWorkbenchApi.activity.path.replace("{workflow_id}", segment(operationId));
  return apiFetch<PlatformActivity>(path, { signal });
}
export type CellCreateRequest = { name: string; description?: string; request_key: string };
export type CellCreated = {
  cell_id: string;
  name: string;
  description?: string | null;
  home_folder: string;
  b2_prefix: string;
  bucket: string;
  approved_by: string;
  created_at: string;
};
export type CellPackageRequest = {
  name: string;
  description?: string | null;
  package_format?: string;
  extract_archive?: boolean;
  request_key: string;
  expected_membership_revision: string;
  placement_digest?: string;
  members: { occurrence_id: string; shown_version_id: string }[];
};
export type PackageDestination = {
  package_path: string;
  metadata_path: string;
  members: { path: string; relative_path: string }[];
  placement_digest: string;
};
export type CellPackageStarted = { operation_id: string; package_id: string; decision_id: string };
export type CellPackageReceipt = {
  package_id: string;
  cell_id: string;
  pack_path: string;
  membership_revision: string;
  plan_digest: string;
  receipt_id: string;
  source_count?: number;
  sources_removed?: number;
  placement_mode?: "in_place";
  members: {
    source_id: string | null;
    version_id: string;
    b2_key: string;
    bucket_file?: string;
    storage_uri?: string;
    destination_version?: string;
    sha256?: string;
  }[];
  placed_at: string;
};
export type CursorQuery = { cursor?: string; limit?: number };
export type CursorPage<T> = { items: T[]; next_cursor?: string | number | null };

export type SourceRoot = { root_id: string; provider: string; label: string };
export type SourceEntry = {
  source_id?: string;
  occurrence_id?: string;
  version_id?: string;
  location: string;
  path: string;
  name: string;
  type: string;
  size?: number;
  is_folder: boolean;
  device?: string | null;
};
export type SourceDetail = SourceEntry & {
  versions: { version_id: string; observed_at: string; size: number }[];
  copies: SourceEntry[];
};
export type MemberPin = { source_id: string | null; occurrence_id: string; version_id: string };
export type CellDetails = CellCreated & {
  vault: string;
  index_revision: string;
  packages: {
    package_id: string;
    name: string;
    description?: string | null;
    members: string[];
    receipt: string | null;
    metadata_paths: string[];
  }[];
};
export type CellIndex = {
  cell_id: string;
  index_revision: string;
  packages: { package_id: string; members: (MemberPin & { relative_path: string })[] }[];
};
export type PlacedPackage = {
  package_id: string;
  cell_id: string;
  name: string;
  description?: string | null;
  members: MemberPin[];
  receipt: CellPackageReceipt | null;
  metadata_paths: string[];
  placement_status: "pending" | "placed" | "failed";
  metadata_status: "pending" | "written" | "failed";
};
export type CellPackageReadback = {
  cell: CellDetails;
  index: CellIndex;
  package: PlacedPackage;
};

function withCursor(path: string, query: CursorQuery, parameters = new URLSearchParams()) {
  if (query.cursor !== undefined) parameters.set("cursor", query.cursor);
  if (query.limit !== undefined) parameters.set("limit", String(query.limit));
  return parameters.size ? `${path}?${parameters}` : path;
}

const cellPath = (path: string, cellId: string) => path.replace("{cell_id}", segment(cellId));

export const sourceReads = {
  roots: (signal: AbortSignal) => apiFetch<CursorPage<SourceRoot>>(platformWorkbenchApi.sourceRoots.path, { signal }),
  tree: (rootId: string, path: string, query: CursorQuery, signal: AbortSignal) =>
    apiFetch<CursorPage<SourceEntry>>(
      withCursor(platformWorkbenchApi.sourceTree.path, query, new URLSearchParams({ root_id: rootId, path })),
      { signal }
    ),
  occurrence: (occurrenceId: string, signal: AbortSignal) =>
    apiFetch<SourceDetail>(
      platformWorkbenchApi.sourceOccurrence.path.replace("{occurrence_id}", segment(occurrenceId)),
      { signal }
    ),
};

export const cellOperations = {
  previewNewCellPlacement: (
    cell: CellCreateRequest,
    packages: Omit<CellPackageRequest, "expected_membership_revision" | "placement_digest">[]
  ) =>
    apiFetch<{ cell_id: string; index_revision: string; packages: PackageDestination[] }>(
      platformWorkbenchApi.newCellPlacementPreview.path, {
        method: platformWorkbenchApi.newCellPlacementPreview.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cell, packages }),
      },
    ),
  previewPlacement: (
    cellId: string,
    body: {
      expected_membership_revision: string;
      packages: Omit<CellPackageRequest, "expected_membership_revision" | "placement_digest">[];
    }
  ) =>
    apiFetch<{ packages: PackageDestination[] }>(cellPath(platformWorkbenchApi.cellPackagePreview.path, cellId), {
      method: platformWorkbenchApi.cellPackagePreview.method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  list: (query: CursorQuery, signal: AbortSignal) =>
    apiFetch<CursorPage<CellDetails>>(withCursor(platformWorkbenchApi.cells.path, query), { signal }),
  read: (cellId: string, signal: AbortSignal) =>
    apiFetch<CellDetails>(cellPath(platformWorkbenchApi.cell.path, cellId), { signal }),
  index: (cellId: string, signal: AbortSignal) =>
    apiFetch<CellIndex>(cellPath(platformWorkbenchApi.cellIndex.path, cellId), { signal }),
  readPackage: (packageId: string, signal: AbortSignal) =>
    apiFetch<PlacedPackage>(platformWorkbenchApi.package.path.replace("{package_id}", segment(packageId)), { signal }),
  create: (request: CellCreateRequest) =>
    apiFetch<CellCreated>(platformWorkbenchApi.cellCreate.path, {
      method: platformWorkbenchApi.cellCreate.method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    }),
  apply: (cellId: string, request: CellPackageRequest) =>
    apiFetch<CellPackageStarted>(cellPath(platformWorkbenchApi.cellPackageApply.path, cellId), {
      method: platformWorkbenchApi.cellPackageApply.method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    }),
};

export async function readCellPackagePlacement(
  cellId: string,
  packageId: string,
  signal: AbortSignal
): Promise<CellPackageReadback> {
  const [cell, index, placed] = await Promise.all([
    cellOperations.read(cellId, signal),
    cellOperations.index(cellId, signal),
    cellOperations.readPackage(packageId, signal),
  ]);
  return { cell, index, package: placed };
}

export type SmsSource = {
  processing_ready?: boolean;
  package_id?: string;
  cell_id?: string;
  cell_label?: string;
  holder?: string | null;
  source_id: string;
  file_name: string;
  b2_address: string;
  size: number;
  message_count?: number | null;
  backup_date?: string | null;
};
export type SmsChoice = "keep" | "always_remove";
export type SmsThreadPage = CursorPage<SmsThread> & {
  keep_total?: number | null;
  claimed_count?: string;
  encountered_count?: string;
};
export type SmsThread = {
  new_messages?: number;
  already_present?: number;
  preview?: { date: number; type: number; record_type: number; body?: string; sender?: string }[];
  decision?: SmsChoice | "review";
  thread_key: string;
  participants: string[];
  names: string[];
  sms: number;
  mms: number;
  first_date: number;
  last_date: number;
};
export type SmsRunRequest = { source_id: string; thread_keys: string[]; cell_id: string };
export type SmsHolderRequest = { backup_holder: string; device_owner?: string };
export type SmsCounts = { messages?: number; attachments?: number };
export type SmsRunStarted = { run_id: string; status: "running"; counts: SmsCounts; tables: string[] };
export type SmsRun = {
  workflow_status?: "running" | "completed" | "failed" | "unverified";
  cache_flushed_at?: string;
  rows_added?: number;
  rows_already_present?: number;
  run_id: string;
  source_file_name: string;
  source_b2_address: string;
  source_file_size: number;
  selected_threads: string[];
  created_at: string;
  status: "running" | "completed" | "failed";
  error?: string;
  backup_holder?: string;
  row_counts?: Record<string, number>;
  tables?: string[];
};
export type SmsMessage = Record<string, unknown> & { idx: number };
export type SmsAttachment = {
  index: number;
  message_index?: number | null;
  file_name: string;
  mime_type: string;
  byte_count: number;
  link: string;
};
export type SmsRunView = {
  run: SmsRun;
  messages: CursorPage<SmsMessage>;
  attachments: CursorPage<SmsAttachment>;
};

const smsRunPath = (path: string, runId: string) => path.replace("{run_id}", segment(runId));

export function processSmsBackup(sourceId: string, ownLines: string[]) {
  const route = platformWorkbenchApi.smsProcess;
  return apiFetch<{ pending_review?: number; export?: SmsRunStarted }>(
    route.path.replace("{source_id}", segment(sourceId)), {
      method: route.method,
      ...(ownLines.length ? {
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ own_lines: ownLines }),
      } : {}),
    });
}

export async function saveSmsChoices(choices: Map<string, SmsChoice>) {
  const headers = { "Content-Type": "application/json" };
  if (choices.size) {
    const keys = (kind: SmsChoice) => Array.from(choices, ([thread_key, choice]) =>
      choice === kind ? { thread_key } : null
    ).filter(Boolean);
    await apiFetch(platformWorkbenchApi.smsDecisions.path + "?append=true", {
      method: "PUT", headers, body: JSON.stringify({ keep: keys("keep"), always_remove: keys("always_remove") }),
    });
  }
}

export function finishSmsReview(sourceId: string, cellId: string, version: string) {
  return apiFetch<SmsRunStarted>(platformWorkbenchApi.smsStart.path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_id: sourceId, cell_id: cellId, reviewed_version: version, use_kept_threads: true }),
  });
}

export const smsReads = {
  review: (signal: AbortSignal) => apiFetch<CursorPage<SmsSource>>(platformWorkbenchApi.smsReview.path, { signal }),
  sources: (signal: AbortSignal) => apiFetch<CursorPage<SmsSource>>(platformWorkbenchApi.smsSources.path, { signal }),
  threads: (sourceId: string, signal: AbortSignal) =>
    apiFetch<SmsThreadPage & { cell_id: string; version: string }>(platformWorkbenchApi.smsThreads.path.replace("{source_id}", segment(sourceId)), {
      signal,
    }),
  runs: (sourceId: string, signal: AbortSignal) =>
    apiFetch<CursorPage<SmsRun>>(`${platformWorkbenchApi.smsRuns.path}?source_id=${segment(sourceId)}`, { signal }),
  run: (runId: string, signal: AbortSignal) =>
    apiFetch<SmsRun>(smsRunPath(platformWorkbenchApi.smsRun.path, runId), { signal }),
  messages: (runId: string, cursor: string | number, signal: AbortSignal) =>
    apiFetch<CursorPage<SmsMessage>>(
      `${smsRunPath(platformWorkbenchApi.smsMessages.path, runId)}?cursor=${segment(cursor)}`,
      { signal }
    ),
  attachments: (runId: string, signal: AbortSignal) =>
    apiFetch<CursorPage<SmsAttachment>>(smsRunPath(platformWorkbenchApi.smsAttachments.path, runId), { signal }),
};

export function smsRunRequest(sourceId: string, threadKeys: Iterable<string>, cellId: string): SmsRunRequest {
  return { source_id: sourceId, thread_keys: Array.from(threadKeys), cell_id: cellId };
}

export function smsHolderRequest(runId: string, holder: string) {
  const operation = platformWorkbenchApi.smsHolder;
  const body: SmsHolderRequest = { backup_holder: holder.trim() };
  return { method: operation.method, path: operation.path.replace("{run_id}", segment(runId)), body };
}

export function smsParticipants(thread: SmsThread) {
  return thread.participants.map((number, index) => ({ number, name: thread.names[index] || number }));
}

export function smsAttachmentPath(runId: string, index: number) {
  return smsRunPath(platformWorkbenchApi.smsAttachmentContent.path, runId).replace("{index}", segment(index));
}

export function smsRunCounts(run: SmsRun): SmsCounts {
  if (run.status === "running") return {};
  return {
    messages: run.row_counts?.[run.run_id],
    attachments: run.row_counts?.[`${run.run_id}_import_attachments`],
  };
}

export function smsDate(seconds: number | undefined) {
  return seconds === undefined || seconds === 0 ? undefined : seconds * 1000;
}

export function smsMessageDisplay(row: SmsMessage) {
  const field = (key: string) => (typeof row[key] === "string" ? (row[key] as string) : undefined);
  return {
    sender: field("contact_name") || field("sender") || field("address"),
    text: field("body") || field("subject"),
    date: smsDate(typeof row.date === "number" ? row.date : undefined),
  };
}

export type ExtractionRunRequest = { sms_run_id: string; thread_key: string } | { package_id: string };
export type ExtractionRunStarted = { extraction_run_id: string; operation_id: string };
export type ReviewCandidateType =
  "assertion" | "event_candidate" | "observation" | "recollection" | "thought" | "question" | "evidence_lead";
export type ReviewCandidateQuery = CursorQuery & {
  extraction_run_id?: string;
  status?: string;
  type?: ReviewCandidateType;
};
export type ReviewCandidateSummary = {
  id: string;
  type: ReviewCandidateType;
  statement: string;
  status: string;
  extraction_run_id: string;
};
export type ReviewCandidate = ReviewCandidateSummary & {
  payload: Record<string, unknown>;
  source: {
    exact_text: string;
    run_id: string;
    row_indexes: number[];
    conversation: { row_index: number; speaker?: string; date?: string; text: string }[];
  };
};
export type ReviewDecisionRequest =
  | { action: "accept" | "reject" | "defer"; note?: string }
  | { action: "edit"; edited: Record<string, unknown>; note?: string };
export type ReviewDecisionReceipt = {
  decision_id: string;
  subject: string;
  action: ReviewDecisionRequest["action"];
  acted_by: string;
  decided_at: string;
  note?: string | null;
  edited?: Record<string, unknown> | null;
};

export function reviewDecisionRequest(action: "edit", edited: Record<string, unknown>): ReviewDecisionRequest {
  return { action, edited };
}

export async function createSmsExport(table: string, ids: string[], title?: string, notes?: string, threads?: string[], groups?: { table: string; ids: string[] }[], evidence = false) {
  const res = await fetch("/v1/sms/exports", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ table, ids, threads, title, notes, groups, evidence }),
  });
  if (!res.ok) throw new Error((await res.json()).detail || "Export failed");
  return res.json() as Promise<{ export_id: string; message_count: number; attachment_count: number }>;
}

export async function fetchSmsExport(exportId: string) {
  const res = await fetch(`/v1/sms/exports/${exportId}`);
  if (!res.ok) throw new Error("Export not found");
  return res.json();
}