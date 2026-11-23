/** Links into the package step flow, kept apart from the page so other screens can link without loading it.
 * Claude Code · Opus 5.5 · 2026-11-23. */
/* The AI-chat path Matt approved on 2026-11-23 at 16:46 EST ("Build this"): one next action per screen. Approving the
 * package, moving it into place and confirming its file details are parts of Process; their machinery is under Details. */
export const STEPS = [
  { id: "look", name: "Look inside" },
  { id: "process", name: "Process" },
  { id: "chunks", name: "Check chunks" },
  { id: "learned", name: "What the Brain learned" },
  { id: "results", name: "Claims, timeline, people" },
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
