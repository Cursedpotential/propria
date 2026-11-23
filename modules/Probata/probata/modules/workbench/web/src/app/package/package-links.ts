/** Links into the package step flow, kept apart from the page so other screens can link without loading it.
 * Claude Code · Opus 5.5 · 2026-11-23. */
export const STEPS = [
  { id: "look", name: "Look inside" },
  { id: "approve", name: "Approve" },
  { id: "place", name: "Move into place" },
  { id: "process", name: "Process" },
  { id: "details", name: "Check details" },
  { id: "chunks", name: "Check chunks" },
  { id: "done", name: "Done" },
] as const;
export type StepId = typeof STEPS[number]["id"];

/** The package's address: `/package/<id>?container=&proposal=&workflow=&step=`. Unset values are dropped. */
export function packageHref(packageId: string, extra: { container?: string; proposal?: string; workflow?: string; step?: StepId } = {}): string {
  const params = new URLSearchParams(Object.entries(extra).filter(([, value]) => !!value) as [string, string][]);
  return `/package/${encodeURIComponent(packageId)}${params.size ? `?${params}` : ""}`;
}

/** The one package a proposal concerns, when it names exactly one; otherwise empty (open the proposal itself). */
export function proposalPackage(request: unknown): string {
  const ids = new Set(JSON.stringify(request ?? {}).match(/pkg_[0-9a-f]{16,}/g) ?? []);
  return ids.size === 1 ? [...ids][0] : "";
}
