// Original-file and attachment reads over existing same-origin Workbench routes.
// Byline: ChatGPT, 2026-10-18.
export interface UnitAsset {
  id: string;
  record_id: string;
  raw_record_id: string;
  source_version_id: string;
  generation_id: string;
  ordinal: number;
  filename: string | null;
  media_type: string | null;
  original_uri: string | null;
  source_ref: string | null;
  raw_source_key: string;
  reference_status: string;
  basis: string;
  metadata: unknown;
  preview_href: string;
}
export interface OriginalFile {
  name: string;
  source_ref: string;
  key: string;
  byte_length: number | null;
  etag: string | null;
  last_modified: string | null;
  media_type: string;
  imported_source_id: string | null;
  import_state: "registered" | "not_registered";
  preview_href: string;
}
export interface UnitFilesPage {
  items: OriginalFile[];
  folders: Array<{ name: string; folder: string; source_ref: string }>;
  directory_ref: string | null;
  folder: string;
  next_cursor: string | null;
  complete: boolean;
  ancestor_units: Array<{ unit_root: string; unit_type: string; label: string }>;
  unit_marks_status: string;
  read_at: string;
  coverage: string;
  basis: string;
}
export interface UnitAssetsPage {
  items: UnitAsset[];
  next_cursor: string | null;
  generation_signature: string;
  read_at: string;
  coverage: string;
}
export interface OriginalPreview {
  status: "available" | "missing" | "unresolved" | "unavailable" | "changed";
  detail?: string;
  attachment?: UnitAsset;
  version_basis?: string;
  descriptor?: {
    preview_url: string | null;
    preview_kind: string;
    content_type: string;
    name: string;
    byte_length: number;
    source_ref: string;
    etag: string;
    provider_version_id: string | null;
    last_modified: string | null;
  };
}
const API_BASE = import.meta.env.VITE_API_URL || "";

/** Read one bound unit endpoint; HTTP/provider failure is not an empty result.
 * Inputs: same-origin API path and abort signal. Output: typed JSON. GET only.
 */
async function read<T>(path: string, signal?: AbortSignal): Promise<T> {
  if (!path.startsWith("/api/imported/sources/")) throw new Error("Unexpected unit-reader path");
  const response = await fetch(API_BASE + path, { signal });
  const data = await response.json();
  if (!response.ok)
    throw new Error(typeof data.detail === "string" ? data.detail : `Unit read failed (${response.status})`);
  return data as T;
}

/** Build scoped file/media queries without reinterpreting opaque source identities.
 * Inputs: explicit route values. Output: query string. Pure; no body fetches.
 */
function query(values: Record<string, string | null | undefined>): string {
  const result = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value) result.set(key, value);
  });
  return result.toString();
}
export const unitAssetsApi = {
  files: (sourceId: string, folder: string, cursor: string | null, signal?: AbortSignal) =>
    read<UnitFilesPage>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/unit/files?${query({ folder, cursor })}`,
      signal
    ),
  gallery: (
    sourceId: string,
    threadId: string | null,
    memberId: string | null,
    cursor: string | null,
    signal?: AbortSignal
  ) =>
    read<UnitAssetsPage>(
      `/api/imported/sources/${encodeURIComponent(sourceId)}/unit/attachments?${query({ thread_id: threadId, member_id: memberId, cursor })}`,
      signal
    ),
  preview: (href: string, signal?: AbortSignal) => read<OriginalPreview>(href, signal),
};

/** Accept only the existing source-content route for rendering original bytes.
 * Input: server descriptor URL. Output: configured API URL or null. Pure.
 */
export function originalMediaUrl(value: string | null | undefined): string | null {
  return value?.startsWith("/api/proffer/source-content?") ? API_BASE + value : null;
}
