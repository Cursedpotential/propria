import { ApiError } from "@/lib/api-client";
import type { AiMasterSource, MasterSourceResult } from "@/lib/ai-master-search";

const API_BASE = import.meta.env.VITE_API_URL || "";

/** An index-native source range, never a fabricated master-turn identity. */
export interface AiTopicSource {
  contract: "ai-topic-source/v1";
  source_version_id: string;
  source_uri: string;
  source_sha256: string | null;
  conversation_id: string;
  index_conversation_digest: string;
  first_turn: number;
  last_turn: number;
  precision: "indexed_turn_range";
  master_generation: null;
  branch_id: null;
  exact_match_turn: null;
  origin: "ai";
  promotion_policy: "forbidden";
}

/** U04 accepts this callback and resolves the exact version before opening a range.
 * Input: immutable index locator. Output: resolved promise or visible failure.
 * Effects belong to the host reader; search never assumes a successful opening.
 */
export type OpenAiTopicSource = (source: AiTopicSource | AiMasterSource) => Promise<void | MasterSourceResult>;

export interface AiTopicHit {
  object_id: string;
  title: string;
  body: string;
  service: string | null;
  topics: string[];
  score: number;
  source_version_id: string | null;
  source_uri: string | null;
  locator: AiTopicSource | null;
  /** Populated only by the master mapping adapter; legacy ranges remain legacy. */
  master_locator?: AiMasterSource | null;
  /** Distinct phrase occurrences in a single topic, never separate per-turn hits. */
  master_matches?: AiMasterSource[];
  open_unavailable_reason: string | null;
}

export interface AiTopicPage {
  query: string;
  corpus: "ai_topics";
  mode: "keyword";
  collection: string;
  items: AiTopicHit[];
  next_cursor: string | null;
  window_limit_reached: boolean;
  note: string;
}

/** Read the existing AI topic index with abortable, query-bound pagination.
 * Inputs: keyword/filter/cursor and abort signal. Output: one inspection page.
 * Effects: authenticated same-origin GET only. Use importedApi.search for human
 * messages. Neither API starts extraction, indexing or evidence admission.
 */
export async function searchAiTopics(query: string, service: string, sourceVersion: string,
  cursor: string | null, signal?: AbortSignal): Promise<AiTopicPage> {
  const params = new URLSearchParams({ q: query, limit: "20" });
  if (service) params.set("service", service);
  if (sourceVersion) params.set("source_version_id", sourceVersion);
  if (cursor) params.set("cursor", cursor);
  const response = await fetch(`${API_BASE}/api/imported/ai-topics/search?${params}`, { signal });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(typeof body.detail === "string" ? body.detail : "AI topic search is unavailable.", response.status);
  }
  return response.json() as Promise<AiTopicPage>;
}
