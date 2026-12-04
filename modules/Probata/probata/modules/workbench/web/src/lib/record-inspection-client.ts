// Read-only source/record inspection; all paths stay on the existing Workbench API.
import { ApiError } from "@/lib/api-client";
import type { UnitMessage, UnitRecord } from "@/lib/unit-workspace-types";

export interface RawLineage {
  lineage_id: string;
  raw_record_id: string;
  raw_source_version_id: string;
  raw_source_key: string;
  normalized_record_id: string;
  normalized_generation_id: string;
  raw_record: Record<string, unknown>;
  lineage: Record<string, unknown>;
  total_links: number;
}
export interface RecordLineage {
  record: UnitRecord;
  items: RawLineage[];
  total_links: number | null;
  next_cursor: string | null;
  read_at: string;
  original_bytes_verified: false;
  basis: string;
  comparison_status: "available" | "end_of_lineage" | "no_retained_lineage";
}
export interface RecordNeighborhood {
  items: UnitMessage[];
  record_id: string;
  pivot_id: string;
  revision: string;
  read_at: string;
  scope: "historical_generation" | "current_unit" | "current_conversation";
  generation_ids: string[];
  first_position: number;
  last_position: number;
  total_records: number;
  previous_pivot: string | null;
  next_pivot: string | null;
}

/** Read a bounded record representation without creating another storage or auth path.
 * Inputs: existing source/record IDs, endpoint and query. Output: API JSON.
 * Effects: abortable same-origin GET. Errors are never presented as empty success.
 */
async function read<T>(
  sourceId: string,
  recordId: string,
  endpoint: "lineage" | "context",
  query: Record<string, string | null | undefined>,
  signal?: AbortSignal
): Promise<T> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) if (value) params.set(key, value);
  const base = import.meta.env.VITE_API_URL || "";
  const response = await fetch(
    `${base}/api/imported/sources/${encodeURIComponent(sourceId)}/unit/records/${encodeURIComponent(recordId)}/${endpoint}?${params}`,
    { signal }
  );
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(
      typeof body.detail === "string" ? body.detail : `Record inspection failed (${response.status})`,
      response.status,
      body
    );
  }
  return response.json() as Promise<T>;
}

export const recordInspectionApi = {
  lineage: (source: string, record: string, generation: string, after?: string | null, signal?: AbortSignal) =>
    read<RecordLineage>(source, record, "lineage", { generation_id: generation, after_id: after }, signal),
  context: (source: string, record: string, pivot?: string | null, revision?: string, signal?: AbortSignal) =>
    read<RecordNeighborhood>(source, record, "context", { pivot_id: pivot, revision }, signal),
};
