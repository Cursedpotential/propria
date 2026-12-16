/** Matt's upload button: the typed client for `/api/studio/api/uploads` (server/studio/uploads.py).
 * Matt, 2026-11-23 10:03: "I also need an upload button.  That will handle large file and directories and zips"; 10:24: no detection,
 * no candidate: he places the upload straight into a cell as a package of the type he picks.
 * Flow: createBatch (placement chosen now) -> addFile per file (folder paths kept; a ZIP is one file) -> PUT each part to its presigned
 * storage URL, keeping the ETag response header -> completeFile -> completeBatch (starts ContainerStudioUploadPlaceWorkflow, which hashes
 * every uploaded file and places the package) -> readBatch for progress. Resume: listParts, then partUrls for the missing parts.
 * Every error answer is `{ error: { code, message }, retryable }`. No React here; the UI session owns the screens.
 * Byline: Claude Code · Opus 5.5 · 2026-11-23 (task upload).
 */

import { STUDIO_API_BASE } from "./studio-client";

export const UPLOAD_API_BASE = `${STUDIO_API_BASE}/uploads`;

export type UploadBatchState = "open" | "sealed" | "placing" | "placed" | "failed" | "aborted";
export type UploadFileState = "uploading" | "complete" | "aborted";

export interface CreateUploadBatchRequest {
  /** Any unique string per batch; the same key returns the same batch (safe retry). */
  request_key: string;
  /** An existing cell Matt created... */
  container_id?: string;
  /** ...or the name of a new one (A-Z a-z 0-9 _ - only); its home folder is Name + ID. Exactly one of the two. */
  container_label?: string;
  /** A package type ID from GET /api/studio/api/package-types. */
  package_type: string;
  /** The package's name, also its folder name inside the cell. */
  package_label: string;
}

export interface UploadBatch {
  batch_id: string;
  state: UploadBatchState;
  bucket: string;
  /** `uploads/<YYYY-MM-DD>/<batch_id>/` */
  landing_prefix: string;
  container_id: string | null;
  container_label: string | null;
  package_type: string;
  package_label: string;
  created_at: string;
  created_by: string;
  attempt: number;
  workflow_id: string | null;
  /** Once placed: where the package went. */
  outcome: {
    container_id: string;
    package_id: string | null;
    membership_revision: number;
    membership_revision_id: string;
    receipt_id: string;
    files: number;
  } | null;
  error: { code?: string; message?: string; [key: string]: unknown } | null;
}

export interface UploadWorkflowStatus {
  workflow_id?: string;
  run_id?: string;
  /** Temporal's state in lower case (running, completed, failed, ...), `not_found`, or `unavailable` when Temporal cannot be reached. */
  state: string;
  progress?: {
    batch_id: string;
    stage: "hashing" | "placing" | "placed" | "failed";
    files_hashed: number;
    container_id?: string;
    package_id?: string;
    last_error?: string;
  };
  result?: unknown;
  error?: string;
}

export interface UploadBatchView extends UploadBatch {
  files: Partial<Record<UploadFileState, { files: number; bytes: number; hashed: number }>>;
  workflow?: UploadWorkflowStatus;
}

export interface UploadPartUrl {
  part_number: number;
  url: string;
}

export interface UploadFile {
  file_id: string;
  relative_path: string;
  key: string;
  size: number;
  content_type: string | null;
  state: UploadFileState;
  upload_id: string | null;
  /** Bytes per part (every part but the last); 0 for an empty file. */
  part_size: number;
  part_count: number;
  version_id: string | null;
  sha256: string | null;
}

export interface UploadFileStarted extends UploadFile {
  /** The first page of presigned part URLs (at most 100); empty when the file is already complete. */
  parts: UploadPartUrl[];
  /** The next part number to ask partUrls for, or null when this page reached the last part. */
  next_part: number | null;
  expires_in: number;
}

export interface UploadApiError {
  error: { code: string; message: string; [key: string]: unknown };
  retryable: boolean;
}

export class UploadError extends Error {
  constructor(
    readonly status: number,
    readonly body: UploadApiError
  ) {
    super(body.error?.message ?? `HTTP ${status}`);
  }
  get code(): string {
    return this.body.error?.code ?? "unknown";
  }
  get retryable(): boolean {
    return Boolean(this.body.retryable);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(UPLOAD_API_BASE + path, {
    ...init,
    headers: { "content-type": "application/json", ...(init?.headers ?? {}) },
  });
  const text = await response.text();
  const body = text ? JSON.parse(text) : {};
  if (!response.ok) {
    throw new UploadError(
      response.status,
      body?.error
        ? body
        : { error: { code: "http_" + response.status, message: text }, retryable: response.status >= 500 }
    );
  }
  return body as T;
}

const post = <T>(path: string, body?: unknown) =>
  call<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const createBatch = (request: CreateUploadBatchRequest) => post<UploadBatch>("/batches", request);
export const readBatch = (batchId: string) => call<UploadBatchView>(`/batches/${batchId}`);
export const addFile = (batchId: string, file: { relative_path: string; size: number; content_type?: string | null }) =>
  post<UploadFileStarted>(`/batches/${batchId}/files`, file);
export const partUrls = (batchId: string, fileId: string, first: number, count = 100) =>
  call<{ file_id: string; parts: UploadPartUrl[]; next_part: number | null; expires_in: number }>(
    `/batches/${batchId}/files/${fileId}/part-urls?first=${first}&count=${count}`
  );
export const listParts = (batchId: string, fileId: string) =>
  call<{
    file_id: string;
    state: UploadFileState;
    part_count?: number;
    parts: Array<{ part_number: number; etag: string; size: number }>;
  }>(`/batches/${batchId}/files/${fileId}/parts`);
export const completeFile = (batchId: string, fileId: string, parts: Array<{ part_number: number; etag: string }>) =>
  post<UploadFile>(`/batches/${batchId}/files/${fileId}/complete`, { parts });
export const abortFile = (batchId: string, fileId: string) =>
  post<UploadFile>(`/batches/${batchId}/files/${fileId}/abort`);
export const abortBatch = (batchId: string) => post<UploadBatch>(`/batches/${batchId}/abort`);
export const completeBatch = (batchId: string) =>
  post<UploadBatch & { workflow?: { workflow: string; workflow_id: string; run_id: string } }>(
    `/batches/${batchId}/complete`
  );

/** PUT one part to the signed URL and return its ETag (the bucket's CORS rule exposes it). Throws on a non-2xx answer. */
export async function putPart(url: string, body: Blob, signal?: AbortSignal): Promise<string> {
  const response = await fetch(url, { method: "PUT", body, signal });
  const etag = response.headers.get("ETag");
  if (!response.ok || !etag)
    throw new Error(`Part upload returned ${response.status}${etag ? "" : " without an ETag"}`);
  return etag;
}
