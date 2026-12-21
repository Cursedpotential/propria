import { apiFetch } from "./api-client";
import type { components } from "./generated/platform-api";

type Schema = components["schemas"];
export type ClaimCitation = Schema["PassageCitation"];
export type ClaimAction = Schema["DecisionInput"]["action"];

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

type MessageStretchCandidate = Pick<Schema["ChatCandidate"],
  "id" | "extraction_run_id" | "status" | "statement" | "exact_text" | "published_target"> & {
  candidate_type: "behavior_observation";
};

type MessageStretchDetail = MessageStretchCandidate & {
  selected_id: string;
  turns: Array<Pick<SourceMessage, "source_id" | "raw_id" | "revision" | "date" | "direction" | "speaker" | "body"> & {
    source_version: string;
    cp_start: number;
    cp_end: number;
  }>;
  analysis: { polarity: string; tone: string; conversation_type: string; outcome: string };
  segmentation_model: string;
  decision_model: string;
  input_cutoff: string;
  published_revision: number | null;
};

const assessmentPath = (id: string) => `/v1/review/candidates/${encodeURIComponent(id)}/assessment`;

export const chatClaimApi = {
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
  start: (citation: ClaimCitation) => post<Schema["ExtractionRun"]>("/v1/extraction/runs", { citation }),
  run: (id: string, signal: AbortSignal) =>
    apiFetch<Schema["ExtractionRun"]>(`/v1/extraction/runs/${encodeURIComponent(id)}`, { signal }),
  queue: (signal: AbortSignal) => apiFetch<{ items: Array<Schema["ChatCandidate"] | MessageStretchCandidate> }>(
    "/v1/review/queue", { signal },
  ),
  detail: (id: string, signal: AbortSignal) =>
    apiFetch<Schema["CandidateDetail"] | MessageStretchDetail>(`/v1/review/candidates/${encodeURIComponent(id)}`, { signal }),
  decide: (id: string, action: ClaimAction, requestKey: string, edited?: string) =>
    post<Schema["DecisionReceipt"]>(`/v1/review/candidates/${encodeURIComponent(id)}/decision`, {
      action,
      request_key: requestKey,
      ...(edited === undefined ? {} : { edited }),
    }),
};
