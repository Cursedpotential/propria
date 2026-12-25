import type { Message, MessageWindowRequest } from "./message-workspace-data";

export type MessageAiScope = Pick<
  MessageWindowRequest,
  "table" | "address" | "q" | "from" | "to" | "mode" | "contact" | "platform" | "device" | "direction"
>;
export type MessageAiQuery = Pick<
  MessageAiScope,
  "contact" | "platform" | "device" | "direction" | "from" | "to" | "mode"
> & {
  table?: string;
  query?: string;
  offset: number;
  limit: number;
};

function recordKey(id: string): string {
  return btoa(String.fromCharCode(...new TextEncoder().encode(id)))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");
}

export function normalizedMessageRecordHref(id: string): string {
  const table = id.startsWith("katrina_message:") ? "katrina_message" : "message";
  return `/v1/sms/tables/${table}/records/${recordKey(id)}`;
}

export function messageCitation(table: string, row: Message) {
  const key = recordKey(row.id);
  return {
    id: row.id,
    date: row.date,
    contact: row.annotation?.display_name || row.annotation?.contact_name || row.contact_name || row.sender,
    original_address: row.counterpart || row.sender_number,
    platform: row.platform,
    direction: row.direction,
    message_excerpt: row.body?.slice(0, 1000) ?? "",
    excerpt_truncated: (row.body?.length || 0) > 1000,
    exact_record_url:
      table === "message" || table === "katrina_message"
        ? normalizedMessageRecordHref(row.id)
        : `/v1/sms/tables/${encodeURIComponent(table)}/raw-records/${key}`,
    original_raw_url: row.source?.raw_href,
    original_file_url: row.source?.href,
    original_source_version: row.source?.version,
    original_source_record: row.source?.record,
  };
}

/** Derive a bounded request, preserving every active user scope constraint. */
export function buildMessageAiWindow(
  scope: MessageAiScope,
  allMessages: boolean,
  args: MessageAiQuery
): MessageWindowRequest {
  if (!allMessages && args.table && args.table !== scope.table) {
    throw new Error("Other tables require the user to enable all-messages search.");
  }
  if (
    !Number.isSafeInteger(args.offset) ||
    args.offset < 0 ||
    args.offset > 2000 ||
    !Number.isSafeInteger(args.limit) ||
    args.limit < 1 ||
    args.limit > 12
  ) {
    throw new Error("AI search pagination is limited to 12 messages at a time.");
  }
  if (!allMessages && scope.q?.trim() && args.query && args.query !== scope.q) {
    throw new Error("Keep the current text filter or explicitly clear the filter/use all messages.");
  }
  const request: MessageWindowRequest = {
    table: allMessages ? args.table || scope.table : scope.table,
    address: allMessages ? undefined : scope.address,
    q: args.query || (allMessages ? undefined : scope.q),
    contact: allMessages ? args.contact : scope.contact || args.contact,
    platform: allMessages ? args.platform : scope.platform || args.platform,
    device: allMessages ? args.device : scope.device || args.device,
    direction: allMessages ? args.direction : scope.direction || args.direction,
    from: allMessages ? args.from : scope.from || args.from,
    to: allMessages ? args.to : scope.to || args.to,
    mode: !allMessages && scope.q ? scope.mode : args.mode || scope.mode,
    offset: args.offset,
    limit: args.limit,
    sort: "desc",
  };
  if (!request.q && !request.contact && !request.from && !request.to && !request.address) {
    throw new Error("Enter a search term, a contact, time bound or select a conversation before retrieving messages.");
  }
  return request;
}
