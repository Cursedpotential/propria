import { apiFetch } from "./api-client";
import type { ClaimCitation } from "./chat-claim-review";

const path = "/v1/chat-model-settings";
export const chatModelSettingsKey = ["chat-model-settings"] as const;
export const chatModelProviders = {
  litellm: "LiteLLM",
  direct: "Direct",
  openrouter_decisions: "OpenRouter Decisions",
} as const;
export type ChatModelProvider = keyof typeof chatModelProviders;
export type ChatModelChoice = { provider: ChatModelProvider; model: string };
export type ChatPassKind = "sentiment" | "extraction" | "classification" | "attribution";
export type ChatPass = {
  id: string;
  kind: ChatPassKind;
  task: string;
  enabled: boolean;
  system: string;
  prompt: string;
  variables: Record<string, string>;
  parameters: Record<string, unknown>;
  timeout_seconds: number;
};
export type ChatPassMode = { id: string; name: string; passes: ChatPass[] };
export type ChatModelSettings = {
  revision: number;
  tasks: Record<string, ChatModelChoice>;
  modes: ChatPassMode[];
  active_mode: string;
  decision_provider?: string | null;
  decision_model?: string | null;
};

function write<T>(url: string, method: "POST" | "PUT", payload: object) {
  return apiFetch<T>(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export const chatModelSettingsApi = {
  read: (signal?: AbortSignal) => apiFetch<ChatModelSettings>(path, { signal }),
  save: ({ revision, tasks, modes, active_mode }: ChatModelSettings) =>
    write<unknown>(path, "PUT", { revision, tasks, modes, active_mode }),
  catalog: (provider: ChatModelProvider, signal: AbortSignal) =>
    apiFetch<{ models: string[]; potentially_paid?: boolean }>(`${path}/catalog?${new URLSearchParams({ provider })}`, {
      signal,
    }),
  test: (choice: ChatModelChoice, citation?: ClaimCitation) =>
    write<{ ok: boolean; detail: string }>(`${path}/test`, "POST", { ...choice, ...(citation && { citation }) }),
};
