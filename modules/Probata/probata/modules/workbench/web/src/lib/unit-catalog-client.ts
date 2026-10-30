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
