/** Pure selection rules for the intake surface (ADR-0101 section 3 and the selection interaction spec, section 2).
 * Everything here is deterministic and free of I/O so the tray, the dialogs and the tests share one definition of "what may be marked".
 * Nothing here offers or implies moving, renaming, deleting, splitting or choosing a format.
 */
import type { IntakeContainerSummary, IntakeEntry, IntakeRoot, IntakeSearchEntry, IntakeTreePage } from "./intake-client";

/** A checked tree or listing entry together with the root it came from. */
export interface SelectedItem { root: string; entry: IntakeEntry }

/** Key that identifies a selected item. */
export function itemKey(root: string, path: string): string { return `${root}::${path}`; }

/** Path with exactly one trailing slash removed, so `a/b/` and `a/b` compare equal. */
export function trimSlash(path: string): string { return path.replace(/\/+$/, ""); }

/** True when `path` equals `ancestor` or lies strictly under it. */
export function isWithin(path: string, ancestor: string): boolean {
  const a = trimSlash(ancestor);
  const p = trimSlash(path);
  return p === a || p.startsWith(`${a}/`);
}

/** Base name of a path. */
export function baseName(path: string): string { return trimSlash(path).split("/").filter(Boolean).pop() ?? path; }

/** Name of an archive without its extension (`export.zip` becomes `export`), or null when it is not an archive name. */
export function archiveStem(name: string): string | null {
  const match = /^(.*?)\.(zip|tar\.gz|tgz|tar)$/i.exec(name);
  return match ? match[1] : null;
}

/** The tri-state of a tree row: checked, unchecked, or mixed when only some descendants are checked. */
export function checkStateFor(root: string, path: string, selected: ReadonlyMap<string, SelectedItem>): "true" | "false" | "mixed" {
  if (selected.has(itemKey(root, path))) return "true";
  const prefix = `${trimSlash(path)}/`;
  for (const item of selected.values()) if (item.root === root && trimSlash(item.entry.path).startsWith(prefix)) return "mixed";
  return "false";
}

/** Result of validating a selection for one action. `reason` is the visible text shown under a disabled button. */
export interface Validation { ok: boolean; reason?: string }

/** The container (from the known list) that holds `path` in `root`, matching the entry's own container mark first. */
export function containerFor(item: SelectedItem, containers: readonly IntakeContainerSummary[]): IntakeContainerSummary | undefined {
  const marked = item.entry.marks.find((mark) => mark.kind === "container");
  if (marked) { const direct = containers.find((container) => container.container_id === marked.id); if (direct) return direct; }
  return containers.find((container) => container.root === item.root && isWithin(item.entry.path, container.path));
}

/** Pair an archive with its extracted sibling folder (`name.zip` and `name/`) from a selection of at most two items, or null.
 * ADR-0101 sections 4 and 5: the archive stays next to its extracted copy and both are one container (interaction spec Q2).
 */
export function archivePair(items: readonly SelectedItem[]): { archive: SelectedItem; folder: SelectedItem } | null {
  if (items.length !== 2) return null;
  const archive = items.find((item) => item.entry.kind === "archive");
  const folder = items.find((item) => item.entry.kind === "folder");
  if (!archive || !folder || archive.root !== folder.root) return null;
  const stem = archiveStem(baseName(archive.entry.path));
  const parent = (path: string) => trimSlash(path).split("/").slice(0, -1).join("/");
  return stem !== null && stem === baseName(folder.entry.path) && parent(archive.entry.path) === parent(folder.entry.path) ? { archive, folder } : null;
}

/** Whether "Mark container" is allowed. Exactly one folder or archive (or one archive with its extracted sibling) that is neither already a container nor inside one. */
export function validateMarkContainer(items: readonly SelectedItem[], containers: readonly IntakeContainerSummary[]): Validation {
  const pair = archivePair(items);
  const candidates = pair ? [pair.folder] : items;
  if (candidates.length !== 1 || (candidates[0].entry.kind !== "folder" && candidates[0].entry.kind !== "archive")) return { ok: false, reason: "Select one folder or archive" };
  const [only] = candidates;
  const own = only.entry.marks.find((mark) => mark.kind === "container");
  if (own) return { ok: false, reason: `Already marked as container ${own.name}` };
  const holder = containers.find((container) => container.root === only.root && isWithin(only.entry.path, container.path));
  if (holder) return { ok: false, reason: `Inside container ${holder.label || holder.path}` };
  return { ok: true };
}

/** Whether "Mark package" is allowed, and which container holds the selection. Everything selected must lie inside one marked container. */
export function validateMarkPackage(items: readonly SelectedItem[], containers: readonly IntakeContainerSummary[]): Validation & { container?: IntakeContainerSummary } {
  if (items.length === 0) return { ok: false, reason: "Select files or folders inside a marked container" };
  const holders = new Map<string, IntakeContainerSummary>();
  for (const item of items) {
    // The entry's own container mark names its container even before the container list has loaded, so Mark package is
    // never disabled just because that list is still loading; the server decides everything else and its text is shown.
    const mark = item.entry.marks.find((m) => m.kind === "container");
    const holder = containerFor(item, containers) ?? (mark ? { container_id: mark.id, label: mark.name, root: item.root, path: item.entry.path, member_count: 0, package_count: 0, manifest_status: "pending" as const } : undefined);
    if (!holder) return { ok: false, reason: containers.length === 0 ? "No container found for this selection yet: mark the container first, or wait for the list to load" : "Selection is outside any container: mark the container first" };
    holders.set(holder.container_id, holder);
  }
  if (holders.size > 1) return { ok: false, reason: `Selection spans ${holders.size} containers: a package never spans containers` };
  return { ok: true, container: [...holders.values()][0] };
}

/** "3 files, 1 folder" style summary of a selection. */
export function countsText(items: readonly SelectedItem[]): string {
  const count = (kind: IntakeEntry["kind"]) => items.filter((item) => item.entry.kind === kind).length;
  const part = (n: number, one: string, many: string) => (n ? [`${n.toLocaleString("en-US")} ${n === 1 ? one : many}`] : []);
  return [...part(count("file"), "file", "files"), ...part(count("folder"), "folder", "folders"), ...part(count("archive"), "archive", "archives")].join(", ");
}

/** Shorten a long path in the middle, keeping the root and the last two segments (spec section 8). */
export function middleTruncate(root: string, path: string): string {
  const segments = trimSlash(path).split("/").filter(Boolean);
  if (segments.length <= 3) return [root, ...segments].join("/");
  return `${root}/${segments[0]}/…/${segments.slice(-2).join("/")}`;
}

/** First eight characters of an identifier (B2 version, workflow id, package id); the full value is offered through copy. */
export function shortId(id: string | undefined): string { return id ? id.slice(0, 8) : ""; }

/** Poll interval for workflow and process reads: every second for the first ten seconds, then every three (spec section 4). */
export function pollIntervalMs(elapsedMs: number): number { return elapsedMs < 10_000 ? 1000 : 3000; }

/** Collect every file path under the selection, expanding folders through the tree API.
 * Inputs: the selected items, a page reader (the tree call) and a progress callback. Output: unique file/archive paths in selection order.
 * Effects: reads folder pages, following every `next_cursor`; there is no size cap (ADR-0101 section 10) and it stops when `signal` aborts.
 */
export async function collectMemberPaths(items: readonly SelectedItem[], readPage: (args: { root: string; prefix: string; cursor?: string }) => Promise<IntakeTreePage>, signal?: AbortSignal, onProgress?: (folder: string, found: number) => void): Promise<string[]> {
  const found = new Map<string, string>();
  const visit = async (root: string, prefix: string) => {
    let cursor: string | undefined;
    do {
      if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
      const page = await readPage({ root, prefix, cursor });
      for (const entry of page.entries) {
        if (entry.kind === "folder") await visit(root, entry.path);
        else found.set(itemKey(root, entry.path), entry.path);
      }
      onProgress?.(prefix, found.size);
      cursor = page.next_cursor ?? undefined;
    } while (cursor);
  };
  for (const item of items) {
    if (item.entry.kind === "folder") await visit(item.root, item.entry.path);
    else found.set(itemKey(item.root, item.entry.path), item.entry.path);
  }
  return [...found.values()];
}

/** Build the member selectors for a package request: a folder becomes a trailing-slash selector and a file or archive stays its own path.
 * Inputs: the checked items. Output: `[{ path }]` with root-relative paths, folders as `<folder>/`, unique, and with no file that a selected folder already covers.
 * Effects: none. The server resolves a trailing-slash selector page by page against the container's members (`package_members_activity`), so the request body stays small
 * however large the folder is; expanding folders to files here would push a big folder past Intake's 1.5 MiB bound (413). Paths are root-relative, as in the tree API and in the container catalog.
 */
export function packageSelectors(items: readonly SelectedItem[]): Array<{ path: string }> {
  const folders = [...new Set(items.filter((item) => item.entry.kind === "folder").map((item) => `${trimSlash(item.entry.path)}/`))];
  const files = [...new Set(items.filter((item) => item.entry.kind !== "folder").map((item) => item.entry.path))].filter((path) => !folders.some((folder) => path.startsWith(folder)));
  return [...folders, ...files].map((path) => ({ path }));
}

/** Where one catalog search hit can be marked. `root` is null when no configured B2 root covers it; `entry` then keeps the hit as the server sent it. */
export interface PlacedHit { root: IntakeRoot | null; entry: IntakeEntry }

/** Map a catalog search hit back to the configured B2 root that holds it, with the path relative to that root.
 * Inputs: the hit, the root id the search was scoped to (the page's `root`; "catalog" when unscoped) and the roots from `/roots`.
 * Output: the B2 root plus the entry with its root-relative `path`, or `root: null` when the hit lies outside every configured B2 root (or the server named none), so it must not be offered for marking.
 * Effects: none. An unscoped hit carries `root` and `root_path` from the server (it alone knows each root's bucket and prefix); a hit from a root-scoped search already has a root-relative path.
 */
export function placeSearchHit(hit: IntakeSearchEntry, pageRoot: string | undefined, roots: readonly IntakeRoot[]): PlacedHit {
  const b2 = (id: string | null | undefined) => roots.find((root) => root.id === id && root.kind === "b2") ?? null;
  const { root: hitRoot, root_path: rootPath, ...entry } = hit;
  const mapped = b2(hitRoot);
  if (mapped && typeof rootPath === "string" && rootPath) return { root: mapped, entry: { ...entry, path: rootPath } };
  const scoped = hitRoot === undefined && rootPath === undefined ? b2(pageRoot) : null;
  if (scoped) return { root: scoped, entry };
  return { root: null, entry };
}
