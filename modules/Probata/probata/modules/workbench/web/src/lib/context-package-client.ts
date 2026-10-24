// Byline: Codex · GPT-6 · 2026-10-12.
import { ApiError } from "@/lib/api-client";

/** Server-recorded placement; paths and classifications never come from filename guesses. */
export interface PackagePlacement {
  domain?: string | null;
  category?: string | null;
  path?: string | string[] | null;
  basis?: unknown;
  unresolved?: boolean;
  inherited_from?: string | null;
  [key: string]: unknown;
}

/** Source coordinates are preserved as returned, including unrecognized native fields. */
export type PackageSourceRef = string | Record<string, unknown>;

/** Actual edge inventory, not a locally inferred relationship taxonomy. */
export interface PackageEdge {
  id?: string;
  from?: string;
  to?: string;
  relation?: string;
  target?: string;
  direction?: string;
  source_refs?: PackageSourceRef[];
  basis?: unknown;
  [key: string]: unknown;
}

/** Backend capability descriptors determine which writes the operator can invoke. */
export interface PackageCapability {
  operation: string;
  available?: boolean;
  reason?: string;
  label?: string;
  path?: string;
  method?: string;
  [key: string]: unknown;
}

/** One source-linked extraction, complete document, metadata record or reviewable finding. */
export interface ContextPackageItem {
  id: string;
  kind: string;
  label: string;
  fields: Record<string, unknown>;
  source_refs: PackageSourceRef[];
  edges: PackageEdge[];
  review_state: string;
  revision: string | number;
  capabilities: Array<string | PackageCapability>;
  placement?: PackagePlacement;
  [key: string]: unknown;
}

/** Dynamic section inventory includes unavailable sections and their actual reasons. */
export interface ContextPackageSection { id: string; label: string; count: number | null; available: boolean; reason?: string | null }

/** A bounded package snapshot, independent of legacy normalized-message identifiers. */
export interface ContextPackageSnapshot {
  package_ref: string;
  source_ref: string;
  source_version_ref: string;
  source_type: string;
  revision: string | number;
  metadata: Record<string, unknown>;
  placement?: PackagePlacement;
  domain?: string | null;
  category?: string | null;
  path?: string | string[] | null;
  classification_basis?: unknown;
  sections: ContextPackageSection[];
  items: ContextPackageItem[];
  next_cursor?: string | null;
  capabilities?: Array<string | PackageCapability>;
  [key: string]: unknown;
}

const API_BASE = import.meta.env.VITE_API_URL || "";

/** Fetch typed package data through the same-origin BFF.
 * Inputs: API path and abortable request. Output: server JSON. Effects: HTTP only.
 * Pick for context package routes; errors retain status and never imply a saved correction.
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { credentials: "same-origin", ...init });
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: unknown };
    throw new ApiError(typeof body.detail === "string" ? body.detail : `Context review request failed (${response.status})`, response.status);
  }
  return response.json() as Promise<T>;
}

/** Read one section page of the exact selected extracted package.
 * Inputs: native handle, section, cursor and signal. Output: inventory and source-linked items.
 * Effects: bounded GET. Pick instead of normalizing a native source into legacy messages.
 */
export function getContextPackage(handle: string, section: string, cursor: string, signal?: AbortSignal): Promise<ContextPackageSnapshot> {
  const query = new URLSearchParams();
  if (section) query.set("section", section);
  if (cursor) query.set("cursor", cursor);
  return request(`/api/context/packages/${encodeURIComponent(handle)}?${query}`, { signal });
}
