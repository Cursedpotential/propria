/** Build shared Intake navigation while retaining the selected canonical source coordinates.
 * Inputs: current query, explicit view-specific changes (null removes only that key), and the current path.
 * Output: a URL on the same Intake screen: /sources stays on /sources (the full-page browser), every other
 * caller gets /workspace. Effects: none; dataset and chunk IDs never replace canonical source pins.
 * Why the path matters: /workspace without view=units collapses to the nine-card overview, so browsing that
 * started on /sources must not jump there and lose its folder and selection state (Codex P1, 2026-11-04).
 */
export function intakeWorkspaceHref(
  current: URLSearchParams,
  changes: Record<string, string | null | undefined> = {},
  pathname: string = typeof window === "undefined" ? "" : window.location.pathname,
): string {
  const next = new URLSearchParams(current);
  for (const [key, value] of Object.entries(changes)) {
    if (value === null) next.delete(key);
    else if (value !== undefined) next.set(key, value);
  }
  const base = pathname === "/sources" ? "/sources" : "/workspace";
  return `${base}${next.size ? `?${next}` : ""}`;
}
