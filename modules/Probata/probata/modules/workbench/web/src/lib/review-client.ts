// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
// STUB: hand-written types until review request bodies are in OpenAPI (G3).
// Source: server/review/models.py:115–229, routes.py:109–196, plan_routes.py:126;
// modules/engine/packageprocess/reviews_types.go:227–277,364–382, at534855f85.
// Real HTTP operations; the annotation concerns generated types only.

export type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue };
export type ReviewPause = "P1" | "P2" | "P3";
export type Relevance = "relevant" | "irrelevant" | "unmarked";
export const METADATA_FIELDS = ["file_created_at", "device_timezone", "tz_source", "discovered_at", "source_type", "source_party", "device_holder", "device_id", "platform", "export_tool", "acquired_at", "acquisition_method", "identifier_person", "document_author", "document_date", "document_court", "document_type"] as const;
export type MetadataField = typeof METADATA_FIELDS[number];
export interface ProposedField { field: string; value: JsonValue; source: string; targets?: string[] }
export interface MetadataProposal { file_key: string; revision: number; fields: ProposedField[] }
export interface PendingReview {
  file_key: string; batch_key?: string; path: string; pause: ReviewPause; revision: number;
  waiting_since: string; reminders_sent: number; proposal?: MetadataProposal; plan_ref?: string;
}
export interface PendingRun {
  workflow_id: string; run_id: string | null;
  pending: { workflow_id: string; package_id: string; reviews: PendingReview[] } | null;
  error: string | null;
}
export interface PendingResponse { runs: PendingRun[]; truncated: boolean }
export interface MetadataCorrection { field: MetadataField; value: JsonValue; target?: string; raw_id?: string; note?: string }
export interface MetadataDecisionBody {
  request_key: string; file_key: string; revision: number; approved_fields: MetadataField[];
  corrections: MetadataCorrection[]; relevance: Relevance;
}
export interface DecisionOutcome {
  decision_id: string; pause: ReviewPause; file_key?: string; batch_key?: string; revision: number;
  outcome: "released" | "rechunk" | "committing"; next_stage: string; actor: string; actor_kind: string;
}
export interface DecisionView {
  decision_id: string; workflow_id: string; pause: "metadata" | "chunks" | "candidates";
  update_name: "metadata_decision" | "chunk_decision" | "candidate_decision";
  target_key: string; revision: number; decided_by: string; is_test: boolean;
  delivery_state: "stored" | "applied" | "rejected" | "send_failed";
  attempts: number; run_id: string | null; outcome: DecisionOutcome | null; error: string | null;
  created?: boolean; retry?: { method: "POST"; path: string };
}
export interface DecisionReadback extends DecisionView {
  file_key: string | null; batch_key: string | null; actor_subject: string; actor_kind: string;
  stored_at: string | null; payload: Record<string, JsonValue>;
}

/** Retain a review refusal's status and response for stored/applied delivery reconciliation.
 * Inputs: status and parsed response. Output: typed error; effects: none.
 * Pick when a failed HTTP response may still contain a durable decision.
 */
export class ReviewError extends Error {
  constructor(public readonly status: number, public readonly body: unknown) {
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : undefined;
    super(typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : `Review request failed (${status})`);
    this.name = "ReviewError";
  }
}

/** Recover an actual decision from success or HTTP error responses without losing delivery state.
 * Input: parsed body. Output: decision or null; effects: none.
 * Pick for stored-send errors, request-key conflicts and applied-500 reconciliation.
 */
export function decisionInResponse(body: unknown): DecisionView | null {
  if (!body || typeof body !== "object") return null;
  if ("decision_id" in body && "delivery_state" in body && typeof body.decision_id === "string") return body as DecisionView;
  return "decision" in body ? decisionInResponse(body.decision) : null;
}

/** Call the browser review API with the current session and preserve non-2xx bodies.
 * Inputs: relative path, method, optional body/signal. Output: JSON; effects: one HTTP call.
 * Pick for review reads or explicit owner decisions; never starts a workflow or sends automatically.
 */
async function reviewRequest<T>(path: string, method: "GET" | "POST", body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/review${path}`, {
    method, credentials: "same-origin", signal,
    headers: { Accept: "application/json", ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const raw = await response.text();
  let result: unknown;
  try { result = raw ? JSON.parse(raw) : null; } catch { result = { detail: raw || `Review response was not JSON (${response.status})` }; }
  if (!response.ok) throw new ReviewError(response.status, result);
  return result as T;
}

/** Read waiting reviews, retaining global truncation and each run's query error.
 * Inputs: optional exact workflow and abort signal. Output: pending response; effects: GET only.
 * Pick before a decision and on focus; the caller filters actual container membership.
 */
export async function readPendingReviews(workflowId?: string, signal?: AbortSignal): Promise<PendingResponse> {
  const params = new URLSearchParams({ limit: "200" });
  if (workflowId) params.set("workflow_id", workflowId);
  const result = await reviewRequest<PendingResponse>(`/pending?${params}`, "GET", undefined, signal);
  if (!result || !Array.isArray(result.runs) || typeof result.truncated !== "boolean") throw new ReviewError(502, { detail: "Review API returned an invalid pending-review response." });
  return result;
}

/** Store/deliver one explicit P1 file decision with its caller-retained idempotency key.
 * Inputs: workflow delivery coordinate and frozen package-owned body. Output: decision; effects: POST.
 * Pick on the owner's Send; delivery retry uses retryStoredDecision instead.
 */
export function sendMetadataDecision(workflowId: string, body: MetadataDecisionBody): Promise<DecisionView> {
  return reviewRequest(`/runs/${encodeURIComponent(workflowId)}/metadata-decision`, "POST", body);
}

/** Retry an existing stored decision without replacing its payload or request key.
 * Input: decision ID. Output: delivery receipt; effects: POST without body.
 * Pick for stored/send_failed; rejected content requires refetch and reconciliation.
 */
export function retryStoredDecision(decisionId: string): Promise<DecisionView> {
  return reviewRequest(`/decisions/${encodeURIComponent(decisionId)}/send`, "POST");
}

/** Read actual stored choices, attribution and outcome of a known decision.
 * Inputs: decision ID and signal. Output: server readback; effects: GET only.
 * Pick after Send or from progress decisions[]; not a complete merged metadata snapshot.
 */
export async function readReviewDecision(decisionId: string, signal?: AbortSignal): Promise<DecisionReadback> {
  const result = await reviewRequest<DecisionReadback>(`/decisions/${encodeURIComponent(decisionId)}`, "GET", undefined, signal);
  if (!decisionInResponse(result) || !result.payload || typeof result.payload !== "object") throw new ReviewError(502, { detail: "Review API returned an invalid stored-decision response." });
  return result;
}
