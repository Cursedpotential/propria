import type { MessageAiScope } from "./message-ai-scope";

const rawTables = [
  "sms_raw",
  "katrina_sms_raw",
  "imessage_raw",
  "google_voice_raw",
  "textnow_raw",
  "facebook_raw",
] as const;
export type SemanticRawTable = (typeof rawTables)[number];
export interface SemanticMessageRequest {
  query: string;
  source_table?: SemanticRawTable;
  thread?: string;
}
export interface SemanticMessagePiece {
  message?: string | null;
  raw: string;
  pin: string;
  source_version: string;
  date?: string | null;
  time_status?: string | null;
  start: number;
  end: number;
  excerpt?: string | null;
  excerpt_truncated?: boolean;
}
export interface SemanticMessageHit {
  thread: string;
  source_table?: SemanticRawTable | null;
  distance: number;
  pieces: SemanticMessagePiece[];
}
export interface SemanticCoverage {
  status?: string;
  indexed_passages?: number;
  indexed_partitions?: number;
  registered_records?: number;
  anchor_mentions?: number;
  exact_count?: boolean;
}
export interface SemanticMessageResult {
  hits: SemanticMessageHit[];
  coverage?: SemanticCoverage;
}

function rawTable(table: string): SemanticRawTable | undefined {
  return rawTables.find((candidate) => candidate === table);
}

/** The server currently ranks one corpus and optional native conversation only.
 * Fail closed rather than dropping a user's filter and labeling it scoped search. */
export function buildSemanticMessageRequest(
  scope: MessageAiScope,
  allMessages: boolean,
  query: string,
  table?: string,
  thread?: string
): SemanticMessageRequest {
  const text = query.trim();
  if (!text || Array.from(text).length > 2400) throw new Error("Enter a natural-language query of 1–2400 characters.");
  if (!allMessages && table && table !== scope.table) {
    throw new Error("Other message sources require the owner to enable All messages.");
  }
  if (!allMessages && thread && thread !== scope.address) {
    throw new Error("A different conversation requires the owner to enable All messages.");
  }
  if (
    !allMessages &&
    [scope.q, scope.from, scope.to, scope.contact, scope.platform, scope.device, scope.direction].some(Boolean)
  ) {
    throw new Error(
      "Semantic search cannot yet apply the active text, date, contact, platform, device or direction filters. Clear those filters or explicitly enable All messages."
    );
  }
  const selected = allMessages ? table || scope.table : scope.table;
  if (selected === "katrina_message") {
    throw new Error("Semantic search is not enabled for Katrina Device (Normalized). Use the text filters instead.");
  }
  const source = rawTable(selected);
  if (!source && selected !== "message") throw new Error("Choose a registered semantic message source.");
  const selectedThread = allMessages ? thread : scope.address;
  if (selectedThread && ((!source && !selectedThread.startsWith("thread:")) || selectedThread.length > 512)) {
    throw new Error("Choose a valid exact conversation identity.");
  }
  return {
    query: text,
    ...(source ? { source_table: source } : {}),
    ...(selectedThread ? { thread: selectedThread } : {}),
  };
}

/** A visible collapsed raw conversation may represent several native keys.
 * The semantic server does not yet rank an alias set as one scope. */
export function assertSemanticConversation(
  request: SemanticMessageRequest,
  conversations: { address: string; aliases?: string[] }[]
) {
  if (!request.source_table || !request.thread) return;
  const selected = conversations.find((item) => item.address === request.thread);
  if (!selected)
    throw new Error(
      "The selected native conversation is unavailable; choose the source without a conversation filter."
    );
  if (new Set([selected.address, ...(selected.aliases ?? [])]).size > 1) {
    throw new Error(
      "This conversation includes multiple original aliases that semantic ranking cannot combine yet. Explicitly search the entire selected source instead."
    );
  }
}

export async function searchSemanticMessages(
  request: SemanticMessageRequest,
  signal?: AbortSignal
): Promise<SemanticMessageResult> {
  const response = await fetch("/v1/sms/semantic-search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    credentials: "same-origin",
    signal,
  });
  if (!response.ok) {
    const error = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(error?.detail || `Semantic message search failed (${response.status}).`);
  }
  const result = (await response.json()) as SemanticMessageResult;
  if (!Array.isArray(result.hits) || result.hits.length > 20) throw new Error("Invalid semantic result.");
  for (const hit of result.hits) {
    if (
      (hit.source_table || undefined) !== request.source_table ||
      (request.thread && hit.thread !== request.thread) ||
      !Number.isFinite(hit.distance) ||
      !Array.isArray(hit.pieces)
    ) {
      throw new Error("Semantic result did not match the requested corpus or conversation.");
    }
    for (const piece of hit.pieces) {
      if (
        typeof piece.raw !== "string" ||
        !rawTable(piece.raw.split(":")[0]) ||
        !piece.source_version ||
        !piece.pin ||
        !Number.isSafeInteger(piece.start) ||
        !Number.isSafeInteger(piece.end) ||
        piece.start < 0 ||
        piece.end <= piece.start ||
        (request.source_table
          ? !piece.raw.startsWith(`${request.source_table}:`)
          : !piece.message?.startsWith("message:"))
      ) {
        throw new Error("Semantic result lacks an exact verified source anchor.");
      }
    }
  }
  return result;
}

function recordKey(id: string) {
  return btoa(String.fromCharCode(...new TextEncoder().encode(id)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

/** A verified embedding hit identifies source spans, not an assertion of fact.
 * Never pass the complete native raw record to a chat model as an excerpt. */
export function semanticCitation(hit: SemanticMessageHit, piece: SemanticMessagePiece) {
  const table = hit.source_table || "message";
  const id = hit.source_table ? piece.raw : piece.message!;
  const raw = rawTable(piece.raw.split(":")[0]);
  if (!raw) throw new Error("Unknown source record type.");
  const rawUrl = `/v1/sms/tables/${raw}/raw-records/${recordKey(piece.raw)}`;
  return {
    id,
    thread: hit.thread,
    table,
    date: piece.date ?? null,
    time_status: piece.time_status ?? null,
    original_source_version: piece.source_version,
    original_source_record: piece.raw,
    original_raw_url: rawUrl,
    exact_record_url: hit.source_table ? rawUrl : `/v1/sms/tables/message/records/${recordKey(id)}`,
    revision: piece.pin,
    span: { start: piece.start, end: piece.end },
    excerpt: typeof piece.excerpt === "string" ? Array.from(piece.excerpt).slice(0, 500).join("") : null,
    excerpt_truncated: piece.excerpt_truncated === true,
    distance: hit.distance,
  };
}
