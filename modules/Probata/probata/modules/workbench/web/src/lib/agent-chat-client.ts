import type { UIMessage } from "@tanstack/ai-react";

/** Exact workspace locators forwarded with each chat turn; this object never contains source bytes. */
export interface AgentChatContext {
  path?: string;
  href?: string;
  container_id?: string | null;
  package_id?: string | null;
  source_ref?: string | null;
  version_id?: string | null;
  record_id?: string | null;
  [locator: string]: unknown;
}

/** A persisted session's server-supplied history summary. */
export interface AgentChatSession {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  model: string;
}

/** Actual key-visible proxy alias; absent capabilities remain unknown. */
export interface AgentChatModel {
  id: string;
  name: string;
  provider?: string;
  mode?: string;
  supports_tools: boolean | null;
}

export interface AgentChatModels {
  default_model: string;
  models: AgentChatModel[];
}

/** Saved TanStack messages used to resume one session. */
export interface AgentChatSessionDetail extends AgentChatSession {
  messages: UIMessage[];
  status: string;
  error: string | null;
  revision: number;
}

const API_BASE = import.meta.env.VITE_API_URL || "";
export const AGENT_CHAT_STREAM_URL = `${API_BASE}/api/agent-chat/stream`;
export const agentChatKeys = {
  sessions: ["agent-chat", "sessions"] as const,
  session: (id: string) => ["agent-chat", "session", id] as const,
  config: ["agent-chat", "config"] as const,
  models: ["agent-chat", "models"] as const,
};

/** Fetch JSON from the chat API, retaining concrete server errors for the operator. */
async function chatRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}/api/agent-chat${path}`, init);
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : body;
    const message = typeof detail === "string" ? detail : detail ? JSON.stringify(detail) : response.statusText;
    throw new Error(`Agent Chat (${response.status}): ${message || "Request failed"}`);
  }
  if (body === null) throw new Error("Agent Chat returned an empty or invalid JSON response.");
  return body as T;
}

/** Read saved session summaries; no session or source data is modified. */
export async function readAgentChatSessions(): Promise<AgentChatSession[]> {
  return (await chatRequest<{ sessions: AgentChatSession[] }>("/sessions")).sessions;
}

/** Read a saved transcript by its stable session ID without changing it. */
export function readAgentChatSession(id: string): Promise<AgentChatSessionDetail> {
  return chatRequest(`/sessions/${encodeURIComponent(id)}`);
}

/** Create one persisted chat with selected locators; called only by an explicit New chat action. */
export function createAgentChatSession(context: AgentChatContext, model?: string): Promise<AgentChatSessionDetail> {
  return chatRequest("/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ context, ...(model ? { model } : {}) }),
  });
}

/** Read the server's configured model label without making a model call. */
export function readAgentChatConfig(): Promise<{ model: string }> {
  return chatRequest("/config");
}

/** Discover real proxy aliases for the picker, never a hardcoded provider catalog. */
export function readAgentChatModels(): Promise<AgentChatModels> {
  return chatRequest("/models");
}

/** Save this owner's selected model on an idle session without replacing its history. */
export function setAgentChatModel(id: string, model: string): Promise<AgentChatSessionDetail> {
  return chatRequest(`/sessions/${encodeURIComponent(id)}/model`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model }),
  });
}
