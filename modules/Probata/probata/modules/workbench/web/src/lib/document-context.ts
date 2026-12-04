// Byline: Codex · GPT-6 · 2026-10-24.
import { apiFetch } from "@/lib/api-client";
import type { MatterMode } from "@/lib/shared/types";

export interface DocumentSourceRequest {
  source_ref: string;
  provider_version_id: string;
  historical_source_version_id?: string;
  source_sha256?: string;
  source_kind: "narrative" | "document" | "ai_derived_document";
  declared_format: "plain_text" | "markdown";
  title: string;
  attribution: "unspecified" | "owner_account" | "ai_derived" | "mixed";
  matter_id?: string;
  court_case_id?: string;
}
export interface DocumentProgress {
  workflow_id: string;
  run_id?: string;
  status: string;
  reason?: string;
  source_version_ref?: string;
  retained_ref?: string;
  decoded_ref?: string;
  body_ref?: string;
  search_status?: string;
  [key: string]: unknown;
}
export interface RetainedDocument {
  workflow_id: string;
  source_version_ref: string;
  body_ref: string;
  text: string;
  search_status: string;
  run_id?: string;
  source_ref?: string;
  title?: string;
  attribution?: string;
  source_workflow_id?: string;
  pipeline_recipe?: string;
  generation_ref?: string;
  chunker_id?: string;
}
export interface DocumentLocation {
  workflow: string;
  version?: string;
  start?: number;
  end?: number;
  quote?: string;
  bodyRef?: string;
  returnTo?: string;
}

/** Submit a retained document reference without placing it or normalizing prose as chat.
 * Inputs: original upload/version, attribution, mode and stable retry key. Output: actual execution IDs.
 * Effects: one actor-bound POST; use after byte retention, never to retry a terminal workflow with a new key.
 */
export async function startDocumentSource(body: DocumentSourceRequest, key: string, mode: MatterMode) {
  if (mode !== "LIVE") throw new Error("Document writes are unavailable in Dev until isolation is implemented.");
  const result = await apiFetch<{ workflow_id: string; run_id: string }>("/api/context/sources?mode=LIVE", {
    method: "POST",
    headers: { "Content-Type": "application/json", "Idempotency-Key": key },
    body: JSON.stringify(body),
  });
  if (!result.workflow_id || !result.run_id)
    throw new Error("The server did not return document execution references.");
  return result;
}

/** Read the existing workflow status without interpreting queued or partial as searchable.
 * Inputs: returned workflow and cancellation signal. Output: unchanged receipt. Effects: GET only.
 */
export async function getDocumentProgress(workflow: string, signal?: AbortSignal) {
  const result = await apiFetch<DocumentProgress>("/api/context/sources/workflows/" + encodeURIComponent(workflow), {
    signal,
  });
  if (result.workflow_id !== workflow || typeof result.status !== "string")
    throw new Error("Document status did not match the requested workflow.");
  return result;
}

/** Reopen complete actor-owned document text and reject a mismatched version.
 * Inputs: returned workflow, optional exact version and abort signal. Output: full UTF-8 document.
 * Effects: GET only; choose for prose, never a message viewer or an arbitrary file path.
 */
export async function getRetainedDocument(location: DocumentLocation, signal?: AbortSignal) {
  const result = await apiFetch<RetainedDocument>(
    "/api/context/sources/workflows/" + encodeURIComponent(location.workflow) + "/document",
    { signal }
  );
  if (
    result.workflow_id !== location.workflow ||
    typeof result.text !== "string" ||
    !result.source_version_ref ||
    !result.body_ref
  )
    throw new Error("The document reader returned incomplete source references.");
  if (location.version && result.source_version_ref !== location.version)
    throw new Error("The returned source version does not match this document link.");
  if (location.bodyRef && result.body_ref !== location.bodyRef)
    throw new Error("The returned body reference does not match this document link.");
  return result;
}

/** Build a reloadable document/passage link from returned workflow and source version.
 * Inputs: exact reference and optional half-open Unicode-codepoint offsets. Output: /read URL.
 * Effects: none; use this contract for search source-return, never UTF-16 offsets.
 */
export function documentReadHref(location: DocumentLocation, mode: MatterMode = "LIVE") {
  const query = new URLSearchParams({ document_workflow: location.workflow, mode });
  if (location.version) query.set("document_version", location.version);
  if (location.start !== undefined) query.set("document_start", String(location.start));
  if (location.end !== undefined) query.set("document_end", String(location.end));
  if (location.bodyRef) query.set("document_body_ref", location.bodyRef);
  if (location.returnTo && safeDocumentReturn(location.returnTo)) query.set("return_to", location.returnTo);
  if (location.quote !== undefined) query.set("document_quote", location.quote);
  return "/read?" + query;
}

/** Describe independent retention, processing and search receipts without inferring success.
 * Input: actual workflow response. Output: operator status text. Effects: none.
 */
export function documentStatusText(progress: DocumentProgress) {
  if (progress.status === "partial" || progress.status === "failed")
    return "Processing incomplete; retained text remains available when decoded";
  if (progress.status === "complete") return "Processing finished; not searchable yet";
  return progress.retained_ref
    ? "Document retained; processing continues"
    : "Processing requested; document retention is not yet confirmed";
}

/** Accept only the internal mobile-search return path; reject origins and other destinations.
 * Input: optional URL string. Output: bounded relative URL or null. Effects: none.
 */
export function safeDocumentReturn(value: string | undefined): string | null {
  if (!value || value.length > 8192 || !value.startsWith("/m/search?") || value.includes("\\")) return null;
  const parsed = new URL(value, "https://workbench.invalid");
  return parsed.origin === "https://workbench.invalid" && parsed.pathname === "/m/search"
    ? parsed.pathname + parsed.search
    : null;
}

/** Resume the exact observed terminal document run without changing generation or source.
 * Inputs: actual workflow/run/version and active mode. Outputs: actual resumed execution IDs.
 * Effects: one POST with a stable key derived from the predecessor run; transport retries remain identical.
 */
export async function resumeDocumentSource(progress: DocumentProgress, mode: MatterMode) {
  if (mode !== "LIVE") throw new Error("Document recovery is unavailable in Dev until isolation is implemented.");
  if (!progress.run_id || !progress.source_version_ref || !["partial", "failed"].includes(progress.status))
    throw new Error("Refresh the stopped workflow to obtain its exact run and source version before resuming.");
  const result = await apiFetch<{ workflow_id: string; run_id: string }>(
    "/api/context/sources/workflows/" + encodeURIComponent(progress.workflow_id) + "/document/resume?mode=LIVE",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": "document-resume:" + progress.workflow_id + ":" + progress.run_id,
      },
      body: JSON.stringify({ run_id: progress.run_id, source_version_ref: progress.source_version_ref }),
    }
  );
  if (!result.workflow_id || !result.run_id) throw new Error("The server did not return resumed execution references.");
  return result;
}

/** Recognize supported prose formats without reading text or guessing a chat provider.
 * Input: display filename. Output: supported extension flag. Effects: none; actual bytes are validated server-side.
 */
export function isTextDocument(name: string) {
  return /\.(txt|md|markdown)$/i.test(name);
}
