// Shared message workspace contract. Platform transport preserves authenticated
// source-file and attachment links; never put service credentials in this bundle.
export interface MessageTable {
  id: string;
  label: string;
  kind: string;
  total: number;
}
export interface MessageConversation {
  address: string;
  aliases?: string[];
  type?: string;
  contact_name?: string;
  message_count: number;
  last_date?: string;
}
export interface MessageAnnotation {
  revision: number;
  important: boolean;
  sentiment: "" | "positive" | "negative" | "neutral";
  disputed: boolean;
  notes: string;
  reviewed: boolean;
  case_relevant: boolean;
  display_name?: string | null;
  contact_id?: string | null;
  contact_name?: string | null;
}
export interface MessageAttachment {
  media_id: string;
  mime: string;
  original_name: string;
  href?: string;
  streamable: boolean;
}
export interface Message {
  id: string;
  table?: string;
  date?: string | null;
  body?: string | null;
  sender?: string | null;
  sender_id?: string | null;
  sender_number?: string | null;
  direction?: string | null;
  counterpart?: string | null;
  original_address?: string | null;
  addresses?: (string | { name?: string; normalized_value?: string })[];
  contact_name?: string | null;
  platform?: string | null;
  kind?: string | null;
  device_name?: string | null;
  device_line?: string | null;
  thread?: string | null;
  recipients?: (string | null)[];
  recipient_names?: (string | null)[];
  recipient_ids?: string[];
  attachments?: MessageAttachment[];
  annotation?: MessageAnnotation;
  lexical_score?: number;
  source_time_status?: string | null;
  source_time?: unknown;
  screenshot?: unknown;
  holder_direction_uncertain?: boolean;
  source?: {
    record?: string;
    name?: string;
    location?: string;
    version?: string;
    member?: string;
    position?: number;
    href?: string;
    raw_href?: string;
    cell_id?: string | null;
    kind?: string | null;
  };
}
export type MessageSearchMode = "standard" | "literal" | "fuzzy";
export type MessageSearchBackend = "bm25" | "literal_fallback" | "literal" | "fuzzy" | "fuzzy_indexed";
export interface MessageWindowRequest {
  table: string;
  address?: string;
  q?: string;
  offset: number;
  limit: number;
  from?: string;
  to?: string;
  mode?: MessageSearchMode;
  contact?: string;
  platform?: string;
  device?: string;
  direction?: string;
  sort?: "asc" | "desc" | "date" | "date_asc" | "date_desc" | "relevance";
}
export interface MessageWindow {
  items: Message[];
  total?: number;
  next_offset?: number | null;
  search_backend?: MessageSearchBackend;
}
export interface MessageExportGroup {
  table: string;
  ids: string[];
}
export interface MessageExportOptions {
  title?: string;
  notes?: string;
  evidence?: boolean;
}
export type MessageExportFormat = "html" | "csv" | "json" | "sqlite";
export interface MessageExport {
  export_id: string;
  message_count: number;
  attachment_count: number;
  duplicates_removed?: number;
  downloadUrl: string;
  printUrl: string;
}
export type MessageFacetDimension = "contact" | "platform" | "device" | "direction";
export interface MessageFacetOption {
  value: string;
  label: string;
}
export interface MessageFacetResponse {
  items: MessageFacetOption[];
  has_more: boolean;
}
export interface MessageFacetRequest {
  table: string;
  address?: string;
  dimension: MessageFacetDimension;
  q?: string;
}
export interface MessageWorkspaceData {
  listTables(signal?: AbortSignal): Promise<{ items: MessageTable[] }>;
  listConversations(table: string, signal?: AbortSignal): Promise<{ items: MessageConversation[] }>;
  listFacets(input: MessageFacetRequest, signal?: AbortSignal): Promise<MessageFacetResponse>;
  readWindow(request: MessageWindowRequest, signal?: AbortSignal): Promise<MessageWindow>;
  listContacts(
    query: string,
    signal?: AbortSignal
  ): Promise<{ items: { id: string; name: string; canonical_name?: string | null }[] }>;
  getAnnotation(message: Message, signal?: AbortSignal): Promise<MessageAnnotation>;
  saveAnnotation(
    message: Message,
    patch: Partial<MessageAnnotation> & { revision: number },
    signal?: AbortSignal
  ): Promise<MessageAnnotation>;
  createExport(
    groups: MessageExportGroup[],
    options?: MessageExportOptions,
    signal?: AbortSignal
  ): Promise<MessageExport>;
  cleanupExport(id: string, signal?: AbortSignal): Promise<void>;
  downloadUrl(id: string, format?: MessageExportFormat): string;
  printUrl(id: string): string;
}

async function request<T>(path: string, signal?: AbortSignal, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, { ...init, signal, credentials: "same-origin" });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(body?.detail || `Message request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
function apiTable(table: string) {
  return `/v1/sms/tables/${encodeURIComponent(table)}`;
}
function exportPath(id: string) {
  return `/v1/sms/exports/${encodeURIComponent(id)}`;
}
function annotationId(message: Message) {
  if (!message.id.includes(":")) throw new Error("Select a message with a complete original record identity.");
  return message.id;
}
function annotationDefaults(note: Partial<MessageAnnotation>): MessageAnnotation {
  return {
    revision: 0,
    important: false,
    sentiment: "",
    disputed: false,
    notes: "",
    reviewed: false,
    case_relevant: false,
    ...note,
  };
}

export const messageWorkspaceData: MessageWorkspaceData = {
  listTables: (signal) => request("/v1/sms/tables", signal),
  listConversations: (table, signal) => request(`${apiTable(table)}/conversations`, signal),
  listFacets: ({ table, address, dimension, q }, signal) => {
    const parameters = new URLSearchParams({ dimension, limit: "100" });
    if (address) parameters.set("address", address);
    if (q?.trim()) parameters.set("q", q.trim());
    return request(`${apiTable(table)}/facets?${parameters}`, signal);
  },
  async readWindow(input, signal) {
    const { table, address, offset, limit, ...filters } = input;
    if (!Number.isSafeInteger(offset) || offset < 0 || !Number.isSafeInteger(limit) || limit < 1 || limit > 250) {
      throw new Error("Invalid message window.");
    }
    const parameters = new URLSearchParams({ offset: String(offset), limit: String(limit) });
    for (const [key, value] of Object.entries(filters)) {
      if (value !== null && value !== undefined && value !== "") parameters.set(key, String(value));
    }
    if (address) {
      parameters.set("address", address);
      const page = await request<{
        items: { message: Message }[];
        total: number;
        search_backend?: MessageSearchBackend;
      }>(`${apiTable(table)}/messages?${parameters}`, signal);
      return {
        items: page.items.map((item) => ({ ...item.message, table })),
        total: page.total,
        next_offset: offset + limit < page.total ? offset + limit : null,
        search_backend: page.search_backend,
      };
    }
    const page = await request<MessageWindow>(`${apiTable(table)}/window?${parameters}`, signal);
    return { ...page, items: page.items.map((item) => ({ ...item, table })) };
  },
  listContacts: (query, signal) => request("/v1/sms/contacts?" + new URLSearchParams({ q: query }), signal),
  async getAnnotation(message, signal) {
    const query = new URLSearchParams({ message_id: annotationId(message) });
    return annotationDefaults(await request<Partial<MessageAnnotation>>(`/v1/sms/annotation?${query}`, signal));
  },
  async saveAnnotation(message, patch, signal) {
    // Do not silently overwrite unrelated fields on a partial edit. Retain the
    // caller's revision; concurrent edits will fail rather than clobber changes.
    const current = await this.getAnnotation(message, signal);
    if (current.revision !== patch.revision) throw new Error("This note changed. Reopen the message.");
    const { revision, contact_name: _derivedName, ...values } = { ...current, ...patch };
    const body = { message_id: annotationId(message), expected_revision: revision, ...values };
    return annotationDefaults(
      await request<Partial<MessageAnnotation>>("/v1/sms/annotation", signal, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      })
    );
  },
  async createExport(groups, options = {}, signal) {
    if (!groups.length || groups.some((group) => !group.ids.length)) throw new Error("Select messages to export.");
    const result = await request<Omit<MessageExport, "downloadUrl" | "printUrl">>("/v1/sms/exports", signal, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        table: groups[0].table,
        ids: groups.length === 1 ? groups[0].ids : [],
        ...options,
        ...(groups.length > 1 ? { groups } : {}),
      }),
    });
    return { ...result, downloadUrl: this.downloadUrl(result.export_id), printUrl: this.printUrl(result.export_id) };
  },
  async cleanupExport(id, signal) {
    const result = await fetch(exportPath(id), { method: "DELETE", credentials: "same-origin", signal });
    if (!result.ok && result.status !== 404) throw new Error(`Export cleanup failed (${result.status})`);
  },
  downloadUrl: (id, format) =>
    format ? `${exportPath(id)}/download?${new URLSearchParams({ format })}` : `${exportPath(id)}/pack`,
  printUrl: (id) => `/sms/print/${encodeURIComponent(id)}`,
};
