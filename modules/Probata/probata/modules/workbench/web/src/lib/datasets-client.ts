/** Native dataset transport; all reads and mutations stay inside the selected dataset.
 * Inputs: exact dataset/document/generation identities and revision guards. Outputs: server records.
 * Effects: authenticated same-origin HTTP; use instead of historical catalogs or donor storage.
 */
import { ApiError } from "./api-client";

export type Fields = Record<string, unknown>;
export interface SourceVersion { matter_id: string; unit_id: string; occurrence_id: string; version_id: string; source_ref: string; provider_version_id?: string; source_kind: "ai_conversation" | "human_messaging" | "document" | "image" | "geodata"; attribution: "first_party" | "second_party" | "owner_ai" | "unknown"; metadata?: Fields }
export interface DatasetConfig { parser_id: string; parser_config: Fields; chunker_id: string; chunker_config: Fields; embedding_model_id: string | null; retrieval: { mode: string; top_k: number; [key: string]: unknown }; [key: string]: unknown }
export interface MetadataField { name: string; type: "text" | "number" | "boolean" | "date" | "json"; description?: string; required?: boolean }
export interface Dataset { id: string; name: string; description: string; revision: number; status: string; config: DatasetConfig; metadata_fields: MetadataField[]; created_at: string; updated_at: string; counts: { documents: number; chunks: number; artifacts: number } }
export interface DatasetDocument { id: string; name: string; source: SourceVersion; enabled: boolean; status: string; parser_id: string; parser_config: Fields; metadata: Fields; revision: number; created_at: string; updated_at: string; chunk_count?: number; processing_status?: string; generation_id?: string | null; active_run?: string | null; last_error?: string | null }
export interface DatasetChunk { id: string; document_id: string; content: string; generation_id: string; locator: Fields; source: SourceVersion; ordinal: number; enabled: boolean; status: string; revision: number; metadata: Fields; keywords: string[]; created_at: string; updated_at: string }
export interface DatasetArtifact { id: string; document_id?: string; kind: string; name: string; content: unknown; source_pins: Array<Fields>; metadata: Fields; revision?: number; created_at?: string; updated_at?: string }
export interface DatasetLog { id: string; operation?: string; action?: string; status?: string; message?: string; document_id?: string; created_at?: string; timestamp?: string; details?: Fields; [key: string]: unknown }
export interface DatasetPage<T> { items: T[]; next_cursor?: string | null; revision?: number }
export interface DatasetCapability { operation: string; available: boolean; reason?: string }
export interface DatasetCapabilities { operations: DatasetCapability[]; parsers?: Array<{ id: string; name?: string; available?: boolean; reason?: string }>; retrieval_modes?: Array<string | { id: string; available?: boolean; reason?: string }>; [key: string]: unknown }
export interface MetadataResponse { revision: number; fields: MetadataField[]; document_values: Array<{ document_id: string; values: Fields }> }
export interface RetrievalHit { chunk_id: string; chunk_revision?: number; document_id: string; content: string; score: number; rank: number; generation_id: string; locator: Fields; source: SourceVersion; metadata: Fields }
export interface RetrievalResponse { dataset_id: string; revision: number; mode: string; query: string; total: number; hits: RetrievalHit[]; complete: boolean }
export interface RevisionedDocument { dataset_revision: number; document: DatasetDocument }
export interface RevisionedChunk { dataset_revision: number; chunk: DatasetChunk }
export interface DatasetSourceSelection { name: string; source_ref: string; provider_version_id: string; root_id: string; key: string; expected_byte_length: number; expected_etag: string; selected_at: string }

/** Build shared Intake navigation while retaining the selected canonical source coordinates.
 * Inputs: current query and explicit view-specific changes; null removes only that key.
 * Output: /workspace URL. Effects: none; dataset and chunk IDs never replace canonical source pins.
 */
export function intakeWorkspaceHref(current: URLSearchParams, changes: Record<string, string | null | undefined> = {}): string {
  const next = new URLSearchParams(current);
  for (const [key, value] of Object.entries(changes)) {
    if (value === null) next.delete(key);
    else if (value !== undefined) next.set(key, value);
  }
  return `/workspace${next.size ? `?${next}` : ""}`;
}

const base = `${import.meta.env.VITE_API_URL || ""}/api/datasets`;
const idPath = (id: string) => `/${encodeURIComponent(id)}`;

/** Send one bounded, abortable dataset request and preserve explicit backend errors.
 * Inputs: relative route, method/body/signal. Output: parsed response. Effects: one HTTP call.
 * Pick for dataset operations; never follows a legacy source-catalog fallback.
 */
async function request<T>(path: string, options: { method?: string; body?: unknown; signal?: AbortSignal; idempotencyKey?: string } = {}): Promise<T> {
  const response = await fetch(`${base}${path}`, { method: options.method || "GET", credentials: "same-origin", signal: options.signal, headers: { ...(options.body === undefined ? {} : { "Content-Type": "application/json" }), ...(options.idempotencyKey ? { "Idempotency-Key": options.idempotencyKey } : {}) }, body: options.body === undefined ? undefined : JSON.stringify(options.body) });
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const record = body && typeof body === "object" ? body as Fields : {};
    const detail = record.detail;
    const error = detail && typeof detail === "object" ? detail as Fields : record;
    const message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((entry: { loc?: string[]; msg?: string }) => `${entry.loc?.join(" / ") || "Request"}: ${entry.msg || "Invalid value"}`).join("; ") : typeof error.message === "string" ? error.message : typeof error.reason === "string" ? error.reason : `Dataset request failed (${response.status}).`;
    throw new ApiError(message, response.status, body);
  }
  return body as T;
}

/** Encode bounded page/filter inputs without substituting missing identities. */
function query(values: Record<string, string | number | undefined>) { const params = new URLSearchParams(); Object.entries(values).forEach(([key, value]) => { if (value !== undefined && value !== "") params.set(key, String(value)); }); return params.size ? `?${params}` : ""; }

/** Dataset API operations; writes require the current server dataset revision. */
export const datasetsClient = {
  list: (cursor?: string, signal?: AbortSignal) => request<DatasetPage<Dataset>>(query({ cursor, limit: 40 }), { signal }),
  get: (id: string, signal?: AbortSignal) => request<Dataset>(idPath(id), { signal }),
  capabilities: (signal?: AbortSignal) => request<DatasetCapabilities>("/capabilities", { signal }),
  create: (body: { name: string; description?: string; config?: Partial<DatasetConfig> }) => request<Dataset>("", { method: "POST", body }),
  update: (id: string, body: { expected_revision: number; name?: string; description?: string; config?: DatasetConfig }) => request<Dataset>(idPath(id), { method: "PATCH", body }),
  remove: (id: string, revision: number) => request<Dataset>(`${idPath(id)}${query({ expected_revision: revision })}`, { method: "DELETE" }),
  documents: (id: string, cursor?: string, signal?: AbortSignal) => request<DatasetPage<DatasetDocument>>(`${idPath(id)}/documents${query({ cursor, limit: 50 })}`, { signal }),
  attach: (id: string, body: { expected_revision: number; name: string; source: SourceVersion; parser_id?: string; parser_config?: Fields; metadata?: Fields }) => request<RevisionedDocument>(`${idPath(id)}/documents`, { method: "POST", body }),
  /** Ask the owning server to resolve a freshly verified Sources selection into canonical membership. */
  linkSelection: (id: string, selection: DatasetSourceSelection, revision: number, options: { source_kind: SourceVersion["source_kind"]; attribution: SourceVersion["attribution"]; parser_id: string }) => request<RevisionedDocument>(`${idPath(id)}/documents/link`, { method: "POST", body: { expected_revision: revision, name: selection.name, source_ref: selection.source_ref, provider_version_id: selection.provider_version_id, root_id: selection.root_id, key: selection.key, expected_byte_length: selection.expected_byte_length, expected_etag: selection.expected_etag, ...options } }),
  /** Upload original bytes through the owning server writer with a dataset revision guard. */
  upload: async (id: string, file: File, revision: number, options: { source_kind: SourceVersion["source_kind"]; attribution: SourceVersion["attribution"]; parser_id: string }): Promise<RevisionedDocument> => {
    const form = new FormData(); form.append("file", file); form.append("expected_revision", String(revision));
    form.append("source_kind", options.source_kind); form.append("attribution", options.attribution); form.append("parser_id", options.parser_id);
    const response = await fetch(`${base}${idPath(id)}/documents/upload`, { method: "POST", body: form, credentials: "same-origin" });
    const body = await response.json();
    if (!response.ok) throw new ApiError(typeof body.detail === "string" ? body.detail : body.detail?.message || body.message || `Upload failed (${response.status}).`, response.status, body);
    return body;
  },
  /** Read only the selected document's exact server-resolved original version. */
  original: async (id: string, doc: string, signal?: AbortSignal): Promise<Blob> => {
    const response = await fetch(`${base}${idPath(id)}/documents${idPath(doc)}/original`, { credentials: "same-origin", signal });
    if (!response.ok) { const error = await response.json().catch(() => ({})); throw new ApiError(typeof error.detail === "string" ? error.detail : error.detail?.message || `Original unavailable (${response.status}).`, response.status, error); }
    return response.blob();
  },
  originalUrl: (id: string, doc: string) => `${base}${idPath(id)}/documents${idPath(doc)}/original`,
  updateDocument: (id: string, doc: string, body: { expected_revision: number; name?: string; enabled?: boolean; parser_id?: string; parser_config?: Fields; metadata?: Fields }) => request<RevisionedDocument>(`${idPath(id)}/documents${idPath(doc)}`, { method: "PATCH", body }),
  removeDocument: (id: string, doc: string, revision: number) => request<RevisionedDocument>(`${idPath(id)}/documents${idPath(doc)}${query({ expected_revision: revision })}`, { method: "DELETE" }),
  process: (id: string, doc: string, revision: number, operation: string) => request<unknown>(`${idPath(id)}/documents${idPath(doc)}/process`, { method: "POST", idempotencyKey: `datasets-v1:${id}:${doc}:${revision}:${operation}`, body: { expected_revision: revision, operation } }),
  processing: (id: string, doc: string, signal?: AbortSignal) => request<Fields>(`${idPath(id)}/documents${idPath(doc)}/processing`, { signal }),
  cancel: (id: string, doc: string, revision: number) => request<Fields>(`${idPath(id)}/documents${idPath(doc)}/cancel`, { method: "POST", body: { expected_revision: revision } }),
  chunks: (id: string, documentId?: string, cursor?: string, signal?: AbortSignal) => request<DatasetPage<DatasetChunk>>(`${idPath(id)}/chunks${query({ document_id: documentId, cursor, limit: 50 })}`, { signal }),
  chunk: (id: string, chunk: string, generation?: string, revision?: number, signal?: AbortSignal) => request<DatasetChunk>(`${idPath(id)}/chunks${idPath(chunk)}${query({ generation_id: generation, revision })}`, { signal }),
  addChunk: (id: string, body: { expected_revision: number; document_id: string; content: string; generation_id: string; locator: Fields; ordinal?: number; enabled?: boolean; metadata?: Fields; keywords?: string[] }) => request<RevisionedChunk>(`${idPath(id)}/chunks`, { method: "POST", body }),
  updateChunk: (id: string, chunk: string, body: { expected_revision: number; generation_id: string; content?: string; enabled?: boolean; metadata?: Fields; keywords?: string[] }) => request<RevisionedChunk>(`${idPath(id)}/chunks${idPath(chunk)}`, { method: "PATCH", body }),
  removeChunk: (id: string, chunk: DatasetChunk, revision: number) => request<RevisionedChunk>(`${idPath(id)}/chunks${idPath(chunk.id)}${query({ expected_revision: revision, generation_id: chunk.generation_id })}`, { method: "DELETE" }),
  metadata: (id: string, signal?: AbortSignal) => request<MetadataResponse>(`${idPath(id)}/metadata`, { signal }),
  saveMetadata: (id: string, revision: number, fields: MetadataField[]) => request<MetadataResponse>(`${idPath(id)}/metadata`, { method: "PUT", body: { expected_revision: revision, fields } }),
  retrieve: (id: string, body: { query: string; mode: string; top_k: number; document_ids?: string[]; include_disabled?: boolean; metadata_filter?: Fields; min_score?: number; vector_weight?: number }) => request<RetrievalResponse>(`${idPath(id)}/retrieval`, { method: "POST", body }),
  compile: (id: string, revision: number) => request<{ workflow_id: string; run_id: string }>(`${idPath(id)}/compile`, { method: "POST", idempotencyKey: `datasets-v1:${id}:compile:${revision}`, body: { expected_revision: revision } }),
  compilation: (id: string, workflow: string, signal?: AbortSignal) => request<Fields>(`${idPath(id)}/compilations${idPath(workflow)}`, { signal }),
  artifacts: (id: string, cursor?: string, signal?: AbortSignal) => request<DatasetPage<DatasetArtifact>>(`${idPath(id)}/artifacts${query({ cursor, limit: 40 })}`, { signal }),
  artifact: (id: string, artifact: string, signal?: AbortSignal) => request<DatasetArtifact>(`${idPath(id)}/artifacts${idPath(artifact)}`, { signal }),
  addArtifact: (id: string, body: { expected_revision: number; document_id?: string; kind: string; name: string; content: unknown; source_pins: Fields[]; metadata?: Fields }) => request<{ dataset_revision: number; artifact: DatasetArtifact }>(`${idPath(id)}/artifacts`, { method: "POST", body }),
  logs: (id: string, cursor?: string, signal?: AbortSignal) => request<DatasetPage<DatasetLog>>(`${idPath(id)}/logs${query({ cursor, limit: 60 })}`, { signal }),
};
