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

const assessmentPath = (id: string) => `/v1/review/candidates/${encodeURIComponent(id)}/assessment`;

export const chatClaimApi = {
  assessment: (id: string, signal: AbortSignal) => apiFetch<Assessment>(assessmentPath(id), { signal }),
  assess: (id: string) => post<Assessment>(assessmentPath(id), {}),
  context: (source: SourceMessage, signal: AbortSignal) => {
    const at = Date.parse(source.date);
    const query = new URLSearchParams({
      from: new Date(at - 5 * 60000).toISOString(),
      to: new Date(at + 5 * 60000).toISOString(),
      limit: "200",
    });
    return apiFetch<{
      items: Array<{
        id: string;
        date: string;
        body: string | null;
        sender?: string | null;
        direction?: string | null;
      }>;
      next_offset?: number | null;
    }>(`/v1/sms/tables/message/window?${query}`, { signal });
  },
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
