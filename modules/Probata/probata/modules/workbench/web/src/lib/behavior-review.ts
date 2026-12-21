import { apiFetch } from "./api-client";

type SpecialistHead = {
  model: string;
  revision: string;
  calibrated: boolean;
  scores: Record<string, number> | null;
  regression: number | null;
  abstain: string | null;
  error: string | null;
};

export type SpecialistReview = {
  receipt: {
    run_id: string;
    observation_revision: number;
    reviewed_description: string;
    completed_at: string;
    turns: Array<{
      source_id: string;
      source_version: string;
      revision: string;
      cp_start: number;
      cp_end: number;
      lexical_hints: string[];
      models: Record<string, SpecialistHead>;
    }>;
    gates: Array<{ candidate_type: string; anchored: boolean; reason: string }>;
  } | null;
};

function specialistPath(id: string) {
  return "/v1/analysis/behavior/stretch-reviews/" + encodeURIComponent(id);
}

export const specialistReviewApi = {
  read: (id: string, signal: AbortSignal) =>
    apiFetch<SpecialistReview>(specialistPath(id), { signal }),
  run: (id: string) =>
    apiFetch<SpecialistReview>(specialistPath(id), { method: "POST" }),
};
