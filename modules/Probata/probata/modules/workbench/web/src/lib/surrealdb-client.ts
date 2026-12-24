/** SurrealDB context-record client for the TanStack message viewer.
 * Inputs: exact unit/occurrence/version/generation pins. Outputs: validated native envelopes.
 * Effects: same-origin authorized reads and writes only; no parse-on-read, no invented source identity.
 * All config from env vars (VITE_API_URL) — nothing hardcoded per AGENTS.md.
 */
import { ApiError } from "./api-client";

export type NativeFields = Record<string, unknown>;

export interface SurrealContextRecord {
  id: string;
  ordinal: number | null;
  occurred_at: string | null;
  known_at: string | null;
  content: string | null;
  native: NativeFields;
}

export interface SurrealContextRecordPage {
  items: SurrealContextRecord[];
  next_after_ordinal: number | null;
}

const prefix = `${import.meta.env.VITE_API_URL || ""}/api/context-reader`;

function coordinates(selection: { unit_id: string; occurrence_id: string; version_id: string; generation_id?: string | null }): URLSearchParams {
  const params = new URLSearchParams();
  for (const key of ["unit_id", "occurrence_id", "version_id"] as const) {
    if (!selection[key]?.trim()) throw new Error(`Missing canonical ${key}.`);
    params.set(key, selection[key]);
  }
  if (selection.generation_id) params.set("generation_id", selection.generation_id);
  return params;
}

async function readJson(url: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(url, { credentials: "same-origin", signal });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : body.detail?.message || detail;
    } catch {
      // not JSON, use status-based message
    }
    throw new ApiError(detail, response.status);
  }
  return response.json();
}

/** Page native context records in source order with a bounded ordinal cursor. */
export async function listContextRecords(
  generationId: string | null,
  afterOrdinal: number,
  limit: number,
  selection: { unit_id: string; occurrence_id: string; version_id: string; generation_id?: string | null },
  signal?: AbortSignal
): Promise<SurrealContextRecordPage> {
  if (!generationId) throw new Error("Select an exact generation before reading its records.");
  const params = coordinates(selection);
  params.set("after_ordinal", String(afterOrdinal));
  params.set("limit", String(limit));
  const body = await readJson(`${prefix}/records?${params}`, signal);
  const page = body as { items?: unknown[]; next_after_ordinal?: number | null };
  return {
    items: Array.isArray(page.items) ? page.items.map((item, index) => {
      const row = item as Record<string, unknown> | null;
      return ({
        id: typeof row?.id === "string" ? row.id : `record-${index}`,
        ordinal: typeof row?.ordinal === "number" ? row.ordinal : null,
        occurred_at: typeof row?.occurred_at === "string" ? row.occurred_at : null,
        known_at: typeof row?.known_at === "string" ? row.known_at : null,
        content: typeof row?.content === "string" ? row.content : null,
        native: row && typeof row === "object" && !Array.isArray(row) ? (row as NativeFields) : {},
      });
    }) : [],
    next_after_ordinal: page.next_after_ordinal ?? null,
  };
}

/** Annotate selected records with a note. */
export async function annotateRecords(
  ids: string[],
  { note, created_by, created_at }: { note: string; created_by: string; created_at: string }
): Promise<void> {
  const response = await fetch(`${prefix}/records/annotate`, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ record_ids: ids, note, created_by, created_at }),
  });
  if (!response.ok) throw new ApiError("Annotation failed.", response.status);
}

/** Update contact names for selected records. */
export async function updateRecordContactNames(ids: string[], contactName: string): Promise<void> {
  const response = await fetch(`${prefix}/records/contact-name`, {
    method: "PATCH",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ record_ids: ids, contact_name: contactName }),
  });
  if (!response.ok) throw new ApiError("Contact name update failed.", response.status);
}
