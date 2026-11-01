import { apiFetch } from "@/lib/api-client";
import type { PlacementReceipt, PlacementUnit } from "@/lib/placement-client";
import type { MatterMode } from "@/lib/shared/types";

export interface WorkspaceSource {
  root_id: string;
  source_ref: string;
  key: string;
  expected_byte_length: number;
  expected_etag?: string;
  expected_provider_version_id?: string;
}
export interface WorkspaceCandidate {
  unit_id: string;
  revision: string;
  receipt_id: string;
  member_id: string;
}
interface LookupBase {
  candidates: WorkspaceCandidate[];
  truncated: boolean;
}
export type WorkspaceLookup = LookupBase & (
  { status: "unmapped" | "ambiguous" } |
  { status: "resolved"; selection: WorkspaceCandidate; unit: PlacementUnit; receipt: PlacementReceipt }
);

/** Read existing workspace candidates for one exact source selection.
 * Inputs: source pins, mode and optional candidate. Output: qualified catalog mapping.
 * Effects: authenticated same-origin read request; no registration or preparation occurs.
 */
export async function resolveWorkspace(source: WorkspaceSource, mode: MatterMode, candidate?: WorkspaceCandidate): Promise<WorkspaceLookup> {
  const result = await apiFetch<WorkspaceLookup>(`/api/proffer/workspaces/selection?${new URLSearchParams({ mode })}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ source, candidate }),
  });
  if (!result || !["unmapped", "ambiguous", "resolved"].includes(result.status) || !Array.isArray(result.candidates) || typeof result.truncated !== "boolean") {
    throw new Error("The source lookup did not return a workspace selection.");
  }
  if (result.status === "resolved" && (!result.selection || !result.unit || !result.receipt || result.unit.unit_id !== result.selection.unit_id || result.unit.revision !== result.selection.revision || result.receipt.receipt_id !== result.selection.receipt_id || result.receipt.unit_id !== result.unit.unit_id)) {
    throw new Error("The workspace response did not confirm the selected package revision.");
  }
  return result;
}
