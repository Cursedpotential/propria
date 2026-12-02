// Draft Workbench mapping for the December 2 Platform OpenAPI handoff.
// SMS paths are published in Platform OpenAPI. The new review schemas are draft.
import { apiFetch } from "./api-client";

const segment = (value: string | number) => encodeURIComponent(value);

function operation<Status extends "published" | "planned" | "missing">(
  status: Status,
  method: "GET" | "POST" | "PUT",
  path: string,
) {
  return { status, method, path } as const;
}

export const platformWorkbenchApi = {
  smsSources: operation("published", "GET", "/v1/sms/sources"),
  smsThreads: operation("published", "GET", "/v1/sms/sources/{source_id}/threads"),
  smsStart: operation("published", "POST", "/v1/sms/runs"),
  smsRuns: operation("published", "GET", "/v1/sms/runs"),
  smsRun: operation("published", "GET", "/v1/sms/runs/{run_id}"),
  smsMessages: operation("published", "GET", "/v1/sms/runs/{run_id}/messages"),
  smsAttachments: operation("published", "GET", "/v1/sms/runs/{run_id}/attachments"),
  smsAttachmentContent: operation("published", "GET", "/v1/sms/runs/{run_id}/attachments/{index}/content"),
  smsHolder: operation("missing", "PUT", "/v1/sms/runs/{run_id}/holder"),
  cells: operation("planned", "GET", "/v1/cells"),
  cell: operation("planned", "GET", "/v1/cells/{cell_id}"),
  cellCreate: operation("planned", "POST", "/v1/cells"),
  cellPackageApply: operation("planned", "POST", "/v1/cells/{cell_id}/packages"),
  cellIndex: operation("planned", "GET", "/v1/cells/{cell_id}/index"),
  package: operation("planned", "GET", "/v1/packages/{package_id}"),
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
  request_key: string;
  expected_membership_revision: string;
  members: { occurrence_id: string; shown_version_id: string }[];
};
export type CellPackageStarted = { operation_id: string; package_id: string; decision_id: string };
export type CellPackageReceipt = {
  package_id: string;
  cell_id: string;
  pack_path: string;
  membership_revision: string;
  plan_digest: string;
  receipt_id: string;
  members: { source_id: string; version_id: string; b2_key: string; bucket_file: string }[];
  placed_at: string;
};
export type CursorQuery = { cursor?: string; limit?: number };
export type CursorPage<T> = { items: T[]; next_cursor?: string | number | null };

export type SmsSource = {
  source_id: string;
  file_name: string;
  b2_address: string;
  size: number;
  message_count?: number | null;
  backup_date?: string | null;
};
export type SmsThread = {
  thread_key: string;
  participants: string[];
  names: string[];
  sms: number;
  mms: number;
  first_date: number;
  last_date: number;
};
export type SmsRunRequest = { source_id: string; thread_keys: string[] };
export type SmsHolderRequest = { backup_holder: string; device_owner?: string };
export type SmsCounts = { messages?: number; attachments?: number };
export type SmsRunStarted = { run_id: string; status: "running"; counts: SmsCounts; tables: string[] };
export type SmsRun = {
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

export const smsReads = {
  sources: (signal: AbortSignal) => apiFetch<CursorPage<SmsSource>>(platformWorkbenchApi.smsSources.path, { signal }),
  threads: (sourceId: string, signal: AbortSignal) => apiFetch<CursorPage<SmsThread>>(
    platformWorkbenchApi.smsThreads.path.replace("{source_id}", segment(sourceId)), { signal },
  ),
  runs: (sourceId: string, signal: AbortSignal) => apiFetch<CursorPage<SmsRun>>(
    `${platformWorkbenchApi.smsRuns.path}?source_id=${segment(sourceId)}`, { signal },
  ),
  run: (runId: string, signal: AbortSignal) => apiFetch<SmsRun>(smsRunPath(platformWorkbenchApi.smsRun.path, runId), { signal }),
  messages: (runId: string, cursor: string | number, signal: AbortSignal) => apiFetch<CursorPage<SmsMessage>>(
    `${smsRunPath(platformWorkbenchApi.smsMessages.path, runId)}?cursor=${segment(cursor)}`, { signal },
  ),
  attachments: (runId: string, signal: AbortSignal) => apiFetch<CursorPage<SmsAttachment>>(
    smsRunPath(platformWorkbenchApi.smsAttachments.path, runId), { signal },
  ),
};

export function smsRunRequest(sourceId: string, threadKeys: Iterable<string>): SmsRunRequest {
  return { source_id: sourceId, thread_keys: Array.from(threadKeys) };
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
  return smsRunPath(platformWorkbenchApi.smsAttachmentContent.path, runId)
    .replace("{index}", segment(index));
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
  const field = (key: string) => typeof row[key] === "string" ? row[key] as string : undefined;
  return {
    sender: field("contact_name") || field("sender") || field("address"),
    text: field("body") || field("subject"),
    date: smsDate(typeof row.date === "number" ? row.date : undefined),
  };
}

export type ExtractionRunRequest = { sms_run_id: string; thread_key: string } | { package_id: string };
export type ExtractionRunStarted = { extraction_run_id: string; operation_id: string };
export type ReviewCandidateType =
  | "assertion" | "event_candidate" | "observation" | "recollection"
  | "thought" | "question" | "evidence_lead";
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
