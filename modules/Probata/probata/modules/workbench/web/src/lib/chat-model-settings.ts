import { apiFetch } from "./api-client";
import type { ClaimCitation } from "./chat-claim-review";

const path = "/v1/chat-model-settings";
export const chatModelSettingsKey = ["chat-model-settings"] as const;
export const chatModelProviders = {
  litellm: "LiteLLM",
  direct: "Direct",
  openrouter_decisions: "OpenRouter Decisions",
  openrouter_chat: "OpenRouter Chat",
} as const;
export type ChatModelProvider = keyof typeof chatModelProviders;
export type ChatModelChoice = { provider: ChatModelProvider; model: string };
export type ChatPassKind = "sentiment" | "extraction" | "classification" | "attribution";
export const chatWindowResolutions = {
  selection: "Whole selection",
  turn: "Turn",
  paragraph: "Paragraph",
  sentence: "Sentence",
  clause: "Clause",
  characters: "Characters",
} as const;
export type ChatWindowResolution = keyof typeof chatWindowResolutions;
export type ChatPassWindow = {
  resolution: ChatWindowResolution;
  target_size: number;
  overlap: number;
  before: number;
  after: number;
  neighbors: number;
  context_chars: number;
  max_batches: number;
};
export const chatPassWindowDefaults: ChatPassWindow = {
  resolution: "selection",
  target_size: 1,
  overlap: 0,
  before: 0,
  after: 0,
  neighbors: 2,
  context_chars: 1100,
  max_batches: 8,
};
export const chatPassConditions = {
  uncovered: "Uncovered source",
  composite: "Composite statement",
  time: "Time expression",
  quantity: "Quantity",
  negation: "Negation",
  question: "Question",
  attribution: "Attribution",
  invalid: "Invalid result",
  disagreement: "Disagreement",
} as const;
export type ChatPassCondition = keyof typeof chatPassConditions;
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
  prompt_ref?: string | null;
  window?: Partial<ChatPassWindow> | null;
  when?: ChatPassCondition[];
  include_prior?: boolean;
  repair_json?: boolean;
};
export type ChatPrompt = {
  ref: string;
  name: string;
  kind: ChatPassKind;
  notes: string;
  system: string;
  prompt: string;
  variables: Record<string, string>;
  runtime_variables: string[];
};
export type ChatPromptCatalog = { prompts: ChatPrompt[]; task_defaults: Record<string, string> };
export type ChatPassMode = { id: string; name: string; passes: ChatPass[] };
export type ChatModelSettings = {
  revision: number;
  tasks: Record<string, ChatModelChoice>;
  modes: ChatPassMode[];
  active_mode: string;
  routes?: Record<string, ChatModelChoice | null>;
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
    apiFetch<{ models: string[]; potentially_paid?: boolean; prices?: Record<string, Record<string, string>>; free_models?: string[] }>(`${path}/catalog?${new URLSearchParams({ provider })}`, {
      signal,
    }),
  prompts: (signal: AbortSignal) => apiFetch<ChatPromptCatalog>(`${path}/prompts`, { signal }),
  test: (choice: ChatModelChoice, citation?: ClaimCitation) =>
    write<{ ok: boolean; detail: string }>(`${path}/test`, "POST", { ...choice, ...(citation && { citation }) }),
};
