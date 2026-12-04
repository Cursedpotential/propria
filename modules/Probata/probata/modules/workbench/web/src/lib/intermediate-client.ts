/** Existing-cell context projections and exact saved work publications from the Platform API. */
import type { ContextSelection } from "./context-reader-client";

export interface RetainedConversation {
  conversation_id: string;
  title: string | null;
  first_ordinal: number;
  last_ordinal: number;
  first_message_ordinal: number | null;
  message_count: number;
  text_count: number;
  roles: Record<string, number>;
  selection: ContextSelection;
}
export interface RetainedGeneration {
  selection: ContextSelection;
  source_kind: string;
  source_ref: string;
  provider_version_id: string;
  record_count: number;
  message_count: number;
  structural_count: number;
  conversation_count: number;
  roles: Record<string, number>;
  conversations: RetainedConversation[];
  verified: boolean;
  native_message_times: { start: string | null; end: string | null; basis: string };
  chunking: string;
  analysis: string;
}
export interface RetainedWork {
  item_id: string;
  revision_id: string;
  title: string;
  preview: string;
  characters: number;
  content_sha256: string;
  source: { selection: ContextSelection; ordinal: number | null; conversation_id: string; source_role: string };
}
export interface ContextPublication {
  publication_id: string;
  digest: string;
  package_refs: string[];
  membership_revision: number;
  counts: Record<string, number>;
  works: RetainedWork[];
  works_truncated: boolean;
  phase: string;
  coverage: string;
}
export interface ContainerContextOverview {
  contract: "container-context-overview/v1";
  container_id: string;
  membership_revision: number;
  packages: Array<{ package_id: string; state: string; generations: RetainedGeneration[] }>;
  publications: { items: ContextPublication[]; truncated: boolean };
  phase: "context";
  evidence_promoted: false;
}

/** Read one authorized projection; a missing connection remains an explicit point-of-use error. */
export async function readContainerContext(
  containerId: string,
  signal?: AbortSignal
): Promise<ContainerContextOverview> {
  const response = await fetch(`/api/intermediate/containers/${encodeURIComponent(containerId)}/overview`, {
    credentials: "same-origin",
    signal,
  });
  const data = await response.json();
  if (!response.ok)
    throw new Error(typeof data.detail === "string" ? data.detail : `Context read failed (${response.status})`);
  if (data.contract !== "container-context-overview/v1" || data.container_id !== containerId)
    throw new Error("Context response does not match the selected cell");
  return data;
}

/** Navigate to the existing canonical reader with exact source, generation and message pins. */
export function retainedReaderHref(
  params: URLSearchParams,
  selection: ContextSelection,
  ordinal?: number | null,
  conversationId?: string,
  startOrdinal?: number
): string {
  const next = new URLSearchParams(params);
  for (const key of [...next.keys()]) if (key.startsWith("native_")) next.delete(key);
  for (const key of [
    "unit",
    "package",
    "preview_handle",
    "resource",
    "source_selection",
    "source_mode",
    "catalog",
    "studio_view",
    "studio_container",
    "studio_root",
    "studio_path",
  ])
    next.delete(key);
  next.set("view", "context");
  next.set("context_unit", selection.unit_id);
  next.set("occurrence", selection.occurrence_id);
  next.set("version", selection.version_id);
  next.set("generation", selection.generation_id || "");
  if (ordinal !== undefined && ordinal !== null) next.set("record", String(ordinal));
  else next.delete("record");
  if (conversationId) next.set("conversation", conversationId);
  else next.delete("conversation");
  if (startOrdinal !== undefined) next.set("context_start", String(startOrdinal));
  else next.delete("context_start");
  return `/workspace?${next}`;
}

/** Open a complete immutable work revision without losing its publication or original-message link. */
export function retainedWorkTextUrl(containerId: string, publicationId: string, work: RetainedWork): string {
  return `/api/intermediate/containers/${encodeURIComponent(containerId)}/publications/${encodeURIComponent(publicationId)}/works/${encodeURIComponent(work.item_id)}/${encodeURIComponent(work.revision_id)}/text`;
}

/** Recover exact source-created drafts through server re-resolution, then refresh current card data. */
export async function recoverConversationWorks(
  containerId: string,
  membershipRevision: number,
  conversation: RetainedConversation
): Promise<void> {
  const { unit_id, occurrence_id, version_id, generation_id } = conversation.selection;
  const base = `/api/intermediate/containers/${encodeURIComponent(containerId)}/packages/${encodeURIComponent(unit_id)}`;
  let after = -1;
  for (let windows = 0; windows < 100; windows++) {
    const body = {
      membership_revision: membershipRevision,
      loaded: {
        occurrence_id,
        version_id,
        generation_id,
        conversation_id: conversation.conversation_id,
        after_ordinal: after,
        max_turns: 128,
      },
    };
    const post = async (path: string, value: unknown) => {
      const response = await fetch(base + path, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(value),
      });
      const result = await response.json();
      if (!response.ok)
        throw new Error(
          typeof result.detail === "string" ? result.detail : `Created-work extraction failed (${response.status})`
        );
      return result;
    };
    const prepared = await post("/preview", body);
    await post("/publish", { ...body, preparation_digest: prepared.preparation_digest });
    const cursor = prepared.coverage.next_after_ordinal;
    if (cursor === null) return;
    if (!Number.isInteger(cursor) || cursor <= after)
      throw new Error("Created-work extraction did not advance its retained source cursor");
    after = cursor;
  }
  throw new Error("Conversation exceeds this bounded extraction; retained context remains readable");
}
