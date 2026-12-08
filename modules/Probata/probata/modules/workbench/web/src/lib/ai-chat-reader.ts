import { apiFetch } from "./api-client";
import type { components } from "./generated/platform-api";

export type ChatSource = components["schemas"]["ChatSource"];
export type Conversation = components["schemas"]["Conversation"];
type ConversationPage = components["schemas"]["ConversationPage"];
type TurnPage = components["schemas"]["TurnPage"];
export function chatApiPath(packageId: string) {
  return `/v1/ai-chats/${encodeURIComponent(packageId)}`;
}

export const aiChatReader = {
  conversations(packageId: string, cursor: string, limit: number, signal: AbortSignal) {
    const page = new URLSearchParams({ cursor, limit: String(limit) });
    return apiFetch<ConversationPage>(`${chatApiPath(packageId)}/conversations?${page}`, { signal });
  },
  turns(packageId: string, conversationId: string, cursor: string, signal: AbortSignal) {
    const page = new URLSearchParams({ cursor, limit: "20" });
    return apiFetch<TurnPage>(
      `${chatApiPath(packageId)}/conversations/${encodeURIComponent(conversationId)}/turns?${page}`,
      {
        signal,
      }
    );
  },
};

export function chatReaderHref(packageId: string, params = new URLSearchParams()) {
  const query = new URLSearchParams(params);
  query.set("chat_package", packageId);
  return `/read?${query}`;
}
