/** Read one bounded page of the Analysis timeline (`GET /api/timeline`); a refusal keeps the server's own words.
 * Byline: Claude Code · Opus 5.5 · 2026-11-22 (timeline-20261122).
 */
import type { TimelinePage } from "./analysis-timeline";

export class TimelineReadError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
  }
}

async function readTimeline(path: string, query: URLSearchParams, signal?: AbortSignal) {
  const response = await fetch(`${path}?${query}`, { credentials: "same-origin", signal });
  const data = await response.json().catch(() => ({}));
  if (!response.ok)
    throw new TimelineReadError(
      typeof data?.detail === "string" ? data.detail : `Timeline read failed (${response.status})`,
      response.status
    );
  return data;
}

export async function readTimelinePage(query: URLSearchParams, signal?: AbortSignal): Promise<TimelinePage> {
  const data = await readTimeline("/v1/analysis/timeline", query, signal);
  if (data?.contract !== "workbench-analysis-timeline/v1" || !Array.isArray(data.items))
    throw new TimelineReadError("Timeline response does not match workbench-analysis-timeline/v1", 502);
  return data as TimelinePage;
}

export interface AnalysisMessageSource {
  url: string;
  position: string;
  byte_start: number | null;
  byte_end: number | null;
}

export interface AnalysisMessage {
  id: string;
  occurred_at: string | null;
  sender: string;
  body: string | null;
  medium: string;
  sources: AnalysisMessageSource[];
}

interface AnalysisMessagesPage {
  items: AnalysisMessage[];
  next_offset: number | null;
}

export async function readAnalysisMessagesPage(offset: number, signal?: AbortSignal): Promise<AnalysisMessagesPage> {
  const query = new URLSearchParams({ limit: "50", offset: String(offset) });
  const data = await readTimeline("/api/timeline/messages", query, signal);
  if (
    !Array.isArray(data?.items) ||
    (data.next_offset !== null && (!Number.isSafeInteger(data.next_offset) || data.next_offset <= offset))
  ) {
    throw new TimelineReadError("Analysis messages response has an invalid page", 502);
  }
  return data as AnalysisMessagesPage;
}
