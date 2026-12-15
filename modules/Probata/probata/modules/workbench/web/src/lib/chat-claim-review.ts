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

export const chatClaimApi = {
  start: (citation: ClaimCitation) => post<Schema["ExtractionRun"]>("/v1/extraction/runs", { citation }),
  run: (id: string, signal: AbortSignal) =>
    apiFetch<Schema["ExtractionRun"]>(`/v1/extraction/runs/${encodeURIComponent(id)}`, { signal }),
  queue: (signal: AbortSignal) => apiFetch<Schema["CandidatePage"]>("/v1/review/queue", { signal }),
  detail: (id: string, signal: AbortSignal) =>
    apiFetch<Schema["CandidateDetail"]>(`/v1/review/candidates/${encodeURIComponent(id)}`, { signal }),
  decide: (id: string, action: ClaimAction, requestKey: string, edited?: string) =>
    post<Schema["DecisionReceipt"]>(`/v1/review/candidates/${encodeURIComponent(id)}/decision`, {
      action,
      request_key: requestKey,
      ...(edited === undefined ? {} : { edited }),
    }),
};
