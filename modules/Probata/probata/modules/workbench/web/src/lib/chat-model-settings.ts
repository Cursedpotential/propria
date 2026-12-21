import { apiFetch } from "./api-client";
import type { ClaimCitation } from "./chat-claim-review";

const path = "/v1/chat-model-settings";
export const chatModelSettingsKey = ["chat-model-settings"] as const;
export const chatModelProviders = { litellm: "LiteLLM", direct: "Direct" } as const;
export type ChatModelProvider = keyof typeof chatModelProviders;
export type ChatModelChoice = { provider: ChatModelProvider; model: string };
export type ChatModelSettings = {
  revision: number;
  tasks: Record<string, ChatModelChoice>;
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
  save: ({ revision, tasks }: ChatModelSettings) => write<unknown>(path, "PUT", { revision, tasks }),
  catalog: (provider: ChatModelProvider, signal: AbortSignal) =>
    apiFetch<{ models: string[] }>(`${path}/catalog?${new URLSearchParams({ provider })}`, { signal }),
  test: (choice: ChatModelChoice, citation?: ClaimCitation) =>
    write<{ ok: boolean; detail: string }>(`${path}/test`, "POST", { ...choice, ...(citation && { citation }) }),
};
