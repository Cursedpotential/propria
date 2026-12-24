import { apiFetch } from "./api-client";
import { humanPreviewStageBody, humanPreviewStartBody } from "./human-message-preview-model";

export type HumanPreviewReading = {
  preview_id: string;
  candidate_type: "assertion" | "event_candidate";
  statement: string;
  form: string;
  knowledge_basis: string;
  uncertainty: string;
  classification_check?: string | null;
  attribution_check?: string | null;
  anchor: {
    source_id: string;
    raw_id: string;
    source_version: string;
    revision: string;
    cp_start: number;
    cp_end: number;
    said_at: string;
  };
};

export type HumanPreviewRun = {
  run_id: string;
  state: string;
  preview?: { candidates: HumanPreviewReading[]; issues: string[]; model_calls: number } | null;
};

const route = "/v1/review/human-message-previews";
function post<T>(path: string, payload: object) {
  return apiFetch<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export const humanMessagePreviewApi = {
  start(ids: string[], matterId: string, approved: boolean) {
    return post<HumanPreviewRun>(route, humanPreviewStartBody(ids, matterId, approved));
  },
  read(id: string, signal?: AbortSignal) {
    return apiFetch<HumanPreviewRun>(`${route}/${encodeURIComponent(id)}`, { signal });
  },
  stage(id: string, selected: string[], available: string[], approved: boolean) {
    return post<{ candidate_ids: string[]; status: "pending" }>(
      `${route}/${encodeURIComponent(id)}/stage`,
      humanPreviewStageBody(selected, available, approved)
    );
  },
};
