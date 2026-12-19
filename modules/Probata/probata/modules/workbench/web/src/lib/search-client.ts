/** Requests for the Search workspace: one lane request per kind, the copies lookup and the open-file reader.
 * Inputs: the typed words, a lane kind, a row cap, hashes or a stored path. Output: rows or a reader URL.
 * Effects: read-only GETs. The two lanes are always separate requests so one failing never hides the other.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7).
 */
import { ApiError, apiFetch, listProfferSources, previewProfferSource, storageRootFor } from "@/lib/api-client";
import type { ProfferSourceObject } from "@/lib/shared/types";
import {
  SEARCH_SCOPES, locatePath,
  type CopiesResponse,
  type LaneKind,
  type QualityView,
  type SearchResponse,
  type SearchScope,
} from "@/lib/search-model";

const API_BASE = import.meta.env.VITE_API_URL || "";

/** One lane: `kind` is "names" or "vectors", never "both"; `quality` is the copy-quality view (default good). */
export function searchLane(
  q: string,
  kind: LaneKind,
  limit: number,
  signal?: AbortSignal,
  quality: QualityView = "good",
  scope?: SearchScope
) {
  const query = new URLSearchParams({ q, kind, limit: String(limit), quality });
  if (scope) query.set("scope", scope);
  return apiFetch<SearchResponse>(`/api/intake/discovery/search?${query}`, { signal }).catch((error: unknown) => {
    if (error instanceof ApiError && error.status === 503 && error.message === "[object Object]") {
      const source = scope && scope !== "file_system" ? `${SEARCH_SCOPES[scope]} search` : "Search";
      throw new ApiError(`${source} is unavailable right now.`, error.status, error.body);
    }
    throw error;
  });
}

/** Every recorded copy of one content, by sha1 (or md5 when there is no sha1). Scrambled, zero-filled and empty copies
 * come back only with `includeBad`. */
export function lookupCopies(
  hash: { sha1?: string | null; md5?: string | null },
  signal?: AbortSignal,
  includeBad = false
) {
  const query = new URLSearchParams();
  if (hash.sha1) query.set("sha1", hash.sha1);
  else if (hash.md5) query.set("md5", hash.md5);
  if (includeBad) query.set("include_bad", "true");
  return apiFetch<CopiesResponse>(`/api/intake/discovery/copies?${query}`, { signal });
}

/** Resolve a stored path to the source reader's stream URL.
 * The reader checks the exact byte length, so `size` must be the recorded size; a missing size is looked up through the
 * file's other recorded copies, and the open is refused in plain words when no size can be found. */
export async function resolveReaderUrl(
  path: string,
  size: number | null,
  hashes: { sha1?: string | null; md5?: string | null },
  download: boolean
): Promise<string> {
  const target = locatePath(path);
  if (!target) throw new ApiError("Source location required", 0);
  const { available_roots } = await listProfferSources({ mode: "LIVE", pageSize: 1 });
  const root = storageRootFor(available_roots, target.ref);
  if (!root) throw new ApiError("No unique storage root for this file", 0);
  let length = size;
  if (length === null && (hashes.sha1 || hashes.md5)) {
    const copies = await lookupCopies(hashes, undefined, true);
    length = copies.items.find((row) => row.size !== null && locatePath(row.path)?.ref === target.ref)?.size ?? null;
  }
  if (length === null) throw new ApiError("File size unavailable", 0);
  const source: ProfferSourceObject = {
    kind: "object",
    key: target.key,
    name: target.key.split("/").at(-1) ?? target.key,
    byte_length: length,
    source_ref: target.ref,
    source_location: root.source_location,
    bucket: root.bucket,
    relative_parent: "",
    extension: "",
    file_kind: "file",
  };
  const preview = await previewProfferSource(source, "LIVE", root.root_id);
  if (!preview.preview_url) throw new ApiError("The reader gave no content address for this file.", 502);
  return `${API_BASE}${preview.preview_url}${download ? "&download=true" : ""}`;
}
