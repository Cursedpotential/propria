import type { ProfferSourceObject } from "@/lib/shared/types";

export interface SourceNavigationState {
  selectedRef: string | null;
  selectedFolder: string | null;
  selectedFolders?: string[];
  checkedRefs: string[];
  checkedSources?: CheckedSource[];
  selectedObject: ProfferSourceObject | null;
  providerVersion: string | null;
  query: string;
  appliedFilter: string;
  scrollRow: number;
  scrollRef?: string | null;
  aiExportSelection?: string | null;
  aiProvider?: "" | "chatgpt" | "claude" | "gemini_markdown";
}

/** Tab-local checked metadata; provider IDs are not registered source-version UUIDs. */
export interface CheckedSource {
  object: ProfferSourceObject;
  providerVersion: string | null;
}

/** Resolve every checked locator without substituting another version or the inspected item.
 * Inputs: explicit checks, retained metadata, loaded objects. Output: resolved and unresolved membership.
 * Effects: none; choose for Process and navigation persistence, never authoritative U10 manifests.
 */
export function resolveCheckedSources(refs: ReadonlySet<string>, retained: readonly CheckedSource[], objects: readonly ProfferSourceObject[]) {
  const saved = new Map(retained.map((item) => [item.object.source_ref, item]));
  const loaded = new Map(objects.map((object) => [object.source_ref, object]));
  const sources: CheckedSource[] = [];
  const unresolved: string[] = [];
  for (const ref of refs) {
    const item = saved.get(ref);
    const object = loaded.get(ref);
    if (item) sources.push(item);
    else if (object) sources.push({ object, providerVersion: null });
    else unresolved.push(ref);
  }
  return { sources, unresolved, loaded: [...refs].filter((ref) => loaded.has(ref)).length };
}

/** Apply the grid's visible checkbox set without dropping checks outside its loaded rows.
 * Inputs: previous locators, row locators and new visible checks. Output: complete checked set.
 * Effects: none; use for Glide callbacks; explicit Clear selection bypasses this merge.
 */
export function mergeVisibleChecks(previous: ReadonlySet<string>, visible: readonly string[], next: readonly string[]): string[] {
  const loaded = new Set(visible);
  return [...new Set([...previous].filter((ref) => !loaded.has(ref)).concat(next))];
}

/** Classify bounded navigation recovery without treating an absent row as restored.
 * Inputs: outstanding targets, listing state and automatic-page count. Output: honest recovery state.
 * Effects: none; choose for auto-continuation and its operator status, never a total-match count.
 */
export function sourceRecoveryState(pending: boolean, fetching: boolean, error: boolean, issue: boolean, complete: boolean, token: string | undefined, attempts: number) {
  if (!pending) return "ready";
  if (fetching) return "loading";
  if (error) return "error";
  if (issue) return "stalled";
  if (complete) return "exhausted";
  if (attempts >= 5) return "paused";
  return token ? "pending" : "loading";
}

function validObject(object: ProfferSourceObject | null | undefined): object is ProfferSourceObject {
  return Boolean(object && typeof object.source_ref === "string" && object.source_ref.length
    && typeof object.key === "string" && typeof object.name === "string"
    && Number.isFinite(object.byte_length) && object.byte_length >= 0
    && (object.etag === null || object.etag === undefined || typeof object.etag === "string"));
}

/** Resolve a linked filename to one exact object key inside its recorded folder.
 * Inputs: folder prefix and basename or full object key. Output: exact key or null.
 * Effects: none; choose for source links, never for explicit location-wide name search.
 */
export function linkedSourceKey(prefix: string, file: string): string | null {
  if (!file) return null;
  const folder = prefix && !prefix.endsWith("/") ? `${prefix}/` : prefix;
  return file.includes("/") ? (file.startsWith(folder) ? file : null) : `${folder}${file}`;
}

/** Restore Sources navigation metadata within this browser tab and exact route scope.
 * Input: mode/root/prefix route key. Output: validated metadata or null.
 * Effects: reads session storage; choose for Back navigation without storing source bodies.
 */
export function restoreSourceNavigation(key: string): SourceNavigationState | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(`sources-navigation-v1:${key}`) ?? "null");
    if (!value || !Array.isArray(value.checkedRefs) || !value.checkedRefs.every((ref: unknown) => typeof ref === "string")
        || typeof value.query !== "string" || typeof value.appliedFilter !== "string"
        || !Number.isInteger(value.scrollRow) || value.scrollRow < 0
        || (value.selectedRef !== null && typeof value.selectedRef !== "string")
        || (value.selectedFolder !== null && typeof value.selectedFolder !== "string")
        || (value.providerVersion !== null && typeof value.providerVersion !== "string")) return null;
    if (value.selectedFolders !== undefined && (!Array.isArray(value.selectedFolders)
        || !value.selectedFolders.every((folder: unknown) => typeof folder === "string" && folder.length > 0))) return null;
    if ((value.aiExportSelection !== undefined && value.aiExportSelection !== null && typeof value.aiExportSelection !== "string")
        || (value.aiProvider !== undefined && !["", "chatgpt", "claude", "gemini_markdown"].includes(value.aiProvider))) return null;
    const object = value.selectedObject;
    if (object && (!validObject(object) || object.source_ref !== value.selectedRef)) return null;
    if (value.scrollRef !== undefined && value.scrollRef !== null && typeof value.scrollRef !== "string") return null;
    if (value.checkedSources !== undefined && (!Array.isArray(value.checkedSources)
        || !value.checkedSources.every((item: CheckedSource) => item && validObject(item.object)
          && value.checkedRefs.includes(item.object.source_ref)
          && (item.providerVersion === null || typeof item.providerVersion === "string"))
        || new Set(value.checkedSources.map((item: CheckedSource) => item.object.source_ref)).size !== value.checkedSources.length)) return null;
    return value as SourceNavigationState;
  } catch { return null; }
}

/** Save only route selection, identity pins and scroll position for tab-local recovery.
 * Inputs: scoped key and source metadata. Output: none. Effects: session storage;
 * choose on Sources navigation changes, never as durable evidence or processing authority.
 */
export function saveSourceNavigation(key: string, value: SourceNavigationState): void {
  try { sessionStorage.setItem(`sources-navigation-v1:${key}`, JSON.stringify(value)); } catch { /* Navigation remains usable when storage is unavailable. */ }
}

/** Carry the inspected provider version through the engine's existing source locator contract.
 * Inputs: original locator and optional provider version. Output: exact versionId URI.
 * Effects: none; choose for legacy starts so inspection cannot silently dispatch latest.
 */
export function pinnedSourceRef(sourceRef: string, providerVersion: string | null | undefined): string {
  if (!providerVersion) return sourceRef;
  const parsed = new URL(sourceRef);
  if (parsed.search || parsed.hash || parsed.username || parsed.password) throw new Error("The selected source locator cannot carry an unambiguous version pin.");
  parsed.searchParams.set("versionId", providerVersion);
  return parsed.toString();
}
