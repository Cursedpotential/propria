/** Read actor-scoped logical units from the same-origin server; never infer filesystem categories. */
export interface UnitVersion {
  source: { matter_id: string; unit_id: string; occurrence_id: string; version_id: string; provider_version_id?: string; source_ref: string; source_kind: string; metadata: Record<string, unknown> };
  generation: { generation_id: string; parser_id: string; parser_version: string; metadata: Record<string, unknown> } | null;
  classification: Record<string, string>;
  classification_basis: Record<string, { kind: string; locator: string }>;
  missing_metadata: string[];
  metadata_state: string;
  temporal_bounds: { start: string | null; end: string | null; basis: string; dated_record_count: number };
}
export interface LogicalUnit { unit_id: string; revision: number; classification: Record<string, string>; missing_metadata: string[]; versions: Record<string, UnitVersion> }
export interface UnitPage { scope: string; total: number; items: LogicalUnit[]; next_after: string | null }
export interface UnitFilters { source_kind?: string; platform?: string; medium?: string; device?: string; account?: string; category?: string; unit_id?: string; date_from?: string; date_to?: string }

/** Fetch one server-filtered page; output includes whole-filter count and opaque identity cursor. */
export async function readUnitCatalog(filters: UnitFilters, after?: string, signal?: AbortSignal): Promise<UnitPage> {
  const params = new URLSearchParams({ limit: "40" });
  for (const [key, value] of Object.entries({ ...filters, after })) if (value) params.set(key, value);
  const response = await fetch(`/api/unit-catalog?${params}`, { credentials: "same-origin", signal });
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : `Catalog unavailable (${response.status})`);
  return body as UnitPage;
}

/** Open the exact source/generation in the shared reader without substituting a latest version. */
export function unitReaderUrl(version: UnitVersion): string | null {
  if (!version.generation) return null;
  const params = new URLSearchParams({ context_unit: version.source.unit_id, occurrence: version.source.occurrence_id,
    version: version.source.version_id, generation: version.generation.generation_id });
  return `/read?${params}`;
}

/** Error from the unit-catalog BFF that keeps the HTTP status and the parsed upstream body. */
export class UnitCatalogError extends Error {
  constructor(message: string, public readonly status: number, public readonly body: unknown = undefined) { super(message); this.name = "UnitCatalogError"; }
}

/** Formats the process route accepts for an AI chat export source. */
export const PROCESS_FORMATS = ["chatgpt_json_array", "chatgpt_json_array_legacy", "claude_ai_export_json"] as const;
export type ProcessFormat = (typeof PROCESS_FORMATS)[number];

/** One pinned original in a declaration; mirrors MemberSource in unit_models.py (matter/unit are Go-assigned, so omitted). */
export interface RegisterMemberSource {
  source_ref: string; occurrence_id: string; version_id: string; provider_version_id: string;
  source_kind: "ai_conversation" | "human_messaging" | "document" | "image" | "geodata";
  attribution: "first_party" | "second_party" | "owner_ai" | "unknown";
  metadata: Record<string, unknown>;
}
export interface RegisterMember { member_id: string; native_path: string; required: boolean; source: RegisterMemberSource | null; metadata: Record<string, unknown> }
/** Mirrors UnitDeclaration in unit_models.py; `unit_id` is omitted so Go assigns the canonical identity. */
export interface RegisterDeclaration {
  unit_slug: string; boundary: "independent" | "atomic-package"; category: string; content_version: string;
  member_revision: number; revision: number; members: RegisterMember[]; source_root: string; metadata: Record<string, unknown>;
}
/** Mirrors RegisterUnitCommand in unit_models.py. */
export interface RegisterUnitCommand { request_key: string; expected_revision: number; mode: "LIVE"; declaration: RegisterDeclaration }
/** Registration is a started Temporal workflow; `unit_id` is present only if the BFF reports it. */
export interface RegisterUnitReceipt { status: string; workflow_id: string; request_fingerprint?: string; unit_id?: string }

export interface ProcessSourceRequest { occurrence_id: string; version_id: string; format: ProcessFormat }
export interface ProcessStartBody { request_key: string; mode: "LIVE"; sources?: ProcessSourceRequest[] }
export interface ProcessStartReceipt { workflow_id: string; unit_id: string; sources: Array<ProcessSourceRequest & { generation_id: string }> }
export type ProcessStep = "pending" | "extracting" | "verifying" | "verified" | "failed";
export type ProcessState = "running" | "completed" | "completed_with_errors" | "failed";
export interface ProcessSourceStatus { occurrence_id: string; version_id: string; format: string; generation_id: string; step: ProcessStep; record_count?: number; error?: string }
export interface ProcessStatus { unit_id: string; state: ProcessState; temporal_status: string; sources: ProcessSourceStatus[] }

/** Raised when the process route cannot infer a format; carries what the picker needs to resubmit. */
export class UnresolvedFormatError extends UnitCatalogError {
  constructor(message: string, body: unknown, public readonly unresolved: Array<{ occurrence_id: string; version_id: string }>, public readonly allowedFormats: ProcessFormat[]) {
    super(message, 422, body); this.name = "UnresolvedFormatError";
  }
}

/** Pull a readable message out of a FastAPI-style error body without hiding the upstream detail. */
function detailText(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return `${detail} (${status})`;
  if (detail && typeof detail === "object") {
    const message = (detail as { message?: unknown }).message;
    return `${typeof message === "string" ? message : JSON.stringify(detail)} (${status})`;
  }
  return `Unit catalog request failed (${status})`;
}

/** Send one JSON request to the unit-catalog BFF; non-2xx raises UnitCatalogError with status and body. */
async function catalogCall<T>(path: string, init: { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal } = {}): Promise<T> {
  const response = await fetch(`/api/unit-catalog${path}`, {
    method: init.method ?? "GET", credentials: "same-origin", signal: init.signal,
    headers: { ...(init.body === undefined ? {} : { "Content-Type": "application/json" }), ...init.headers },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
  });
  const text = await response.text();
  let body: unknown = null;
  try { body = text ? JSON.parse(text) : null; } catch { body = { detail: text.slice(0, 500) }; }
  if (!response.ok) throw new UnitCatalogError(detailText(body, response.status), response.status, body);
  return body as T;
}

/** Start whole-unit registration of already pinned originals.
 * Inputs: a RegisterUnitCommand. Output: the started workflow receipt. Effects: POST with Idempotency-Key = request_key;
 * metadata only, no copying. Choose after every selected file has a pinned provider version.
 */
export function registerUnit(command: RegisterUnitCommand, signal?: AbortSignal): Promise<RegisterUnitReceipt> {
  return catalogCall("/commands/register", { method: "POST", body: command, headers: { "Idempotency-Key": command.request_key }, signal });
}

/** Read one registered unit by canonical id; raises on 404 instead of returning an empty unit. */
export function readUnit(unitId: string, signal?: AbortSignal): Promise<LogicalUnit> {
  return catalogCall(`/${encodeURIComponent(unitId)}`, { signal });
}

/** Read the unresolved sources and allowed formats from a 422 body (shape assumed, parsed leniently). */
function unresolvedFrom(body: unknown): { unresolved: Array<{ occurrence_id: string; version_id: string }>; allowed: ProcessFormat[] } {
  const root = (body ?? {}) as Record<string, unknown>;
  const detail = (typeof root.detail === "object" && root.detail ? root.detail : root) as Record<string, unknown>;
  const list = [detail.unresolved_sources, detail.unresolved, detail.sources].find(Array.isArray) as Array<Record<string, unknown>> | undefined;
  const unresolved = (list ?? []).filter(item => typeof item?.occurrence_id === "string" && typeof item?.version_id === "string")
    .map(item => ({ occurrence_id: item.occurrence_id as string, version_id: item.version_id as string }));
  const offered = Array.isArray(detail.allowed_formats) ? (detail.allowed_formats as unknown[]).filter((f): f is ProcessFormat => PROCESS_FORMATS.includes(f as ProcessFormat)) : [];
  return { unresolved, allowed: offered.length ? offered : [...PROCESS_FORMATS] };
}

/** Start extraction and verification for one unit's AI chat sources.
 * Inputs: unit id and {request_key, mode, sources?}. Output: workflow id and per-source generation ids.
 * Effects: starts a Temporal workflow. A 422 with unresolved sources raises UnresolvedFormatError so the UI can ask for formats.
 */
export async function startUnitProcess(unitId: string, body: ProcessStartBody, signal?: AbortSignal): Promise<ProcessStartReceipt> {
  try {
    return await catalogCall<ProcessStartReceipt>(`/${encodeURIComponent(unitId)}/process`, { method: "POST", body, signal });
  } catch (error) {
    if (error instanceof UnitCatalogError && error.status === 422) {
      const { unresolved, allowed } = unresolvedFrom(error.body);
      if (unresolved.length) throw new UnresolvedFormatError(error.message, error.body, unresolved, allowed);
    }
    throw error;
  }
}

/** Read the current state of one process run; polling callers stop when state is not "running". */
export function readUnitProcess(unitId: string, workflowId: string, signal?: AbortSignal): Promise<ProcessStatus> {
  return catalogCall(`/${encodeURIComponent(unitId)}/process/${encodeURIComponent(workflowId)}`, { signal });
}

/** True while a process run can still change; false once the workflow is closed. */
export function processIsOpen(status: Pick<ProcessStatus, "state"> | undefined): boolean { return status?.state === "running"; }

/** Name the URL parameter that remembers the last process workflow for one unit. */
export function processParamName(unitId: string): string { return `wf_${unitId}`; }

/** Link a verified source into the workspace reader with its exact unit/occurrence/version/generation pins. */
export function verifiedSourceReaderParams(unitId: string, source: ProcessSourceStatus): Record<string, string> | null {
  if (source.step !== "verified" || !source.generation_id) return null;
  return { view: "reader", context_unit: unitId, occurrence: source.occurrence_id, version: source.version_id, generation: source.generation_id };
}
