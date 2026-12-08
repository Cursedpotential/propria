import { apiFetch } from "./api-client";
import { chatApiPath } from "./ai-chat-reader";
import type { operations } from "./generated/platform-api";

type IndexStatus = operations["getAiChatIndexStatus"]["responses"][200]["content"]["application/json"];
type SearchResult = operations["searchAiChatPassages"]["responses"][200]["content"]["application/json"];
type SearchBody = operations["searchAiChatPassages"]["requestBody"]["content"]["application/json"];
type OpenBody = operations["openAiChatPassage"]["requestBody"]["content"]["application/json"];
type Passage = operations["openAiChatPassage"]["responses"][200]["content"]["application/json"];
type Conversation = operations["openAiChatPassageConversation"]["responses"][200]["content"]["application/json"];
type Relations = operations["getAiChatPassageRelations"]["responses"][200]["content"]["application/json"];
type Question = operations["askAiChatHistory"]["requestBody"]["content"]["application/json"];
type Answer = operations["askAiChatHistory"]["responses"][200]["content"]["application/json"];
export type ChatNeighbor = Passage["neighbors"][number];

export type ChatHit = SearchResult["hits"][number];
export type KnowledgeScope = NonNullable<SearchBody["scope"]>;
export type Coverage = SearchResult["coverage"];

function post<T>(url: string, body: SearchBody | OpenBody | Question, signal?: AbortSignal) {
  return apiFetch<T>(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export const aiChatPassages = {
  status(packageId: string, signal: AbortSignal) {
    return apiFetch<IndexStatus>(`${chatApiPath(packageId)}/index-status`, { signal });
  },
  search(packageId: string, body: SearchBody, signal: AbortSignal) {
    return post<SearchResult>(`${chatApiPath(packageId)}/passages/search`, body, signal);
  },
  open(packageId: string, body: OpenBody, signal: AbortSignal) {
    return post<Passage>(`${chatApiPath(packageId)}/passages/open`, body, signal);
  },
  conversation(packageId: string, body: OpenBody, signal: AbortSignal) {
    return post<Conversation>(`${chatApiPath(packageId)}/passages/conversation`, body, signal);
  },
  relations(packageId: string, body: OpenBody, signal: AbortSignal) {
    return post<Relations>(`${chatApiPath(packageId)}/passages/relations`, body, signal);
  },
  ask(packageId: string, body: Question) {
    return post<Answer>(`${chatApiPath(packageId)}/agent`, body);
  },
};
