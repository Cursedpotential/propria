/** Requests for the Search workspace: one lane request per kind, the copies lookup and the open-file reader.
 * Inputs: the typed words, a lane kind, a row cap, hashes or a stored path. Output: rows or a reader URL.
 * Effects: read-only GETs. The two lanes are always separate requests so one failing never hides the other.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7).
 */
import { ApiError, apiFetch, previewProfferSource } from "@/lib/api-client";
import type { ProfferSourceObject } from "@/lib/shared/types";
import {
  B2_ROOT_ID,
  b2SourceRef,
  locatePath,
  type CopiesResponse,
  type LaneKind,
  type QualityView,
  type SearchResponse,
  type SearchRow,
} from "@/lib/search-model";

const API_BASE = import.meta.env.VITE_API_URL || "";

/** One lane: `kind` is "names" or "vectors", never "both"; `quality` is the copy-quality view (default good). */
export function searchLane(
  q: string,
  kind: LaneKind,
  limit: number,
  signal?: AbortSignal,
  quality: QualityView = "good",
  scope?: "external"
) {
  const query = new URLSearchParams({ q, kind, limit: String(limit), quality });
  if (scope) query.set("scope", scope);
  return apiFetch<SearchResponse>(`/api/intake/discovery/search?${query}`, { signal });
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
  meaning: boolean,
  size: number | null,
  hashes: { sha1?: string | null; md5?: string | null },
  download: boolean
): Promise<string> {
  const target = locatePath(path, meaning);
  if (target.kind !== "b2") throw new ApiError("This copy has no reader here yet.", 0);
  let length = size;
  if (length === null && (hashes.sha1 || hashes.md5)) {
    const copies = await lookupCopies(hashes, undefined, true); // the size of this exact file, whatever its quality
    const same = copies.items.find(
      (row: SearchRow) =>
        row.size !== null &&
        locatePath(row.path, false).kind === "b2" &&
        (locatePath(row.path, false) as { key: string }).key === target.key
    );
    length = same?.size ?? copies.items.find((row) => row.size !== null)?.size ?? null;
  }
  if (length === null)
    throw new ApiError(
      "The recorded size of this file is missing, and the reader needs it to open the exact bytes.",
      0
    );
  const source: ProfferSourceObject = {
    kind: "object",
    key: target.key,
    name: target.key.split("/").at(-1) ?? target.key,
    byte_length: length,
    source_ref: b2SourceRef(target.key),
    source_location: "b2",
    bucket: "salem-data",
    relative_parent: "",
    extension: "",
    file_kind: "file",
  };
  const preview = await previewProfferSource(source, "LIVE", B2_ROOT_ID);
  if (!preview.preview_url) throw new ApiError("The reader gave no content address for this file.", 502);
  return `${API_BASE}${preview.preview_url}${download ? "&download=true" : ""}`;
}
