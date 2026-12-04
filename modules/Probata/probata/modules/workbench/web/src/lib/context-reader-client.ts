/** Read one canonical Intake source and its retained parser records without parsing on read.
 * Inputs: exact unit/occurrence/version and optional generation pins. Outputs: validated native envelopes.
 * Effects: same-origin authorized reads only; use for every platform's shared source reader.
 */
import { ApiError } from "./api-client";

export type NativeFields = Record<string, unknown>;
export interface ContextSelection {
  unit_id: string;
  occurrence_id: string;
  version_id: string;
  generation_id?: string;
  p2_workflow_id?: string;
}
export interface ContextSourceVersion {
  matter_id: string;
  unit_id: string;
  occurrence_id: string;
  version_id: string;
  source_ref: string;
  provider_version_id?: string | null;
  source_kind: "ai_conversation" | "human_messaging" | "document" | "image" | "geodata";
  attribution: "first_party" | "second_party" | "owner_ai" | "unknown";
  acquired_at?: string | null;
  raw_acquired_at?: string | null;
  metadata: NativeFields;
}
export interface ContextGeneration {
  generation_id: string;
  parser_id: string;
  parser_version: string;
  metadata: NativeFields;
}
/** `warning` is set client-side when the record fails an identity, locator or ordering check; the record is still shown with the warning. */
export interface ContextRecord {
  warning?: string;
  native_id: string;
  ordinal: number;
  locator: NativeFields;
  kind: string;
  content?: string | null;
  role?: string | null;
  parent_native_ids: string[];
  branch_id?: string | null;
  occurred_at?: string | null;
  known_at?: string | null;
  raw_time?: string | null;
  native: NativeFields;
}
export interface SourceAnnotation {
  revision: number;
  title: string;
  notes: string;
}
export interface ContextSourceEnvelope {
  warnings?: string[];
  scope: string;
  selection: { unit_id: string; occurrence_id: string; version_id: string; generation_id: string | null };
  source: ContextSourceVersion;
  annotation?: SourceAnnotation;
  catalog: {
    revision: number;
    metadata_state: string;
    missing_metadata: string[];
    membership_state: string;
    review_state?: "pending_p2";
  };
}
export interface ContextGenerationEnvelope extends ContextSourceEnvelope {
  generation: ContextGeneration;
}
export interface ContextRecordsEnvelope extends ContextGenerationEnvelope {
  items: ContextRecord[];
  next_after_ordinal: number | null;
}

const prefix = `${import.meta.env.VITE_API_URL || ""}/api/context-reader`;

/** Keep a review-authorized response out of the published reader's cache entry. */
export function contextReaderKey(selection?: ContextSelection | null) {
  return [
    "context-reader",
    selection?.unit_id,
    selection?.occurrence_id,
    selection?.version_id,
    selection?.generation_id ?? null,
    ...(selection?.p2_workflow_id ? [selection.p2_workflow_id] : []),
  ] as const;
}

/** Keep each exact source coordinate in a read request without filling absent identifiers. */
function coordinates(selection: ContextSelection): URLSearchParams {
  const params = new URLSearchParams();
  for (const key of ["unit_id", "occurrence_id", "version_id"] as const) {
    if (!selection[key]?.trim()) throw new Error(`Missing canonical ${key}.`);
    params.set(key, selection[key]);
  }
  if (selection.generation_id) params.set("generation_id", selection.generation_id);
  if (selection.p2_workflow_id) params.set("p2_workflow_id", selection.p2_workflow_id);
  return params;
}

/** Check returned source/generation identity and list every mismatch as a warning; never throws, so one bad echo cannot blank the page.
 * Inputs: the envelope and the requested selection. Output: the same envelope with `warnings` naming each difference. Effects: none.
 */
function validateSelection<T extends ContextSourceEnvelope>(body: T, selection: ContextSelection): T {
  const warnings: string[] = [];
  if (!body.source || !body.selection || typeof body.scope !== "string" || !body.catalog)
    warnings.push("The reader returned an incomplete source envelope.");
  for (const key of ["unit_id", "occurrence_id", "version_id"] as const) {
    if (body.selection && body.selection[key] !== selection[key])
      warnings.push(`The reader echoed a different ${key} (${String(body.selection[key])}).`);
    if (body.source && body.source[key] !== selection[key])
      warnings.push(`The source record carries a different ${key} (${String(body.source[key])}).`);
  }
  if (selection.generation_id && body.selection && body.selection.generation_id !== selection.generation_id)
    warnings.push(`The reader echoed a different generation (${String(body.selection.generation_id)}).`);
  return { ...body, warnings };
}

/** Request one native envelope; HTTP failures remain explicit and never trigger legacy fallback. */
async function read<T extends ContextSourceEnvelope>(
  operation: string,
  selection: ContextSelection,
  params: URLSearchParams,
  signal?: AbortSignal
): Promise<T> {
  const response = await fetch(`${prefix}/${operation}?${params}`, { credentials: "same-origin", signal });
  const raw = await response.text();
  let body: { detail?: string | { message?: string } } & Record<string, unknown>;
  try {
    body = raw ? JSON.parse(raw) : {};
  } catch {
    body = { detail: raw.slice(0, 500) };
  }
  if (!response.ok)
    throw new ApiError(
      typeof body.detail === "string"
        ? body.detail
        : body.detail?.message || `Canonical reader unavailable (${response.status}).`,
      response.status,
      body
    );
  return validateSelection(body as unknown as T, selection);
}

/** Read immutable original metadata separately from catalog classification/membership assertions. */
export function readContextSource(selection: ContextSelection, signal?: AbortSignal) {
  return read<ContextSourceEnvelope>("source", selection, coordinates(selection), signal);
}

/** Save one attributed title/notes revision against the exact original shown in Workbench. */
export async function saveSourceAnnotation(
  selection: ContextSelection,
  edit: SourceAnnotation
): Promise<ContextSourceEnvelope> {
  const response = await fetch(`${prefix}/source/annotation?${coordinates(selection)}`, {
    method: "PATCH",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_revision: edit.revision, title: edit.title, notes: edit.notes }),
  });
  const payload = await response.json();
  if (!response.ok)
    throw new ApiError(
      typeof payload.detail === "string" ? payload.detail : "Source metadata could not be saved.",
      response.status,
      payload
    );
  return validateSelection(payload as ContextSourceEnvelope, selection);
}

/** Read one exact generation; an absent generation is not replaced with the latest. */
export async function readContextGeneration(
  selection: ContextSelection,
  signal?: AbortSignal
): Promise<ContextGenerationEnvelope> {
  if (!selection.generation_id) throw new Error("Select an exact parser generation before reading its records.");
  const body = await read<ContextGenerationEnvelope>("generation", selection, coordinates(selection), signal);
  if (body.generation?.generation_id !== selection.generation_id)
    return {
      ...body,
      warnings: [...(body.warnings ?? []), "The generation payload does not match the selected generation."],
    };
  return body;
}

/** Page native records in source order with a bounded ordinal cursor and complete native payloads. */
export async function readContextRecords(
  selection: ContextSelection,
  afterOrdinal = -1,
  limit = 200,
  signal?: AbortSignal
): Promise<ContextRecordsEnvelope> {
  if (!selection.generation_id) throw new Error("Select an exact parser generation before reading its records.");
  if (
    !Number.isSafeInteger(afterOrdinal) ||
    afterOrdinal < -1 ||
    !Number.isSafeInteger(limit) ||
    limit < 1 ||
    limit > 500
  )
    throw new Error("Invalid canonical record page bounds.");
  const params = coordinates(selection);
  params.set("after_ordinal", String(afterOrdinal));
  params.set("limit", String(limit));
  const body = await read<ContextRecordsEnvelope>("records", selection, params, signal);
  if (!Array.isArray(body.items))
    throw new Error("The record page has no items list; the reader answered with an unexpected body.");
  const warnings = [...(body.warnings ?? [])];
  if (body.generation?.generation_id !== selection.generation_id)
    warnings.push("The record page names a different generation than the one selected.");
  let ordinal = afterOrdinal;
  const items = body.items.map((item) => {
    const problems: string[] = [];
    if (typeof item.native_id !== "string" || !item.native_id) problems.push("no native id");
    if (!Number.isSafeInteger(item.ordinal) || item.ordinal <= ordinal) problems.push("source order is not increasing");
    if (!item.locator || !Object.keys(item.locator).length) problems.push("no source locator");
    if (Number.isSafeInteger(item.ordinal)) ordinal = Math.max(ordinal, item.ordinal);
    return problems.length
      ? {
          ...item,
          native_id: item.native_id || `record-${String(item.ordinal)}`,
          warning: `This record ${problems.join(" and ")}.`,
        }
      : item;
  });
  const cursor = body.next_after_ordinal;
  if (cursor !== null && (!Number.isSafeInteger(cursor) || cursor <= afterOrdinal)) {
    warnings.push("The reader returned a cursor that does not advance; no further pages are requested.");
    return { ...body, items, warnings, next_after_ordinal: null };
  }
  return { ...body, items, warnings };
}

/** Link the exact authorized original; source bytes remain independent of successful processing. */
export function contextOriginalUrl(selection: ContextSelection): string {
  return `${prefix}/original?${coordinates(selection)}`;
}

/** Link the verified SBV artifact for an exact selected row. */
export function contextRecordOriginalUrl(selection: ContextSelection, ordinal: number): string {
  return `${prefix}/records/${ordinal}/original?${coordinates(selection)}`;
}

/** Preview at most the first 256 KiB of the retained raw record. */
export async function readContextRecordOriginal(selection: ContextSelection, ordinal: number, signal?: AbortSignal) {
  const response = await fetch(contextRecordOriginalUrl(selection, ordinal), {
    credentials: "same-origin",
    headers: { Range: "bytes=0-262143" },
    signal,
  });
  if (!response.ok) throw new ApiError("Original record preview unavailable.", response.status);
  const range = response.headers.get("Content-Range")?.match(/^bytes \d+-(\d+)\/(\d+)$/);
  return { content: await response.text(), truncated: Boolean(range && Number(range[1]) + 1 < Number(range[2])) };
}

/** Read canonical source coordinates from shared workspace or compatibility reader URLs. */
export function contextSelectionFromParams(params: URLSearchParams): ContextSelection | null {
  const unit = params.get("context_unit");
  const occurrence = params.get("occurrence");
  const version = params.get("version");
  if (!unit || !occurrence || !version) return null;
  const generation = params.get("generation");
  const p2Workflow = params.get("p2_workflow_id");
  return {
    unit_id: unit,
    occurrence_id: occurrence,
    version_id: version,
    ...(generation ? { generation_id: generation } : {}),
    ...(generation && p2Workflow ? { p2_workflow_id: p2Workflow } : {}),
  };
}
