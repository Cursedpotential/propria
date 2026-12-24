import { apiFetch } from "./api-client";
import type { components } from "./generated/platform-api";
import type { ChatModelSettings } from "./chat-model-settings";

type Schema = components["schemas"];
export type ClaimCitation = Schema["PassageCitation"];
export type ClaimAction = Schema["DecisionInput"]["action"];

export type AccountComparisonDraft = {
  revision: number;
  reported_time: string;
  event_time: string;
  findings: Array<{
    question: string;
    result: "supported_with_limits" | "challenged" | "unresolved";
    explanation: string;
  }>;
  unresolved: string[];
  coverage: string[];
  original_unavailable?: string | null;
  original: {
    title: string;
    kind: "sms" | "record";
    relevance: "comment" | "date_anchor";
    source_version: string;
    locator: string;
    context: Array<{ label: string; text: string; selected: boolean; date?: string | null }>;
    href?: string | null;
  } | null;
  account: {
    state: "verified" | "unavailable";
    source_version: string;
    statement_time?: string | null;
    exact_text: string;
    window?: string | null;
  };
};

export const chatClaimQueueKey = ["chat-claim-review-queue"] as const;

export function chatClaimReviewHref(id: string) {
  return `/workspace?${new URLSearchParams({ view: "claims", chat_review: id, tl_kind: "claim", tl_axis: "said" })}`;
}

function post<T>(path: string, body: object) {
  return apiFetch<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export type Assessment = Schema["ClaimAssessment"];
export type SourceMessage = Schema["ContextMessage"];

type MessageStretchCandidate = Pick<
  Schema["ChatCandidate"],
  "id" | "extraction_run_id" | "status" | "statement" | "exact_text" | "published_target"
> & {
  source_kind: "human_messaging";
  candidate_type: "behavior_observation" | "assertion" | "event_candidate";
};

type MessageStretchDetail = MessageStretchCandidate & {
  selected_id: string;
  turns: Array<
    Pick<SourceMessage, "source_id" | "raw_id" | "revision" | "date" | "direction" | "speaker" | "body"> & {
      source_version: string;
      cp_start: number;
      cp_end: number;
    }
  >;
  analysis?: { polarity: string; tone: string; conversation_type: string; outcome: string } | null;
  typed_preview?: {
    form: string;
    knowledge_basis: string;
    uncertainty: string;
    classification_check?: string | null;
    attribution_check?: string | null;
    times: Array<{ clock: string; source: { exact_text: string }; precision: string }>;
    qualifiers: Array<{ exact_text: string }>;
  } | null;
  segmentation_model: string;
  decision_model: string;
  input_cutoff: string;
  published_revision: number | null;
};

const assessmentPath = (id: string) => `/v1/review/candidates/${encodeURIComponent(id)}/assessment`;

type ExtractionRun = Omit<Schema["ExtractionRun"], "model_calls"> & {
  model_calls: number;
  baseline_run_id?: string | null;
  mode_id?: string | null;
  settings_revision?: number | null;
  passes?: Array<{
    id: string;
    kind: string;
    task: string;
    model: string;
    provider: string;
    calls: number;
    outputs: number;
    issues: string[];
    recovered?: number;
    invalid_references?: number;
    malformed?: number;
    repaired_batches?: number;
    repairs?: number;
    skipped?: number;
    resolution?: string;
    prompt_ref?: string | null;
    prompt_hash?: string | null;
    windows?: Array<{
      targets: number[][];
      triggers: string[];
      gaps: number[][];
      accepted: number;
    }>;
  }>;
  omissions?: string[];
  additions?: number;
  first_candidate_id?: string | null;
};

export type SemanticSourceRef = [number, number, number] | ["neighbor", number, number, number];

type SemanticReading = {
  occurrence_year?: number | null;
  pass_number?: number;
  pass_id?: string;
  model?: string;
  classification_check?: string | null;
  attribution_check?: string | null;
  checks?: Array<{ pass_id: string; kind: string; model: string; status: string }>;
  times?: Array<{
    source: SemanticSourceRef;
    text?: string;
    clock: string;
    relationship: string;
    precision: string;
    uncertainty?: string | null;
    relative_to?: SemanticSourceRef | null;
  }>;
  qualifiers?: SemanticSourceRef[];
  unit?: [number, number, number, string];
} & Partial<
  Record<
    "speaker" | "subject" | "recipient" | "reporter" | "knowledge_basis" | "uncertainty" | "reason" | "form",
    string | SemanticSourceRef | null
  >
>;

type ChatCandidateDetail = Schema["CandidateDetail"] & {
  semantic?: SemanticReading[];
  sentiment?: Array<{
    pass_id: string;
    model: string;
    label: string;
    intensity: string;
    target?: string | null;
    cue: string;
    start: number;
    end: number;
    turn_id: string;
  }>;
  model_settings?: ChatModelSettings | null;
};

export type ConversationCoverageTurn = {
  turn: number;
  role: string;
  text: string;
  candidates: Array<{
    id: string;
    reading: string;
    pass_number: number;
    start: number;
    end: number;
    status: string;
  }>;
};

export type ConversationExtraction = {
  extraction_run_id: string;
  state: "running" | "completed" | "failed";
  windows: number;
  completed: number;
  failed: number;
  candidates: number;
  model_calls: number;
  error?: string | null;
};

export const conversationExtractionKey = (id: string | undefined) => ["chat-conversation-extraction", id] as const;

const conversationExtractionPath = "/v1/extraction/conversations";

export const conversationExtractionApi = {
  start: (citation: ClaimCitation, modeId?: string) =>
    post<ConversationExtraction>(conversationExtractionPath, { citation, ...(modeId && { mode_id: modeId }) }),
  run: (id: string, signal: AbortSignal) =>
    apiFetch<ConversationExtraction>(`${conversationExtractionPath}/${encodeURIComponent(id)}`, { signal }),
  candidates: <Candidate>(id: string, offset: number, limit: number, signal: AbortSignal) => {
    const query = new URLSearchParams({ offset: String(offset), limit: String(limit) });
    return apiFetch<{ items: Candidate[]; next_offset?: number | null }>(
      `${conversationExtractionPath}/${encodeURIComponent(id)}/candidates?${query}`,
      { signal }
    );
  },
};

export const chatClaimApi = {
  comparisonDraft: (id: string, signal: AbortSignal) =>
    apiFetch<{ draft: AccountComparisonDraft | null }>(
      `/v1/review/candidates/${encodeURIComponent(id)}/comparison-draft`,
      { signal }
    ),
  assessment: (id: string, signal: AbortSignal) => apiFetch<Assessment>(assessmentPath(id), { signal }),
  assess: (id: string) => post<Assessment>(assessmentPath(id), {}),
  context: (candidateId: string, source: SourceMessage, signal: AbortSignal) => {
    const query = new URLSearchParams({
      source_id: source.source_id,
      revision: source.revision,
    });
    return apiFetch<{
      selected_id: string;
      items: Array<{
        id: string;
        date: string;
        body: string | null;
        sender?: string | null;
        direction?: string | null;
        source_version?: string | null;
      }>;
    }>(`${assessmentPath(candidateId)}/message-context?${query}`, { signal });
  },
  start: (citation: ClaimCitation, semantic: boolean, fresh = false, baselineRunId?: string) =>
    post<ExtractionRun>("/v1/extraction/runs", {
      citation,
      ...(semantic && { semantic }),
      ...(semantic && fresh && { fresh, ...(baselineRunId && { baseline_run_id: baselineRunId }) }),
    }),
  run: (id: string, signal: AbortSignal) =>
    apiFetch<ExtractionRun>(`/v1/extraction/runs/${encodeURIComponent(id)}`, { signal }),
  coverage: (id: string, signal: AbortSignal) =>
    apiFetch<{ turns: ConversationCoverageTurn[] }>(
      `/v1/review/candidates/${encodeURIComponent(id)}/conversation-coverage`,
      { signal }
    ),
  queue: (signal: AbortSignal) =>
    apiFetch<{ items: Array<Schema["ChatCandidate"] | MessageStretchCandidate> }>("/v1/review/queue", { signal }),
  detail: (id: string, signal: AbortSignal) =>
    apiFetch<ChatCandidateDetail | MessageStretchDetail>(`/v1/review/candidates/${encodeURIComponent(id)}`, { signal }),
  decide: (id: string, action: ClaimAction, requestKey: string, edited?: string) =>
    post<Schema["DecisionReceipt"]>(`/v1/review/candidates/${encodeURIComponent(id)}/decision`, {
      action,
      request_key: requestKey,
      ...(edited === undefined ? {} : { edited }),
    }),
};
