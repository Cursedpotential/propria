/** Read one canonical Intake source and its retained parser records without parsing on read.
 * Inputs: exact unit/occurrence/version and optional generation pins. Outputs: validated native envelopes.
 * Effects: same-origin authorized reads only; use for every platform's shared source reader.
 */
import { ApiError } from "./api-client";

export type NativeFields = Record<string, unknown>;
export interface ContextSelection { unit_id: string; occurrence_id: string; version_id: string; generation_id?: string }
export interface ContextSourceVersion { matter_id: string; unit_id: string; occurrence_id: string; version_id: string; source_ref: string; provider_version_id?: string | null; source_kind: "ai_conversation" | "human_messaging" | "document" | "image" | "geodata"; attribution: "first_party" | "second_party" | "owner_ai" | "unknown"; acquired_at?: string | null; raw_acquired_at?: string | null; metadata: NativeFields }
export interface ContextGeneration { generation_id: string; parser_id: string; parser_version: string; metadata: NativeFields }
export interface ContextRecord { native_id: string; ordinal: number; locator: NativeFields; kind: string; content?: string | null; role?: string | null; parent_native_ids: string[]; branch_id?: string | null; occurred_at?: string | null; known_at?: string | null; raw_time?: string | null; native: NativeFields }
export interface ContextSourceEnvelope { scope: string; selection: { unit_id: string; occurrence_id: string; version_id: string; generation_id: string | null }; source: ContextSourceVersion; catalog: { revision: number; metadata_state: string; missing_metadata: string[]; membership_state: string } }
export interface ContextGenerationEnvelope extends ContextSourceEnvelope { generation: ContextGeneration }
export interface ContextRecordsEnvelope extends ContextGenerationEnvelope { items: ContextRecord[]; next_after_ordinal: number | null }

const prefix = `${import.meta.env.VITE_API_URL || ""}/api/context-reader`;

/** Keep each exact source coordinate in a read request without filling absent identifiers. */
function coordinates(selection: ContextSelection): URLSearchParams {
  const params = new URLSearchParams();
  for (const key of ["unit_id", "occurrence_id", "version_id"] as const) {
    if (!selection[key]?.trim()) throw new Error(`Missing canonical ${key}.`);
    params.set(key, selection[key]);
  }
  if (selection.generation_id) params.set("generation_id", selection.generation_id);
  return params;
}

/** Validate returned source/generation identity before records enter the reader cache. */
function validateSelection<T extends ContextSourceEnvelope>(body: T, selection: ContextSelection): T {
  if (!body.source || !body.selection || typeof body.scope !== "string" || !body.catalog) throw new Error("Canonical reader returned an incomplete source envelope.");
  for (const key of ["unit_id", "occurrence_id", "version_id"] as const) {
    if (body.selection[key] !== selection[key] || body.source[key] !== selection[key]) throw new Error(`Canonical reader returned a different ${key}.`);
  }
  if (selection.generation_id && body.selection.generation_id !== selection.generation_id) throw new Error("Canonical reader returned a different generation.");
  return body;
}

/** Request one native envelope; HTTP failures remain explicit and never trigger legacy fallback. */
async function read<T extends ContextSourceEnvelope>(operation: string, selection: ContextSelection, params: URLSearchParams, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${prefix}/${operation}?${params}`, { credentials: "same-origin", signal });
  const body = await response.json();
  if (!response.ok) throw new ApiError(typeof body.detail === "string" ? body.detail : body.detail?.message || `Canonical reader unavailable (${response.status}).`, response.status, body);
  return validateSelection(body as T, selection);
}

/** Read immutable original metadata separately from catalog classification/membership assertions. */
export function readContextSource(selection: ContextSelection, signal?: AbortSignal) { return read<ContextSourceEnvelope>("source", selection, coordinates(selection), signal); }

/** Read one exact generation; an absent generation is not replaced with the latest. */
export async function readContextGeneration(selection: ContextSelection, signal?: AbortSignal): Promise<ContextGenerationEnvelope> {
  if (!selection.generation_id) throw new Error("Select an exact parser generation before reading its records.");
  const body = await read<ContextGenerationEnvelope>("generation", selection, coordinates(selection), signal);
  if (body.generation?.generation_id !== selection.generation_id) throw new Error("Canonical generation payload does not match the selection.");
  return body;
}

/** Page native records in source order with a bounded ordinal cursor and complete native payloads. */
export async function readContextRecords(selection: ContextSelection, afterOrdinal = -1, limit = 200, signal?: AbortSignal): Promise<ContextRecordsEnvelope> {
  if (!selection.generation_id) throw new Error("Select an exact parser generation before reading its records.");
  if (!Number.isSafeInteger(afterOrdinal) || afterOrdinal < -1 || !Number.isSafeInteger(limit) || limit < 1 || limit > 500) throw new Error("Invalid canonical record page bounds.");
  const params = coordinates(selection); params.set("after_ordinal", String(afterOrdinal)); params.set("limit", String(limit));
  const body = await read<ContextRecordsEnvelope>("records", selection, params, signal);
  if (body.generation?.generation_id !== selection.generation_id || !Array.isArray(body.items)) throw new Error("Canonical record page returned a different generation or invalid records.");
  let ordinal = afterOrdinal;
  for (const item of body.items) {
    if (typeof item.native_id !== "string" || !item.native_id || !Number.isSafeInteger(item.ordinal) || item.ordinal <= ordinal || !item.locator || !Object.keys(item.locator).length) throw new Error("Canonical records did not preserve source identity, locator or ordinal ordering.");
    ordinal = item.ordinal;
  }
  if (body.next_after_ordinal !== null && (!Number.isSafeInteger(body.next_after_ordinal) || body.next_after_ordinal < ordinal || body.next_after_ordinal <= afterOrdinal)) throw new Error("Canonical reader returned a non-advancing ordinal cursor.");
  return body;
}

/** Link the exact authorized original; source bytes remain independent of successful processing. */
export function contextOriginalUrl(selection: ContextSelection): string { return `${prefix}/original?${coordinates(selection)}`; }

/** Read canonical source coordinates from shared workspace or compatibility reader URLs. */
export function contextSelectionFromParams(params: URLSearchParams): ContextSelection | null {
  const unit = params.get("context_unit"); const occurrence = params.get("occurrence"); const version = params.get("version");
  if (!unit || !occurrence || !version) return null;
  return { unit_id: unit, occurrence_id: occurrence, version_id: version, ...(params.get("generation") ? { generation_id: params.get("generation")! } : {}) };
}
