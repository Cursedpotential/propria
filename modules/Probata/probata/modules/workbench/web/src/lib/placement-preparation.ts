import type { PlacementLocation, PlacementMember } from "@/lib/placement-client";

export interface CompanionUploadPin {
  sha256: string;
  byte_length: number;
  acquisition_id: string;
  acquisition_ref: string;
  validation_ref: string;
}

/** Identify an already received exact source pin without inferring from byte equality.
 * Input: native member. Output: whether a valid digest and full source version are present.
 * Effects: none. Choose before replacing a required slot; final placement status is irrelevant.
 */
export function hasReceivedExactInputPin(member: PlacementMember): boolean {
  return /^[a-f0-9]{64}$/i.test(member.sha256) && Boolean(
    member.source.provider.trim() && member.source.key.trim() && member.source.version_id.trim(),
  );
}

/** Replace one explicitly selected unreceived required slot with a signed companion pin.
 * Inputs: current members, selected member ID, and upload proof. Output: copied member list.
 * Effects: none. Choose this when a required native slot already exists; use createExtraCompanion
 * only when the operator explicitly chooses to add a new package member.
 */
export function associateMissingMember(
  members: readonly PlacementMember[],
  memberId: string,
  uploaded: CompanionUploadPin,
  receivedMemberIds: readonly string[] = [],
): PlacementMember[] {
  const target = members.find((member) => member.member_id === memberId);
  if (!target) throw new Error("Select an existing native member slot before associating this upload.");
  if (!target.required) throw new Error("Only a required native member slot can be filled as a missing companion.");
  if (hasReceivedExactInputPin(target)) throw new Error("This required member already has a received exact input pin; compare it instead of replacing it.");
  if (receivedMemberIds.includes(memberId)) throw new Error("This required member already has a received placement pin; compare it instead of replacing it.");
  if (!uploaded.acquisition_id || !uploaded.acquisition_ref || !uploaded.validation_ref || !uploaded.sha256 || uploaded.byte_length < 0) {
    throw new Error("Companion upload lacks complete server-issued acquisition proof.");
  }
  return members.map((member) => member.member_id !== memberId ? member : ({
    ...member,
    required: true,
    sha256: uploaded.sha256,
    bytes: uploaded.byte_length,
    source: { provider: "upload", bucket: "", key: uploaded.sha256, version_id: uploaded.sha256 },
    acquisition_provenance: {
      kind: "new-upload",
      acquisition_id: uploaded.acquisition_id,
      acquisition_ref: uploaded.acquisition_ref,
      validation_ref: uploaded.validation_ref,
    },
  }));
}

/** Build a new native member for an explicitly chosen extra-companion action.
 * Inputs: file name, unique ID, and signed upload proof. Output: appended member.
 * Effects: none. Choose only when the operator selected “Add an extra companion.”
 */
export function createExtraCompanion(
  members: readonly PlacementMember[],
  memberId: string,
  nativePath: string,
  uploaded: CompanionUploadPin,
): PlacementMember[] {
  if (!nativePath.trim()) throw new Error("An extra companion needs its native relative path.");
  if (members.some((member) => member.member_id === memberId)) throw new Error("The extra companion member ID already exists.");
  if (!uploaded.acquisition_id || !uploaded.acquisition_ref || !uploaded.validation_ref || !uploaded.sha256 || uploaded.byte_length < 0) {
    throw new Error("Companion upload lacks complete server-issued acquisition proof.");
  }
  const pin: PlacementMember = {
    member_id: memberId,
    native_path: nativePath,
    required: true,
    sha256: uploaded.sha256,
    bytes: uploaded.byte_length,
    source: { provider: "upload", bucket: "", key: uploaded.sha256, version_id: uploaded.sha256 },
    acquisition_provenance: {
      kind: "new-upload",
      acquisition_id: uploaded.acquisition_id,
      acquisition_ref: uploaded.acquisition_ref,
      validation_ref: uploaded.validation_ref,
    },
  };
  return [...members, pin];
}

export type ExactPinDifference = "native_path" | "required" | "sha256" | "bytes" |
  "provider" | "bucket" | "key" | "version_id" |
  "acquisition_kind" | "acquisition_id" | "acquisition_ref" | "validation_ref";

/** Compare source and acquisition coordinates field by field.
 * Inputs: two member pins. Output: names of differing exact coordinates.
 * Effects: none. Choose for review; matching bytes never merges separate acquisitions.
 */
export function compareExactMemberPins(left: PlacementMember, right: PlacementMember): ExactPinDifference[] {
  const differences: ExactPinDifference[] = [];
  if (left.native_path !== right.native_path) differences.push("native_path");
  if (left.required !== right.required) differences.push("required");
  if (left.sha256 !== right.sha256) differences.push("sha256");
  if (left.bytes !== right.bytes) differences.push("bytes");
  for (const key of ["provider", "bucket", "key", "version_id"] as const) {
    if (left.source[key] !== right.source[key]) differences.push(key);
  }
  const leftProof = left.acquisition_provenance;
  const rightProof = right.acquisition_provenance;
  if (leftProof?.kind !== rightProof?.kind) differences.push("acquisition_kind");
  if (leftProof?.acquisition_id !== rightProof?.acquisition_id) differences.push("acquisition_id");
  if (leftProof?.acquisition_ref !== rightProof?.acquisition_ref) differences.push("acquisition_ref");
  if (leftProof?.validation_ref !== rightProof?.validation_ref) differences.push("validation_ref");
  return differences;
}

export interface PlacementBlocker {
  code: string;
  message: string;
  action: string;
  unit_id?: string;
  operation_id?: string;
  member_id?: string;
}

/** Extract the backend blocker through direct or nested BFF error envelopes.
 * Inputs: ApiError.body or unknown JSON. Output: validated blocker or null.
 * Effects: none. Choose this instead of flattening a placement refusal to message text.
 */
export function parsePlacementBlocker(body: unknown): PlacementBlocker | null {
  let value: unknown = body;
  for (let depth = 0; depth < 5 && value && typeof value === "object"; depth += 1) {
    const record = value as Record<string, unknown>;
    const blocker = record.blocker;
    if (blocker && typeof blocker === "object") {
      const candidate = blocker as Record<string, unknown>;
      if (typeof candidate.code === "string" && typeof candidate.message === "string" && typeof candidate.action === "string") {
        return {
          code: candidate.code,
          message: candidate.message,
          action: candidate.action,
          ...(typeof candidate.unit_id === "string" ? { unit_id: candidate.unit_id } : {}),
          ...(typeof candidate.operation_id === "string" ? { operation_id: candidate.operation_id } : {}),
          ...(typeof candidate.member_id === "string" ? { member_id: candidate.member_id } : {}),
        };
      }
    }
    value = record.detail;
  }
  return null;
}

/** Merge selected placement IDs into the current search string.
 * Inputs: current query and optional IDs. Output: query preserving root/prefix/file parameters.
 * Effects: none. Choose before router navigation so contextual Sources filters survive resolution links.
 */
export function mergePlacementSearchContext(
  search: string,
  unitId: string,
  operationId: string,
): string {
  const query = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search);
  if (unitId) query.set("unit", unitId); else query.delete("unit");
  if (operationId) query.set("operation", operationId); else query.delete("operation");
  return query.toString();
}

/** Describe exact provider coordinates without collapsing content or acquisition identity.
 * Input: provider location. Output: stable display string. Effects: none.
 */
export function exactLocationKey(location: PlacementLocation): string {
  return [location.provider, location.bucket, location.key, location.version_id].join(" / ");
}
