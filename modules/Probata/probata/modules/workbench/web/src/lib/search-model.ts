/** Pure helpers for the Search workspace: row shape, de-duplication, path handling and size text.
 * Inputs: rows as the discovery search returns them. Output: display-ready values. Effects: none.
 * Byline: Claude Code · Sonnet 5.5 · 2026-11-10 (Find-7).
 */
export interface SearchRow {
  match: "vector" | "name";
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

export interface SearchResponse {
  backend: string;
  items: SearchRow[];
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

export const B2_PREFIX = "b2:salem-data/";
export const B2_ROOT_ID = "b2-salem-data";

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

export type Locator =
  | { kind: "b2"; key: string }
  | { kind: "r2"; location: string }
  | { kind: "other"; provider: string; location: string };

/** Decide how a path can be read. A name-row or copy path reads `provider:bucket/key`; a meaning-row path is the bare key inside b2:salem-data. */
export function locatePath(path: string, meaning: boolean): Locator {
  if (path.startsWith(B2_PREFIX)) return { kind: "b2", key: path.slice(B2_PREFIX.length) };
  const provider = /^([a-z0-9]+):/.exec(path)?.[1];
  if (provider === "r2") return { kind: "r2", location: path };
  if (provider && !meaning) return { kind: "other", provider, location: path };
  return { kind: "b2", key: path };
}

/** The reader's locator for a B2 key (`b2://salem-data/<key>`), the form the source reader validates. */
export function b2SourceRef(key: string): string {
  return `b2://salem-data/${key}`;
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
export type LaneKind = "names" | "vectors";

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
