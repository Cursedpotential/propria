/** Pure helpers for the Search workspace: row shape, de-duplication, path handling and size text.
 * Inputs: rows as the discovery search returns them. Output: display-ready values. Effects: none.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7).
 */
export interface SearchRow {
  match: "vector" | "name" | "body";
  open_url?: string;
  snippet?: string | null;
  /** Distance for meaning rows (lower is closer); null for name rows. */
  score: number | null;
  path: string;
  filename: string;
  sha1: string | null;
  md5?: string | null;
  size: number | null;
  media_type: string | null;
  source: string | null;
  id?: string | null;
  rel?: string | null;
  name?: string | null;
  kind?: string | null;
  /** Copy quality from Unity's file index: scrambled | zero_filled | empty | scrambled_suspect | verified_good;
   * null or absent = unchecked, not proven good (Matt 2026-11-23). */
  copy_quality?: string | null;
  quality_basis?: string | null;
  good_copy_sha1?: string | null;
  /** Set on an ``intact_twin`` row: the intact twin of the asked (scrambled) content, different bytes, same name and size. */
  twin_of?: string | null;
}

export const SEARCH_SCOPES = {
  file_system: "All sources",
  external: "Holdings",
  cells: "Cell vault",
  platform: "Ingested and placed",
  analysis: "Ingested records",
} as const;
export type SearchScope = keyof typeof SEARCH_SCOPES;
export type SearchChanges = Record<string, string | null>;

export function updateSearchParams(params: URLSearchParams, changes: SearchChanges): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const [key, value] of Object.entries(changes)) {
    if (value === null) next.delete(key);
    else next.set(key, value);
  }
  return next;
}

export function searchScope(value: string | null): SearchScope {
  return value && Object.hasOwn(SEARCH_SCOPES, value) ? (value as SearchScope) : "file_system";
}

export interface SearchResponse {
  backend: string;
  items: SearchRow[];
  has_more?: boolean;
  complete?: boolean;
  scope_status?: Partial<Record<SearchScope, { available: boolean }>>;
}
/** ``omitted_bad``: scrambled, zero-filled and empty copies the lookup left out. ``intact_twin``: a scrambled content's
 * intact twin and its copies (never in ``items``). Both absent from an API deployed before 2026-11-24. */
export interface CopiesResponse {
  items: SearchRow[];
  count: number;
  omitted_bad?: number;
  copy_quality?: string | null;
  intact_twin?: { sha1: string; items: SearchRow[] } | null;
}

/** A meaning row after rows for the same file are collapsed into it. */
export interface MeaningGroup {
  row: SearchRow;
  chunks: number;
}

/** Collapse meaning rows that share a sha1 (or, with no sha1, the same path), keeping the closest row and counting chunks.
 * A row with no hash is only ever grouped with rows of the identical path, never with other hashless rows. */
export function groupMeaningRows(rows: SearchRow[]): MeaningGroup[] {
  const groups = new Map<string, MeaningGroup>();
  for (const row of rows) {
    const hash = (row.sha1 ?? "").trim();
    const id = hash ? `h:${hash}` : `p:${row.path}`;
    const found = groups.get(id);
    if (!found) groups.set(id, { row, chunks: 1 });
    else {
      found.chunks += 1;
      if ((row.score ?? Infinity) < (found.row.score ?? Infinity)) found.row = row;
    }
  }
  return [...groups.values()];
}

/** Only an explicit provider, bucket and key can identify a source. */
export function locatePath(path: string) {
  const match = /^([a-z][a-z0-9]{0,15}):(?:\/\/)?([^/?#@:\s]+)\/(.+)$/.exec(path);
  if (!match) return null;
  const [, provider, bucket, key] = match;
  if (key.split("/").some((part) => !part || part === "." || part === "..")) return null;
  return { provider, bucket, key, ref: `${provider}://${bucket}/${key}` };
}

export function formatSize(value: number | null | undefined): string {
  if (value === null || value === undefined) return "size not recorded";
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let n = value / 1024,
    i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i++;
  }
  return `${n < 10 ? n.toFixed(1) : Math.round(n)} ${units[i]}`;
}

export function formatDistance(score: number | null): string {
  return score === null ? "—" : score.toFixed(3);
}

export const LANE_STEPS = [20, 50, 100] as const;
export type LaneKind = "names" | "vectors" | "hybrid";

/** Copy-quality view of the main search (Matt 2026-11-24 16:05): good hides scrambled, zero-filled and empty copies
 * (the default), bad shows only them, all shows everything. Which qualities count as bad is the server's registry. */
export type QualityView = "good" | "bad" | "all";
export const QUALITY_VIEWS: { value: QualityView; label: string }[] = [
  { value: "good", label: "Good copies" },
  { value: "bad", label: "Bad copies only" },
  { value: "all", label: "Everything" },
];
export function qualityView(value: string | null): QualityView {
  return value === "bad" || value === "all" ? value : "good";
}
