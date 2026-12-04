// Byline: Claude Code · Sonnet · 2026-10-02
// Client for the mobile Imported view (/api/imported/*). Read-only: every call here is a GET.
// The Review decision on a preview stays on the existing Review client (decideProffer).
import { ApiError } from "@/lib/api-client";
import type { ImportedUnit, UnitMessagePage, UnitRecord } from "./unit-workspace-types";

export const IMPORTED_MESSAGE_PAGE_SIZE = 40;

const API_BASE = import.meta.env.VITE_API_URL || "";

export type SourceStatus =
  "committed" | "awaiting_review" | "parked" | "failed" | "running" | "not_finished" | "skipped";

export interface ImportedSource {
  id: string;
  file_name: string;
  casevault_key: string;
  format: "SMS" | "Calls" | "Facebook" | "Other";
  device: string | null;
  owner: string | null;
  owner_name: string | null;
  files: number;
  raw: number;
  normalized: number;
  committed: number;
  messages: number;
  calls: number;
  first_at: string | null;
  last_at: string | null;
  imported_at: string | null;
  status: SourceStatus;
  status_counts: Partial<Record<SourceStatus, number>>;
  /** Set when the source is a split parent backup: its conversations, and how they ended. */
  split: { total: number; done: number; failed: number; in_progress: number } | null;
  /** Failed attempts on files that later published (or are still open); detail only. */
  failed_attempts: number;
}

/** Each entry is an exact recorded source version, not an inferred duplicate. */
export interface ImportedSourceVersion {
  source_version_id: string;
  source_key: string;
  export_key: string;
  relation: "export_root" | "same_recorded_export";
  version_ordinal: number;
  acquired_at: string | null;
  published: boolean;
  approved: boolean;
  rejected: boolean;
  raw: number;
  normalized: number;
  messages: number;
  calls: number;
}
export interface ImportedSourceHistory {
  source_id: string;
  export_key: string;
  items: ImportedSourceVersion[];
  total: number;
  next_offset: number | null;
  relation_basis: "exact_recorded_export_key";
}

export interface SourcesPage {
  items: ImportedSource[];
  total: number;
  next_offset: number | null;
  totals: { files: number; raw: number; normalized: number; committed: number };
  run_state_available: boolean;
}

export interface Participant {
  id: string | null;
  label: string;
  mine: boolean;
  person: string | null;
  /** The registry person this number belongs to (a placeholder until the owner names it). */
  entity_id?: string | null;
  /** Still unconfirmed (a placeholder, or named only by a contact export). */
  unconfirmed?: boolean;
  /** The 10-digit number when nobody, or only a placeholder, carries it: "Who is this?" starts here. */
  number?: string | null;
}

export interface KnownPerson {
  entity_id: string;
  name: string;
  short: string;
  role: string;
}

export interface UnknownNumber {
  /** no_person: a number nobody carries yet. unconfirmed: a person still marked unconfirmed. */
  kind: "no_person" | "unconfirmed";
  entity_id: string | null;
  number: string | null;
  label: string;
  name: string | null;
  /** The name came from a contact export (not an "Unknown ..." placeholder), still unconfirmed. */
  named: boolean;
  messages: number;
  calls: number;
  total: number;
  last_at: string | null;
  /** Names a contact export gave this number; unconfirmed. */
  candidates: string[];
}

/** Where one imported record came from: the file, the conversation, and the thread to open. */
export interface RecordSource {
  file_name: string;
  casevault_key: string;
  export_file: string;
  format: string;
  device: string | null;
  owner: string | null;
  conversation: string;
  thread_id: string;
}

export type NumberRecord =
  | { type: "message"; id: string; at: string | null; source: RecordSource; message: ImportedMessage }
  | {
      type: "call";
      id: string;
      at: string | null;
      source: RecordSource;
      call: { kind: string; direction: string | null; missed: boolean; duration_s: number | null; with: Participant };
    };

export interface NumberRecordsPage {
  number: string;
  items: NumberRecord[];
  counts: { messages: number; calls: number } | null;
  next_cursor: string | null;
}

export interface NumberStatus {
  state: "known" | "unconfirmed" | "unknown";
  number: string;
  entity_id: string | null;
  label: string;
}

export interface ImportedThread {
  id: string;
  title: string;
  participants: Participant[];
  files: number;
  records: number;
  messages: number;
  calls: number;
  first_at: string | null;
  last_at: string | null;
  last_message: string;
  party: "first_party" | "third_party" | "mixed" | "unclassified";
  first_party_messages: number;
  third_party_messages: number;
}

export interface ThreadsPage {
  source: ImportedSource;
  items: ImportedThread[];
  next_offset: number | null;
}

export interface ImportedMessage {
  id: string;
  at: string | null;
  body: string;
  sender: Participant;
  outgoing: boolean;
  attribution?: {
    raw_sender: string | null;
    raw_recipients: string[];
    raw_participants: Record<string, unknown>[];
    direction?: "sent" | "received" | "unknown";
    source_owner: string | null;
    source_owner_basis: string;
    acquisition_basis: string;
    authorship_kind: string;
    basis: string;
    status: string;
    scope: string;
    source_version_id: string | null;
    generation_id: string | null;
    record_ordinal?: number | null;
    preview_handle: string | null;
  };
  party: "first_party" | "third_party" | null;
  attachments: number;
  certainty: string | null;
}

export interface MessagesPage {
  thread_id: string;
  source: Pick<ImportedSource, "id" | "file_name" | "format" | "device" | "owner" | "owner_name">;
  conversation: string;
  items: ImportedMessage[];
  older_cursor: string | null;
  newer_cursor: string | null;
  focus: string | null;
}

export interface ImportedCall {
  id: string;
  at: string | null;
  kind: string;
  direction: string | null;
  missed: boolean;
  duration_s: number | null;
  with: Participant;
  device: string | null;
}

export interface CallsPage {
  items: ImportedCall[];
  next_cursor: string | null;
  summary: {
    total: number;
    missed: number;
    incoming: number;
    outgoing: number;
    first_at: string | null;
    last_at: string | null;
  } | null;
  read_from: string;
}

export interface SearchHit {
  corpus?: string | null;
  source_kind?: string | null;
  source_format?: string | null;
  record_kind?: string | null;
  id: string;
  collection?: string;
  object_id?: string | null;
  body: string;
  sender: string;
  at: string | null;
  score: number;
  thread_id: string | null;
  /** Inputs: chunk citation coordinates. Output: native source-reader resolution; no message identity is inferred. */
  origin_system?: string | null;
  preview_handle?: string | null;
  source_version_ref?: string | null;
  source_version_id?: string | null;
  source_version_ids?: string[];
  source: string | null;
  format: string | null;
  device: string | null;
  /** Inputs: indexed chunk kind. Output: legacy conversation/call presentation; native navigation uses source coordinates above. */
  kind?: "conversation" | "call_log";
  message_count?: number | null;
}

export interface SearchPage {
  query: string;
  mode: "keyword" | "hybrid";
  items: SearchHit[];
  next_offset: number | null;
  note: string;
}

export interface ImportedSummary {
  matter_id: string;
  totals: {
    sources: number;
    files: number;
    raw: number;
    normalized: number;
    committed: number;
    messages: number;
    calls: number;
  };
  files_by_status: Partial<Record<SourceStatus, number>>;
  run_state_available: boolean;
  generated_at: string;
}

export interface ReviewQueueItem {
  preview_handle: string;
  title: string;
  file_name: string;
  format: string;
  device: string | null;
  owner: string | null;
  records: number;
  waiting_since: string | null;
}

async function getJson<T>(
  path: string,
  params: Record<string, string | number | undefined | null> = {},
  signal?: AbortSignal
): Promise<T> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  }
  const suffix = query.size ? `?${query.toString()}` : "";
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}${suffix}`, { signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("No connection. Check your signal and try again.", 0);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(
      typeof body.detail === "string" ? body.detail : `Request failed (${response.status})`,
      response.status,
      body
    );
  }
  return response.json() as Promise<T>;
}

/** Validate attribution before rendering a retained message.
 * Inputs: untrusted optional attribution. Output: whether consumed fields are safe.
 * Effects: none. Use at the HTTP boundary; missing direction/ordinal remain unknown.
 */
function validMessageAttribution(value: unknown): boolean {
  if (value === undefined || value === null) return true;
  if (typeof value !== "object" || Array.isArray(value)) return false;
  const a = value as Record<string, unknown>;
  if (
    !(a.raw_sender === null || typeof a.raw_sender === "string") ||
    !Array.isArray(a.raw_recipients) ||
    !a.raw_recipients.every((item) => typeof item === "string")
  )
    return false;
  const textFields = [
    "source_owner",
    "source_owner_basis",
    "acquisition_basis",
    "authorship_kind",
    "basis",
    "status",
    "scope",
    "source_version_id",
    "generation_id",
    "preview_handle",
  ];
  if (!textFields.every((key) => a[key] === undefined || a[key] === null || typeof a[key] === "string")) return false;
  return (
    (a.direction === undefined ||
      a.direction === null ||
      ["sent", "received", "unknown"].includes(a.direction as string)) &&
    (a.record_ordinal === undefined ||
      a.record_ordinal === null ||
      (Number.isSafeInteger(a.record_ordinal) && (a.record_ordinal as number) >= 0))
  );
}

export const importedApi = {
  /** Read server-resolved unit membership, not a filename grouping performed in the UI. */
  unit: (sourceId: string, threadId?: string | null, signal?: AbortSignal) =>
    getJson<ImportedUnit>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/unit`,
      { thread_id: threadId },
      signal
    ),
  /** Search all selected generation records before keyset pagination. Read-only. */
  unitMessages: (
    sourceId: string,
    params: { threadId?: string | null; memberId?: string | null; q?: string; cursor?: string | null },
    signal?: AbortSignal
  ) =>
    getJson<UnitMessagePage>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/unit/messages`,
      {
        thread_id: params.threadId,
        member_id: params.memberId,
        q: params.q,
        cursor: params.cursor,
        limit: 50,
      },
      signal
    ),
  /** Inspect the actual stored current or historical normalized record within this unit. */
  unitRecord: (sourceId: string, recordId: string, signal?: AbortSignal) =>
    getJson<UnitRecord>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/unit/records/${encodeURIComponent(recordId)}`,
      {},
      signal
    ),
  summary: (signal?: AbortSignal) => getJson<ImportedSummary>("/api/imported/summary", {}, signal),
  sources: (
    offset: number,
    format?: string,
    signal?: AbortSignal,
    filters?: { q?: string; status?: string; owner?: string }
  ) => getJson<SourcesPage>("/api/imported/sources", { limit: 20, offset, format, ...filters }, signal),
  sourceHistory: (sourceId: string, offset: number, signal?: AbortSignal) =>
    getJson<ImportedSourceHistory>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/history`,
      { limit: 30, offset },
      signal
    ),
  threads: (sourceId: string, offset: number, signal?: AbortSignal) =>
    getJson<ThreadsPage>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/threads`,
      { limit: 25, offset },
      signal
    ),
  messages: (
    threadId: string,
    params: { cursor?: string | null; around?: string | null; direction?: "before" | "after" },
    signal?: AbortSignal
  ) =>
    getJson<MessagesPage>(
      `/api/imported/threads/${encodeURIComponent(threadId)}/messages`,
      {
        limit: IMPORTED_MESSAGE_PAGE_SIZE,
        direction: params.direction ?? "before",
        cursor: params.cursor,
        around: params.around,
      },
      signal
    ).then((page) => {
      // Reject malformed or miscorrelated windows before the reader renders arbitrary rows.
      if (
        !page ||
        page.thread_id !== threadId ||
        typeof page.source?.id !== "string" ||
        typeof page.source?.file_name !== "string" ||
        !Array.isArray(page.items) ||
        page.items.length > IMPORTED_MESSAGE_PAGE_SIZE ||
        ![page.older_cursor, page.newer_cursor].every((cursor) => cursor === null || typeof cursor === "string") ||
        page.items.some(
          (message) =>
            !message ||
            typeof message.id !== "string" ||
            typeof message.body !== "string" ||
            typeof message.sender?.label !== "string" ||
            !Number.isInteger(message.attachments) ||
            !validMessageAttribution(message.attribution)
        )
      ) {
        throw new ApiError("The conversation response is incomplete or belongs to another thread.", 502);
      }
      if (
        params.around &&
        !params.cursor &&
        !page.items.some((message) => message.id.toLowerCase() === params.around!.toLowerCase())
      ) {
        throw new ApiError("The requested message was not returned by this conversation.", 404);
      }
      return page;
    }),
  calls: (cursor: string | null, signal?: AbortSignal) =>
    getJson<CallsPage>("/api/imported/calls", { limit: 40, cursor }, signal),
  identity: (signal?: AbortSignal) => getJson<{ people: KnownPerson[] }>("/api/imported/identity", {}, signal),
  unknownNumbers: (offset: number, q?: string, kind?: string, signal?: AbortSignal) =>
    getJson<{ items: UnknownNumber[]; total: number; next_offset: number | null }>(
      "/api/imported/unknown-numbers",
      { limit: 30, offset, q, kind },
      signal
    ),
  numberStatus: (numbers: string[], signal?: AbortSignal) => {
    const query = new URLSearchParams();
    numbers.forEach((value) => query.append("numbers", value));
    return getJson<{ items: Record<string, NumberStatus> }>(
      `/api/imported/number-status?${query.toString()}`,
      {},
      signal
    );
  },
  numberRecords: (number: string, cursor: string | null, signal?: AbortSignal) =>
    getJson<NumberRecordsPage>("/api/imported/number-records", { number, cursor, limit: 25 }, signal),
  reviewQueue: (signal?: AbortSignal) =>
    getJson<{ items: ReviewQueueItem[]; total: number }>("/api/imported/review-queue", {}, signal),
};
