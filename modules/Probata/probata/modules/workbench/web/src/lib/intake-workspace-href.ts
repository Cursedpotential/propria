/** Build shared Intake navigation while retaining the selected canonical source coordinates.
 * Inputs: current query and explicit view-specific changes; null removes only that key.
 * Output: /workspace URL. Effects: none; dataset and chunk IDs never replace canonical source pins.
 */
export function intakeWorkspaceHref(current: URLSearchParams, changes: Record<string, string | null | undefined> = {}): string {
  const next = new URLSearchParams(current);
  for (const [key, value] of Object.entries(changes)) {
    if (value === null) next.delete(key);
    else if (value !== undefined) next.set(key, value);
  }
  return `/workspace${next.size ? `?${next}` : ""}`;
}
