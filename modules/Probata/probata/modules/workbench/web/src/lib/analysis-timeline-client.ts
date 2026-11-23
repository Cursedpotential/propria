/** Read one bounded page of the Analysis timeline (`GET /api/timeline`); a refusal keeps the server's own words.
 * Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
 */
import type { TimelinePage } from "./analysis-timeline";

export class TimelineReadError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function readTimelinePage(query: URLSearchParams, signal?: AbortSignal): Promise<TimelinePage> {
  const response = await fetch(`/api/timeline?${query}`, { credentials: "same-origin", signal });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new TimelineReadError(typeof data.detail === "string" ? data.detail : `Timeline read failed (${response.status})`, response.status);
  if (data.contract !== "workbench-analysis-timeline/v1" || !Array.isArray(data.items)) throw new TimelineReadError("Timeline response does not match workbench-analysis-timeline/v1", 502);
  return data as TimelinePage;
}
