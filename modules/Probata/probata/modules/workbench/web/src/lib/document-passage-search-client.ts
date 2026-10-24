import { apiFetch } from "@/lib/api-client";
import { documentReadHref, safeDocumentReturn } from "@/lib/document-context";
import type { MatterMode } from "@/lib/shared/types";

/** Exact narrative/document coordinates returned after actor-owned full-body validation. */
export interface DocumentPassage {
  object_id: string;
  text: string;
  score: number;
  locator: { contract: "context-document-passage/v1"; workflow_id: string; source_version_ref: string;
    body_ref: string; coordinate_system: "unicode_codepoints"; start: number; end: number; quote: string;
    source_ref: string | null; provider_version_id: string | null; source_kind: "narrative" | "document" | "ai_derived_document";
    source_format: "plain_text" | "markdown"; attribution: string; prepared_ref: string | null };
}
export interface DocumentPassagePage {
  contract: "context-document-search/v1";
  binding: { workflow_id: string; source_version_ref: string; body_ref: string };
  query: string; collection: string; items: DocumentPassage[]; next_cursor: string | null;
  window_limit_reached: boolean; note: string;
}

/** Search passages in one actual workflow-owned document through the existing BFF.
 * Inputs: recorded workflow, keyword, bound cursor and abort signal. Output:
 * independently validated passages. Effects: one same-origin GET; no provider,
 * dispatch or mutation. Use for a document selected from its receipt/reader.
 */
export function searchDocumentPassages(workflow: string, query: string, cursor: string | null, signal?: AbortSignal,
  expected?: { version: string | null; bodyRef: string | null }) {
  const params = new URLSearchParams({ q: query });
  if (cursor) params.set("cursor", cursor);
  if (expected?.version) params.set("source_version_ref", expected.version);
  if (expected?.bodyRef) params.set("body_ref", expected.bodyRef);
  return apiFetch<DocumentPassagePage>(`/api/imported/documents/${encodeURIComponent(workflow)}/search?${params}`, { signal });
}

/** Open the typed document reader without converting prose into AI or human messages.
 * Inputs: validated passage and internal return URL. Output: existing Read URL
 * with exact version/body and exclusive Unicode range. Effects: none. The
 * reader must reject changed bindings; no master ID or generation is invented.
 */
export function documentPassageHref(passage: DocumentPassage, returnTo: string, mode: MatterMode = "LIVE"): string {
  const source = passage.locator;
  if (source.contract !== "context-document-passage/v1" || source.coordinate_system !== "unicode_codepoints"
    || !source.workflow_id || !source.source_version_ref || !source.body_ref
    || !Number.isSafeInteger(source.start) || !Number.isSafeInteger(source.end) || source.start < 0 || source.end <= source.start
    || Array.from(source.quote).length !== source.end - source.start || source.quote !== passage.text
    || !safeDocumentReturn(returnTo)) throw new Error("The exact document source binding is unavailable.");
  return documentReadHref({ workflow: source.workflow_id, version: source.source_version_ref,
    bodyRef: source.body_ref, start: source.start, end: source.end, returnTo }, mode);
}
