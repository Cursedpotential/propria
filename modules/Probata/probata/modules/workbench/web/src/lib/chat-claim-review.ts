import { apiFetch } from "./api-client";
import type { ChatHit, ChatNeighbor } from "./ai-chat-passages";

export type ClaimCitation = ChatHit["citation"];
export interface ChatClaimCandidate {
  id: string;
  package_id: string;
  extraction_run_id: string;
  status: "pending" | "accepted" | "edited" | "deferred" | "rejected";
  statement: string;
  exact_text: string;
  citation: ClaimCitation;
  published_target?: string | null;
}
export interface ClaimDetail extends ChatClaimCandidate {
  neighbors: ChatNeighbor[];
}
interface ClaimRun {
  extraction_run_id: string;
  state: string;
  candidates?: number | null;
  error?: string | null;
}
export type ClaimAction = "accept" | "edit" | "defer" | "reject";
type DecisionReceipt = Pick<ChatClaimCandidate, "status" | "published_target">;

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
  start: (citation: ClaimCitation) => post<ClaimRun>("/v1/extraction/runs", { citation }),
  run: (id: string, signal: AbortSignal) =>
    apiFetch<ClaimRun>(`/v1/extraction/runs/${encodeURIComponent(id)}`, { signal }),
  queue: (signal: AbortSignal) => apiFetch<{ items: ChatClaimCandidate[] }>("/v1/review/queue", { signal }),
  detail: (id: string, signal: AbortSignal) =>
    apiFetch<ClaimDetail>(`/v1/review/candidates/${encodeURIComponent(id)}`, { signal }),
  decide: (id: string, action: ClaimAction, requestKey: string, edited?: string) =>
    post<DecisionReceipt>(`/v1/review/candidates/${encodeURIComponent(id)}/decision`, {
      action,
      request_key: requestKey,
      ...(edited === undefined ? {} : { edited }),
    }),
};
