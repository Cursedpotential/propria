// Byline: Codex · GPT-6.1 Sol · 2026-11-16.

/** Measure a file's wait at its last successful read without inventing a backend time.
 * Inputs: waiting timestamp and observed query read time. Output: elapsed label; effects: none.
 * Pick for package metadata/activity views; keep the original timestamp on their time element.
 */
export function formatReviewWait(since: string, readAt: number): string {
  const minutes = Math.floor((readAt - Date.parse(since)) / 60_000);
  if (!Number.isFinite(minutes) || minutes < 0) return `since ${since}`;
  return minutes < 1 ? "less than a minute" : minutes < 60 ? `${minutes} min` : minutes < 1440 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${Math.floor(minutes / 1440)} d ${Math.floor(minutes % 1440 / 60)} h`;
}
