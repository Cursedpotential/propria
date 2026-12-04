/** Read the platform catalog (SurrealDB intake/context `context_unit_catalog`) for the Catalog mode of the Source Package card.
 * Every call is a same-origin GET under `/api/unit-catalog`; the backend supplies the actor and matter. The paths stay the same when the
 * Workbench API relay moves into the Probata Platform API (plan CP), so nothing here changes then. Read-only: no register, no process.
 */
import type { QueryClient } from "@tanstack/react-query";

/** One registered source version inside a unit, as the catalog projection stores it (`versions[selection_key]`). */
export interface CatalogUnitVersion {
  source?: {
    source_ref?: string;
    provider_version_id?: string | null;
    source_kind?: string;
    acquired_at?: string | null;
    metadata?: Record<string, unknown>;
  };
  selection?: { unit_id?: string; occurrence_id?: string; version_id?: string; generation_id?: string | null };
  generation?: {
    generation_id?: string;
    parser_id?: string;
    parser_version?: string;
    metadata?: Record<string, unknown>;
  } | null;
  metadata_state?: string;
  temporal_bounds?: { start?: string | null; end?: string | null };
}
/** One declared member slot (`declaration.members[]`). */
export interface CatalogDeclaredMember {
  member_id: string;
  native_path: string;
  required?: boolean;
  source?: { source_ref?: string; provider_version_id?: string; occurrence_id?: string; version_id?: string } | null;
  metadata?: Record<string, unknown>;
}
/** The unit declaration: boundary, membership, cell link and physical home. */
export interface CatalogDeclaration {
  unit_id?: string;
  unit_slug?: string;
  boundary?: string;
  category?: string;
  revision?: number;
  member_revision?: number;
  members?: CatalogDeclaredMember[];
  container_id?: string | null;
  member_count?: number | null;
  source_root?: string;
  home?: { provider?: string; bucket?: string; key?: string; version_id?: string } | string | null;
  metadata?: Record<string, unknown>;
}
/** One unit as `GET /api/unit-catalog` lists it and `GET /api/unit-catalog/{id}` reads it. A package is a unit. */
export interface CatalogUnit {
  unit_id: string;
  revision: number;
  classification?: Record<string, string>;
  declaration?: CatalogDeclaration;
  versions?: Record<string, CatalogUnitVersion>;
  date_start?: string | null;
  date_end?: string | null;
  missing_metadata?: string[];
  missing_required_members?: string[];
  container_id?: string | null;
  [key: string]: unknown;
}
export interface CatalogUnitPage {
  scope?: string;
  total: number;
  items: CatalogUnit[];
  next_after: string | null;
}

/** A failed catalog call with the server's status and its own detail text. */
export class PlatformCatalogError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "PlatformCatalogError";
    this.status = status;
  }
}

async function catalogGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/unit-catalog${path}`, {
    method: "GET",
    headers: { Accept: "application/json" },
    credentials: "same-origin",
    signal,
  });
  const raw = await response.text();
  let body: unknown = null;
  try {
    body = raw ? JSON.parse(raw) : null;
  } catch {
    body = null;
  }
  if (!response.ok) {
    const detail = body && typeof body === "object" && "detail" in body ? (body as { detail: unknown }).detail : null;
    throw new PlatformCatalogError(
      response.status,
      typeof detail === "string" && detail ? detail : `Platform catalog request failed (${response.status})`
    );
  }
  return body as T;
}

/** Read one page of accepted units in unit-id order.
 * Inputs: optional `after` cursor (the previous page's `next_after`) and page size (1 to 100). Output: the page with the whole-filter total.
 * Effects: one GET. Choose `listAllCatalogUnits` to fill the tree; this one for a single page.
 */
export function listCatalogUnits(
  args: { after?: string; limit?: number } = {},
  signal?: AbortSignal
): Promise<CatalogUnitPage> {
  const query = new URLSearchParams({ limit: String(args.limit ?? 100) });
  if (args.after) query.set("after", args.after);
  return catalogGet(`?${query}`, signal);
}

/** Read every accepted unit by following `next_after` until the catalog ends.
 * Inputs: abort signal. Output: all units and the server total. Effects: one GET per 100 units; stops on a repeated cursor so a bad server can't loop it.
 */
export async function listAllCatalogUnits(signal?: AbortSignal): Promise<{ total: number; items: CatalogUnit[] }> {
  const items: CatalogUnit[] = [];
  let after: string | undefined;
  let total = 0;
  const seen = new Set<string>();
  for (;;) {
    const page = await listCatalogUnits({ after, limit: 100 }, signal);
    total = page.total;
    items.push(...page.items);
    if (!page.next_after || seen.has(page.next_after)) break;
    seen.add(page.next_after);
    after = page.next_after;
  }
  return { total, items };
}

/** Reopen one unit with its declaration, versions and metadata state. Inputs: exact unit id. Output: the unit or a 404 error. Effects: one GET. */
export function readCatalogUnit(unitId: string, signal?: AbortSignal): Promise<CatalogUnit> {
  return catalogGet(`/${encodeURIComponent(unitId)}`, signal);
}

/** TanStack Query key root for every platform catalog read; invalidating it refreshes the whole Catalog mode. */
export const PLATFORM_CATALOG_KEY = ["platform-catalog"] as const;
export const catalogUnitsKey = () => [...PLATFORM_CATALOG_KEY, "units"] as const;
export const catalogUnitKey = (unitId: string) => [...PLATFORM_CATALOG_KEY, "unit", unitId] as const;

/** Tables whose changes mean the catalog view is stale (the platform catalog in intake/context). */
export const CATALOG_TABLES: ReadonlySet<string> = new Set(["context_unit_catalog", "context_unit_source_lookup"]);

/** One change pushed by the live channel (`/api/live`, plan D10). Only `table` is required; `unit_id` narrows the refresh. */
export interface CatalogLiveEvent {
  table?: string;
  action?: string;
  unit_id?: string;
  [key: string]: unknown;
}

/** Mark the catalog stale after a pushed change so open views refetch without a reload.
 * Inputs: the shared query client and one live event. Output: whether the event touched the catalog. Effects: invalidates the
 * unit list and, when the event names a unit, that unit's read. Events for other tables are ignored. Choose it as the live channel's catalog handler.
 */
export function applyCatalogLiveEvent(
  client: Pick<QueryClient, "invalidateQueries">,
  event: CatalogLiveEvent
): boolean {
  if (!event || typeof event.table !== "string" || !CATALOG_TABLES.has(event.table)) return false;
  void client.invalidateQueries({ queryKey: catalogUnitsKey() });
  if (typeof event.unit_id === "string" && event.unit_id)
    void client.invalidateQueries({ queryKey: catalogUnitKey(event.unit_id) });
  return true;
}
