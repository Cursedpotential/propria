// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
// Byline: Codex · GPT-6 · 2026-11-22 (source-defined P3 relevance).
// STUB: hand-written types until review request bodies are in OpenAPI (G3).
// Source: server/review/models.py:115–229, routes.py:109–196, plan_routes.py:126;
// modules/engine/packageprocess/reviews_types.go:227–277,364–382, at534855f85.
// Real HTTP operations; the annotation concerns generated types only.

export type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue };
export type ReviewPause = "P1" | "P2" | "P3";
export type Relevance = "relevant" | "irrelevant" | "unmarked";
export const METADATA_FIELDS = [
  "file_created_at",
  "device_timezone",
  "tz_source",
  "discovered_at",
  "source_type",
  "source_party",
  "device_holder",
  "backup_holder",
  "device_id",
  "platform",
  "export_tool",
  "acquired_at",
  "acquisition_method",
  "identifier_person",
  "document_author",
  "document_date",
  "document_court",
  "document_type",
] as const;
export type MetadataField = (typeof METADATA_FIELDS)[number];
export interface ProposedField {
  field: string;
  value: JsonValue;
  source: string;
  targets?: string[];
}
export interface SMSMetadata {
  counts?: { messages: number; conversations: number };
  counts_source: string;
  own_line?: string;
  own_lines?: string[];
  own_line_source: string;
}
export interface MetadataProposal {
  file_key: string;
  revision: number;
  fields: ProposedField[];
  sms?: SMSMetadata;
}
export interface PendingReview {
  file_key: string;
  batch_key?: string;
  path: string;
  pause: ReviewPause;
  revision: number;
  waiting_since: string;
  reminders_sent: number;
  proposal?: MetadataProposal;
  plan_ref?: string;
}
export interface RestartableReview {
  file_key: string;
  rejected_pause: ReviewPause | "commit";
  reason?: string;
  default_stage: "metadata" | "chunks";
}
export interface PendingRun {
  workflow_id: string;
  run_id: string | null;
  /** When the run started (list call only; null when unknown). Picks a package's current run. */
  started_at?: string | null;
  pending: {
    workflow_id: string;
    package_id: string;
    reviews: PendingReview[];
    restartable?: RestartableReview[];
  } | null;
  error: string | null;
}
export interface PendingResponse {
  runs: PendingRun[];
  truncated: boolean;
}
export interface MetadataCorrection {
  field: MetadataField;
  value: JsonValue;
  target?: string;
  raw_id?: string;
  note?: string;
}
export interface MetadataDecisionBody {
  request_key: string;
  file_key: string;
  revision: number;
  approved_fields: MetadataField[];
  corrections: MetadataCorrection[];
  relevance: Relevance;
  reject?: true;
  reason?: string;
}
export interface DecisionOutcome {
  decision_id: string;
  pause: ReviewPause;
  file_key?: string;
  batch_key?: string;
  revision: number;
  outcome: "released" | "rechunk" | "committing" | "rejected";
  next_stage: string;
  actor: string;
  actor_kind: string;
}
export interface DecisionView {
  decision_id: string;
  workflow_id: string;
  pause: "metadata" | "chunks" | "candidates";
  update_name: "metadata_decision" | "chunk_decision" | "candidate_decision";
  target_key: string;
  revision: number;
  decided_by: string;
  is_test: boolean;
  delivery_state: "stored" | "applied" | "rejected" | "send_failed";
  attempts: number;
  run_id: string | null;
  outcome: DecisionOutcome | null;
  error: string | null;
  created?: boolean;
  retry?: { method: "POST"; path: string };
  analysis_publication?: {
    workflow_id?: string;
    state: string;
    error?: string;
    retry?: { method: "POST"; path: string };
    receipt?: { claims?: number; events?: number; skipped?: number };
  };
}
export interface DecisionReadback extends DecisionView {
  file_key: string | null;
  batch_key: string | null;
  actor_subject: string;
  actor_kind: string;
  stored_at: string | null;
  payload: Record<string, JsonValue>;
}

/** Immutable P2 plan geometry from server/context_chunks/package_plan.py (PlanState.document).
 * `position` is the turn's 0-based place in its conversation (show it); `ordinal` is the storage key decisions target.
 * The chunk-plan route fills `position` for plans stored before it existed (plan_routes.py, task p2text 2026-11-23). */
export interface PlanTurn {
  ordinal: number;
  position: number;
  conversation_id: string;
  message_id: string;
  native_id: string;
  role: string;
  raw_speaker: string;
  branch_id: string | null;
  chars: number;
  base_occurred_at: string | null;
  base_time_source: string;
  speaker: string | null;
  speaker_source: string;
  occurred_at: string | null;
  occurred_precision: string | null;
  time_source: string;
}
export interface PlanSegment {
  segment_id: string;
  conversation_id: string;
  first_ordinal: number;
  last_ordinal: number;
  turn_count: number;
  route_label: "keep" | "leave_behind" | null;
}
export interface PlanChunk {
  chunk_id: string;
  index: number;
  segment_id: string;
  conversation_id: string;
  first_ordinal: number;
  start_offset: number;
  last_ordinal: number;
  end_offset: number;
  turn_ordinals: number[];
  chars: number;
  speakers: string[];
  roles: string[];
  occurred_from: string | null;
  occurred_to: string | null;
  turns_without_date: number;
}
export interface ChunkCorrection {
  kind: "chunk_boundary" | "segment_boundary" | "speaker" | "occurred_at" | "route_label";
  target: string;
  value: JsonValue;
  scope: "item" | "identifier" | "file";
  note?: string;
}
export interface CorrectionTrace {
  decision_id: string;
  kind: string;
  target: string;
  value: JsonValue;
  scope?: string;
  note?: string | null;
  reason?: string;
}
export interface ChunkPlan {
  contract: "package-chunk-plan/v1";
  workflow_id: string;
  plan_revision: number;
  plan_ref: string;
  digest: string;
  created_at: string;
  matter_id: string;
  package_id: string;
  file_key: string;
  occurrence_id: string;
  version_id: string;
  generation_id: string;
  source_type: "ai_chat";
  platform_store: string;
  recipe: string;
  chunker: string;
  segmenter: string;
  max_chunk_chars: number;
  min_chunk_chars: number;
  generation: { template: JsonValue; record_count: number; records_sha256: string; text_chars: number };
  counts: {
    rows: number;
    text_turns: number;
    skipped_without_text: number;
    conversations: number;
    order: Record<string, string>;
  };
  basis: { metadata_decision_id: string; rechunk_decision_id: string | null; previous_plan_ref: string | null };
  corrections: { applied: CorrectionTrace[]; refused: CorrectionTrace[] };
  this_round: { applied: number; refused: number };
  turns: PlanTurn[];
  segments: PlanSegment[];
  chunks: PlanChunk[];
  chunk_starts: [number, number][];
  overrides: Record<string, JsonValue>;
  p1: { decision_id: string; device_timezone: string | null; identifier_people: Record<string, string> };
}
export interface ChunkDecisionBody {
  request_key: string;
  file_key: string;
  plan_revision: number;
  approve: boolean;
  corrections: ChunkCorrection[];
  relevance: { target: string; value: Relevance }[];
}

/** One P3 "Modify to keep" correction: Matt's value for one field of one kept candidate. */
export interface CandidateCorrection {
  candidate: string;
  field: string;
  value: string;
}
export interface CandidateDecisionBody {
  request_key: string;
  batch_key: string;
  revision: number;
  ticked: string[];
  rejected: string[];
  relevance?: Record<string, Relevance>;
  corrections?: CandidateCorrection[];
}

export interface HeldCandidate {
  id: string;
  kind: string;
  payload: Record<string, JsonValue>;
  quote?: string;
  extraction_pack?: { id: string; version: string };
  source: {
    generated: boolean;
    mixed_roles: boolean;
    touches_label: boolean;
    roles: string[];
    turns: { ordinal: number; native_id: string; role: string; turn_cp_start: number; turn_cp_end: number }[];
  } | null;
}

export interface HeldBatch {
  workflow_id: string;
  package_id: string;
  file_key: string;
  batch_key: string;
  occurrence_id: string;
  version_id: string;
  generation_id: string;
  candidate_count: number | null;
  candidates_read: number;
  generated_count: number;
  role_unproven_count: number;
  document_count: number;
  next_after_document: number | null;
  /** The fields "Modify to keep" may set and their allowed values (null: free text, or a date for occurred_at). */
  correction_form: Record<string, string[] | null>;
  documents: { document_id: string; conversation_id: string; candidates: HeldCandidate[] }[];
  decision?: { decision_id: string; revision: number; ticked: string[]; rejected: string[] };
  run?: { pause: ReviewPause | null; revision: number | null };
}

export interface HeldBatchReference {
  workflowId: string;
  packageId: string;
  fileKey: string;
  batchKey: string;
}

/** Link Activity to the existing exact-run Processing inspector. */
export function heldBatchProcessingHref(ref: HeldBatchReference, container?: string): string {
  const params = new URLSearchParams({
    package: ref.packageId,
    workflow: ref.workflowId,
    file: ref.fileKey,
    batch: ref.batchKey,
  });
  if (container) params.set("container", container);
  return `/processing?${params}`;
}

/** Retain a review refusal's status and response for stored/applied delivery reconciliation.
 * Inputs: status and parsed response. Output: typed error; effects: none.
 * Pick when a failed HTTP response may still contain a durable decision.
 */
export class ReviewError extends Error {
  constructor(
    public readonly status: number,
    public readonly body: unknown
  ) {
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
  if ("decision_id" in body && "delivery_state" in body && typeof body.decision_id === "string")
    return body as DecisionView;
  return "decision" in body ? decisionInResponse(body.decision) : null;
}

/** Call the browser review API with the current session and preserve non-2xx bodies.
 * Inputs: relative path, method, optional body/signal. Output: JSON; effects: one HTTP call.
 * Pick for review reads or explicit owner decisions; never starts a workflow or sends automatically.
 */
async function reviewRequest<T>(
  path: string,
  method: "GET" | "POST",
  body?: unknown,
  signal?: AbortSignal
): Promise<T> {
  const response = await fetch(`/v1/review${path}`, {
    method,
    credentials: "same-origin",
    signal,
    headers: { Accept: "application/json", ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const raw = await response.text();
  let result: unknown;
  try {
    result = raw ? JSON.parse(raw) : null;
  } catch {
    result = { detail: raw || `Review response was not JSON (${response.status})` };
  }
  if (!response.ok) throw new ReviewError(response.status, result);
  return result as T;
}

/** Read waiting reviews, retaining global truncation and each run's query error.
 * Inputs: optional exact workflow and abort signal. Output: pending response; effects: GET only.
 * Pick before a decision and on focus; the caller filters actual cell membership.
 */
export interface DeviceHolderSuggestion {
  person_id: string;
  name: string;
  matched_lines: number;
}

export function readDeviceHolderSuggestion(
  workflowId: string,
  fileKey: string,
  revision: number,
  signal?: AbortSignal
) {
  return reviewRequest<{ suggestion: DeviceHolderSuggestion | null }>(
    `/runs/${encodeURIComponent(workflowId)}/files/${encodeURIComponent(fileKey)}/device-holder?revision=${revision}`,
    "GET",
    undefined,
    signal
  );
}

export async function readPendingReviews(workflowId?: string, signal?: AbortSignal): Promise<PendingResponse> {
  const params = new URLSearchParams({ limit: "200" });
  if (workflowId) params.set("workflow_id", workflowId);
  const result = await reviewRequest<PendingResponse>(`/pending?${params}`, "GET", undefined, signal);
  if (!result || !Array.isArray(result.runs) || typeof result.truncated !== "boolean")
    throw new ReviewError(502, { detail: "Review API returned an invalid pending-review response." });
  return result;
}

/** Store/deliver one explicit P1 file decision with its caller-retained idempotency key.
 * Inputs: workflow delivery coordinate and frozen package-owned body. Output: decision; effects: POST.
 * Pick on the owner's Send; delivery retry uses retryStoredDecision instead.
 */
export function sendMetadataDecision(workflowId: string, body: MetadataDecisionBody): Promise<DecisionView> {
  return reviewRequest(`/runs/${encodeURIComponent(workflowId)}/metadata-decision`, "POST", body);
}

const smsMetadataRefreshReason = "Detect SMS backup metadata again";

export function isSMSMetadataRefresh(restart: RestartableReview): boolean {
  return (
    restart.rejected_pause === "P1" &&
    restart.default_stage === "metadata" &&
    restart.reason === smsMetadataRefreshReason
  );
}

/** Replace one stale SMS proposal using the existing owner decision and metadata-only restart.
 * Resume a previously applied Detect again rejection if delivery of the restart was interrupted.
 */
export async function detectSMSMetadataAgain(
  target: { packageId: string; workflowId: string; fileKey: string; revision?: number },
  requestKey: string
): Promise<void> {
  const { packageId, workflowId, fileKey, revision } = target;
  const { runs } = await readPendingReviews(workflowId);
  const run = runs.find((item) => item.workflow_id === workflowId);
  if (run?.error) throw new Error(run.error);
  const pending = run?.pending;
  if (pending?.workflow_id !== workflowId || pending.package_id !== packageId) {
    throw new Error("This package review has changed. Open the current review before trying again.");
  }
  const restartable = pending.restartable?.some((item) => item.file_key === fileKey && isSMSMetadataRefresh(item));
  if (!restartable) {
    const current = pending.reviews.find((item) => item.file_key === fileKey && item.pause === "P1");
    if (current?.proposal?.sms?.own_lines) return;
    if (
      revision === undefined ||
      !current?.proposal ||
      current.revision !== revision ||
      current.proposal.revision !== revision
    ) {
      throw new Error("This metadata proposal has changed. Open the current proposal before trying again.");
    }
    const receipt = await sendMetadataDecision(workflowId, {
      request_key: requestKey,
      file_key: fileKey,
      revision,
      reject: true,
      reason: smsMetadataRefreshReason,
      approved_fields: [],
      corrections: [],
      relevance: "unmarked",
    });
    if (
      receipt.delivery_state !== "applied" ||
      receipt.outcome?.outcome !== "rejected" ||
      receipt.outcome.file_key !== fileKey ||
      receipt.outcome.revision !== revision
    ) {
      throw new Error(receipt.error || "Workbench could not replace the previous metadata proposal.");
    }
  }
  const restart = await reviewRequest<{ outcome?: { outcome: string; file_key: string; stage: string } }>(
    `/runs/${encodeURIComponent(workflowId)}/restart`,
    "POST",
    {
      request_key: requestKey,
      file_key: fileKey,
      stage: "metadata",
      reason: smsMetadataRefreshReason,
    }
  );
  if (
    restart.outcome?.outcome !== "restarting" ||
    restart.outcome.file_key !== fileKey ||
    restart.outcome.stage !== "metadata"
  ) {
    throw new Error("Workbench could not confirm the metadata restart.");
  }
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
  const result = await reviewRequest<DecisionReadback>(
    `/decisions/${encodeURIComponent(decisionId)}`,
    "GET",
    undefined,
    signal
  );
  if (!decisionInResponse(result) || !result.payload || typeof result.payload !== "object")
    throw new ReviewError(502, { detail: "Review API returned an invalid stored-decision response." });
  return result;
}

/** Read a plan only from the selected file/run's advertised reference and expected revision.
 * Inputs: package/file/workflow and optional exact generation pins, plan ref/revision and signal.
 * Output: immutable geometry/labels; effects: GET only. Pick for P2; never invent text or ownership from echoed workflow.
 */
export async function readChunkPlan(
  file: {
    packageId: string;
    fileKey: string;
    workflowId: string;
    member?: { generation_id?: string; occurrence_id?: string; version_id?: string };
  },
  planRef: string,
  revision: number | undefined,
  signal?: AbortSignal
): Promise<ChunkPlan> {
  const params = new URLSearchParams({ file_key: file.fileKey, plan_ref: planRef });
  if (revision !== undefined) params.set("revision", String(revision));
  const plan = await reviewRequest<ChunkPlan>(
    `/runs/${encodeURIComponent(file.workflowId)}/chunk-plan?${params}`,
    "GET",
    undefined,
    signal
  );
  if (
    !plan ||
    plan.contract !== "package-chunk-plan/v1" ||
    plan.workflow_id !== file.workflowId ||
    plan.package_id !== file.packageId ||
    plan.file_key !== file.fileKey ||
    plan.plan_ref !== planRef ||
    (revision !== undefined && plan.plan_revision !== revision) ||
    !Number.isInteger(plan.plan_revision) ||
    plan.plan_revision < 1 ||
    !Array.isArray(plan.chunks) ||
    !Array.isArray(plan.turns) ||
    !Array.isArray(plan.segments)
  )
    throw new ReviewError(409, { detail: "Chunk plan identity or revision does not match this package file." });
  for (const key of ["generation_id", "occurrence_id", "version_id"] as const)
    if (file.member?.[key] && file.member[key] !== plan[key])
      throw new ReviewError(409, { detail: `Chunk plan ${key} does not match this package file.` });
  return plan;
}

/** One turn's share of a chunk: half-open Unicode code-point offsets in the turn text and in the chunk text. */
export interface ChunkTextPiece {
  ordinal: number;
  position: number;
  turn_start: number;
  turn_end: number;
  chunk_start: number;
  chunk_end: number;
}
/** A page of one conversation's real text (GET /v1/review/runs/{workflow}/chunk-plan/text, server/review/plan_routes.py). */
export interface ChunkPlanText {
  workflow_id: string;
  plan_ref: string;
  plan_revision: number;
  file_key: string;
  generation_id: string;
  conversation_id: string;
  offset_unit: "unicode_code_point";
  turn_count: number;
  chunk_count: number;
  after_chunk: number;
  next_after_chunk: number | null;
  chunks: {
    chunk_id: string;
    index: number;
    segment_id: string;
    chars: number;
    text: string;
    pieces: ChunkTextPiece[];
  }[];
  turns: { ordinal: number; position: number; role: string; text: string }[];
}

/** Read one page of whole chunks of one conversation, with their rebuilt text and the turns they hold.
 * Inputs: the same file/run/plan pins as readChunkPlan, the conversation, the cursor (last chunk index read, -1 to
 * start) and page size (1–200). Output: checked page; effects: GET only. Page with next_after_chunk until null.
 * Offsets are code points: slice turn text with Array.from(text), not String.slice.
 */
export async function readChunkPlanText(
  file: { fileKey: string; workflowId: string },
  planRef: string,
  revision: number | undefined,
  conversationId: string,
  afterChunk = -1,
  limit = 50,
  signal?: AbortSignal
): Promise<ChunkPlanText> {
  const params = new URLSearchParams({
    file_key: file.fileKey,
    plan_ref: planRef,
    conversation_id: conversationId,
    after_chunk: String(afterChunk),
    limit: String(limit),
  });
  if (revision !== undefined) params.set("revision", String(revision));
  const page = await reviewRequest<ChunkPlanText>(
    `/runs/${encodeURIComponent(file.workflowId)}/chunk-plan/text?${params}`,
    "GET",
    undefined,
    signal
  );
  if (
    !page ||
    page.workflow_id !== file.workflowId ||
    page.file_key !== file.fileKey ||
    page.plan_ref !== planRef ||
    page.conversation_id !== conversationId ||
    (revision !== undefined && page.plan_revision !== revision) ||
    !Array.isArray(page.chunks) ||
    !Array.isArray(page.turns)
  )
    throw new ReviewError(409, { detail: "Chunk text does not match this package file, plan and conversation." });
  return page;
}

/** Store/deliver one explicit P2 decision with the caller's frozen idempotency key.
 * Inputs: workflow and source-bound body. Output: actual decision; effects: POST on owner Send only.
 * Pick for plan approval/correction; replay stored delivery with retryStoredDecision.
 */
export function sendChunkDecision(workflowId: string, body: ChunkDecisionBody): Promise<DecisionView> {
  return reviewRequest(`/runs/${encodeURIComponent(workflowId)}/chunk-decision`, "POST", body);
}

/** Read every held candidate of the selected member and run, page by page, with their native turn pins.
 * Inputs: exact batch reference and signal. Output: the whole batch (all pages joined); effects: GETs only.
 * Each page holds whole Brain documents; every page must carry the same run, file, batch and source pins.
 */
export async function readHeldBatch(
  ref: HeldBatchReference,
  signal?: AbortSignal,
  onPage?: (partial: HeldBatch) => void
): Promise<HeldBatch> {
  let whole: HeldBatch | null = null;
  let after = -1;
  for (;;) {
    const params = new URLSearchParams({ batch_key: ref.batchKey, after_document: String(after) });
    const page = await reviewRequest<HeldBatch>(
      `/runs/${encodeURIComponent(ref.workflowId)}/held-batch?${params}`,
      "GET",
      undefined,
      signal
    );
    if (
      !page ||
      page.workflow_id !== ref.workflowId ||
      page.package_id !== ref.packageId ||
      page.file_key !== ref.fileKey ||
      page.batch_key !== ref.batchKey ||
      !page.occurrence_id ||
      !page.version_id ||
      !page.generation_id ||
      !Array.isArray(page.documents) ||
      (whole &&
        (page.occurrence_id !== whole.occurrence_id ||
          page.version_id !== whole.version_id ||
          page.generation_id !== whole.generation_id ||
          page.decision?.decision_id !== whole.decision?.decision_id ||
          page.run?.revision !== whole.run?.revision))
    ) {
      throw new ReviewError(409, { detail: "The held batch does not match this package file and run." });
    }
    const prior: HeldBatch | null = whole;
    const joined: HeldBatch = prior
      ? {
          ...prior,
          documents: [...prior.documents, ...page.documents],
          candidates_read: prior.candidates_read + page.candidates_read,
          generated_count: prior.generated_count + page.generated_count,
          role_unproven_count: prior.role_unproven_count + page.role_unproven_count,
          next_after_document: page.next_after_document,
        }
      : page;
    whole = joined;
    if (page.next_after_document === null) return joined;
    onPage?.(joined); // show the rows read so far; Approve waits for the whole batch
    if (!Number.isInteger(page.next_after_document) || page.next_after_document <= after) {
      throw new ReviewError(502, { detail: "The held batch page cursor did not advance." });
    }
    after = page.next_after_document;
  }
}

/** Submit the owner's explicit P3 choices for one held batch revision. */
export function sendCandidateDecision(workflowId: string, body: CandidateDecisionBody): Promise<DecisionView> {
  return reviewRequest(`/runs/${encodeURIComponent(workflowId)}/candidate-decision`, "POST", body);
}
