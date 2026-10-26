import { ApiError } from "@/lib/api-client";
import type { AiMasterSource, MasterSourceResult } from "@/lib/ai-master-search";
import type { VectorValue } from "@/donors/weavit-ui/vector-view";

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

export interface AiTopicInspection {
  collection: string;
  object_id: string;
  properties: Record<string, unknown>;
  vectors: Record<string, VectorValue>;
  item: AiTopicHit;
  origin: "ai";
  promotion_policy: "forbidden";
}
export interface AiTopicNeighbors {
  collection: string;
  object_id: string;
  vector_name: string;
  items: Array<AiTopicHit & { distance: number }>;
}

export interface AiVectorMap {
  contract: "ai-vector-map/v1";
  collection: string;
  anchor_id: string;
  vector_name: string;
  projection: { method: string; input_dimensions: number; point_count: number; explained_variance: number[] };
  points: Array<{ object_id: string; x: number; y: number; item: AiTopicHit & { distance?: number } }>;
}

/** Read a bounded PCA map from existing stored vectors and exact anchor bindings.
 * Inputs: UUID, vector name, expected version/digest and abort signal. Output:
 * source-linked points. Effects: same-origin GET only; never calls a provider.
 * Use for neighborhood geometry; numeric inspection remains a separate action.
 */
export async function inspectAiMap(objectId: string, vectorName: string, sourceVersion: string | null,
  digest: string | null, signal?: AbortSignal): Promise<AiVectorMap> {
  const params = new URLSearchParams({ vector_name: vectorName });
  if (sourceVersion) params.set("source_version_id", sourceVersion);
  if (digest) params.set("index_conversation_digest", digest);
  const response = await fetch(`${API_BASE}/api/imported/ai-topics/${encodeURIComponent(objectId)}/map?${params}`, { signal });
  if (!response.ok) throw new ApiError("The embedding map is unavailable or its source changed. Retry the map.", response.status);
  return response.json() as Promise<AiVectorMap>;
}

/** Bind explicit inspector reads to the currently displayed index/source version.
 * Inputs: hit and optional vector space. Output: encoded query. Effects: none.
 * An old index digest stays an index binding and never becomes a master identity.
 */
function inspectionParams(hit: AiTopicHit, vectorName?: string): URLSearchParams {
  const params = new URLSearchParams();
  if (hit.source_version_id) params.set("source_version_id", hit.source_version_id);
  if (hit.locator?.index_conversation_digest) params.set("index_conversation_digest", hit.locator.index_conversation_digest);
  if (vectorName) params.set("vector_name", vectorName);
  return params;
}

/** Read properties/numeric vectors after an explicit Inspect action.
 * Inputs: bound hit and abort signal. Output: scoped inspection. Effects: one
 * same-origin GET only. No provider call, vector creation or canonical mutation.
 */
export async function inspectAiTopic(hit: AiTopicHit, signal?: AbortSignal): Promise<AiTopicInspection> {
  const response = await fetch(`${API_BASE}/api/imported/ai-topics/${encodeURIComponent(hit.object_id)}/inspect?${inspectionParams(hit)}`, { signal });
  if (!response.ok) throw new ApiError("AI object inspection is unavailable or changed. Retry the search.", response.status);
  return response.json() as Promise<AiTopicInspection>;
}

/** Read neighbors in an actual returned vector space without embedding a query.
 * Inputs: exact hit/name and signal. Output: scoped hits and literal distances.
 * Effects: same-origin read only. Similarity never merges sources or establishes
 * equivalent conversations; each neighbor keeps its own identity and locator.
 */
export async function inspectAiNeighbors(hit: AiTopicHit, vectorName: string, signal?: AbortSignal): Promise<AiTopicNeighbors> {
  const response = await fetch(`${API_BASE}/api/imported/ai-topics/${encodeURIComponent(hit.object_id)}/neighbors?${inspectionParams(hit, vectorName)}`, { signal });
  if (!response.ok) throw new ApiError("AI vector neighbors are unavailable. Retry the neighborhood query.", response.status);
  return response.json() as Promise<AiTopicNeighbors>;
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
