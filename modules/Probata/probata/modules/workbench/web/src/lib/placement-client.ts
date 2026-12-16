import { apiFetch, storageRootFor } from "@/lib/api-client";
import type { MatterMode, ProfferSourceRoot } from "@/lib/shared/types";

export const SOURCE_CATEGORIES = [
  "social",
  "sms",
  "calls",
  "email",
  "screenshots",
  "photos",
  "video",
  "audio",
  "geospatial",
  "financial",
  "public-record",
  "documents",
  "exports",
] as const;
export type SourceCategory = (typeof SOURCE_CATEGORIES)[number];
export interface PlacementLocation {
  provider: string;
  bucket: string;
  key: string;
  version_id: string;
}
export interface AcquisitionProvenance {
  kind: "new-upload" | "legacy-occurrence";
  acquisition_id?: string;
  acquisition_ref?: string;
  validation_ref: string;
  source?: string;
  scope?: string;
  path?: string;
  source_id?: string;
  generation?: string;
  original_unit_id?: string;
}
export interface PlacementMember {
  member_id: string;
  native_path: string;
  required: boolean;
  sha256: string;
  bytes: number;
  source: PlacementLocation;
  acquisition_provenance?: AcquisitionProvenance;
}
export interface PlacementMemberResult {
  member_id: string;
  location: PlacementLocation;
  sha256: string;
  bytes: number;
  verified: boolean;
}
export interface PlacementUnit {
  unit_id: string;
  unit_slug: string;
  identity_ref: string;
  identity_verified?: boolean;
  identity_provenance: AcquisitionProvenance;
  content_version: string;
  member_revision: string;
  revision: string;
  boundary: "independent" | "atomic-package";
  category: SourceCategory;
  package_format?: string;
  decision_ref: string;
  members: PlacementMember[];
  final_home?: PlacementLocation;
  final_members?: PlacementMemberResult[];
}
export interface PlacementPlan {
  operation_id: string;
  fingerprint: string;
  unit: PlacementUnit;
  home: PlacementLocation;
  request: {
    unit_id: string;
    content_version: string;
    member_revision: string;
    expected_revision: string;
    operation_id: string;
  };
  members: { member: PlacementMember; destination: PlacementLocation; retain: boolean }[];
}
export interface PlacementOperation {
  plan: PlacementPlan;
  revision: string;
  state: string;
  attempts: number;
  members: PlacementMemberResult[];
  blocker?: {
    code: string;
    message: string;
    action: string;
    unit_id?: string;
    member_id?: string;
    operation_id?: string;
  };
  receipt_id?: string;
}
export interface PlacementReceipt {
  receipt_id: string;
  operation_id: string;
  fingerprint: string;
  unit_id: string;
  content_version: string;
  member_revision: string;
  home: PlacementLocation;
  members: PlacementMemberResult[];
}
export interface PlacementProof {
  unit_id: string;
  content_version: string;
  member_revision: string;
  receipt_id: string;
  member_ids: string[];
}
export interface PlacementAdmission {
  receipt: PlacementReceipt;
  members: PlacementMemberResult[];
}

/** Call one case-independent placement action through the authenticated same-origin BFF.
 * Inputs: fixed action path, method and bounded JSON. Output: shared backend record.
 * Effects: one HTTP request; no local authority or filesystem fallback. Choose for Sources/Intake placement.
 */
export function placementCall<T>(path: string, method = "GET", body?: unknown, mode: MatterMode = "LIVE"): Promise<T> {
  return apiFetch<T>(`/api/proffer/placement${path}?${new URLSearchParams({ mode })}`, {
    method,
    ...(body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  });
}

/** Build the receipt-pinned processing locator for one completed member.
 * Input: verified member result. Output: exact storage version URI. Effects: none.
 * Choose after backend admission; never use an upload or unversioned listing reference to process.
 */
export function placedSourceRef(member: PlacementMemberResult, roots: readonly ProfferSourceRoot[]): string {
  const location = member.location;
  if (
    !member.verified ||
    !/^[a-z][a-z0-9]{0,15}$/.test(location.provider) ||
    !storageRootFor(roots, `${location.provider}://${location.bucket}/${location.key}`) ||
    !location.bucket ||
    /[/\\?#@:\s]/.test(location.bucket) ||
    !location.key ||
    location.key.split("/").some((segment) => !segment || segment === "." || segment === "..") ||
    !location.version_id ||
    location.version_id === "null"
  )
    throw new Error("Verified storage version required.");
  return `${location.provider}://${location.bucket}/${location.key.split("/").map(encodeURIComponent).join("/")}?versionId=${encodeURIComponent(location.version_id)}`;
}

/** Bind a selected member set to completed unit/content/membership proof.
 * Inputs: backend receipt and member IDs. Output: admission request. Effects: none.
 * Choose for explicit application processing; the backend revalidates every request.
 */
export function receiptProof(receipt: PlacementReceipt, memberIds: string[]): PlacementProof {
  return {
    unit_id: receipt.unit_id,
    content_version: receipt.content_version,
    member_revision: receipt.member_revision,
    receipt_id: receipt.receipt_id,
    member_ids: memberIds,
  };
}
