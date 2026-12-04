/** Small pure helpers shared by the package-processing panels and the Studio proposal rules.
 * The marking/selection rules that served the Superindex browse surface were removed 2026-11-25 with that surface.
 * Nothing here offers or implies moving, renaming, deleting, splitting or choosing a format.
 */

/** Path with exactly one trailing slash removed, so `a/b/` and `a/b` compare equal. */
function trimSlash(path: string): string {
  return path.replace(/\/+$/, "");
}

/** Name of an archive without its extension (`export.zip` becomes `export`), or null when it is not an archive name. */
export function archiveStem(name: string): string | null {
  const match = /^(.*?)\.(zip|tar\.gz|tgz|tar)$/i.exec(name);
  return match ? match[1] : null;
}

/** Shorten a long path in the middle, keeping the root and the last two segments (spec section 8). */
export function middleTruncate(root: string, path: string): string {
  const segments = trimSlash(path).split("/").filter(Boolean);
  if (segments.length <= 3) return [root, ...segments].join("/");
  return `${root}/${segments[0]}/…/${segments.slice(-2).join("/")}`;
}

/** First eight characters of an identifier (B2 version, workflow id, package id); the full value is offered through copy. */
export function shortId(id: string | undefined): string {
  return id ? id.slice(0, 8) : "";
}

/** Poll interval for workflow and process reads: every second for the first ten seconds, then every three (spec section 4). */
export function pollIntervalMs(elapsedMs: number): number {
  return elapsedMs < 10_000 ? 1000 : 3000;
}
