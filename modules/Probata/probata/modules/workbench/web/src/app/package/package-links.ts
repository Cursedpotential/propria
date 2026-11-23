/** Links into the package step flow, kept apart from the page so other screens can link without loading it.
 * Claude Code · Opus 5.5 · 2026-11-23. */
/* The AI-chat path Matt approved on 2026-11-23 at 16:46 EST ("Build this"): one next action per screen. Approving the
 * package, moving it into place and confirming its file details are parts of Process; their machinery is under Details. */
/* Matt, 2026-11-23 17:03-17:14 EST: "It's a preview. Just read the file"; approving a package IS the move; "Yes, that bar". */
export const STEPS = [
  { id: "preview", name: "Preview" },
  { id: "add", name: "Add to container" },
  { id: "process", name: "Process" },
  { id: "review", name: "Review" },
  { id: "results", name: "Results" },
] as const;
export type StepId = typeof STEPS[number]["id"];

/** The package's address: `/package/<id>?container=&proposal=&workflow=&step=`. Unset values are dropped. */
export function packageHref(packageId: string, extra: { container?: string; proposal?: string; workflow?: string; step?: StepId; clear?: "1" } = {}): string {
  const params = new URLSearchParams(Object.entries(extra).filter(([, value]) => !!value) as [string, string][]);
  return `/package/${encodeURIComponent(packageId)}${params.size ? `?${params}` : ""}`;
}

/** The one package a proposal concerns, when it names exactly one; otherwise empty (open the proposal itself). */
export function proposalPackage(request: unknown): string {
  const ids = new Set(JSON.stringify(request ?? {}).match(/pkg_[0-9a-f]{16,}/g) ?? []);
  return ids.size === 1 ? [...ids][0] : "";
}
