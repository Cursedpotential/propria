// Byline: Codex · GPT-6.1 Sol · 2026-11-16.

/** Measure a file's wait at its last successful read without inventing a backend time.
 * Inputs: waiting timestamp and observed query read time. Output: elapsed label; effects: none.
 * Pick for package metadata/activity views; keep the original timestamp on their time element.
 */
/** A file's name for a person: the last part of its path. */
export function fileName(path: string): string { return path.split("/").filter(Boolean).at(-1) || path; }

/** Who decided, in plain words: the sign-in name without the provider prefix or mail domain. */
export function deciderName(subject: string | null | undefined): string {
  const local = (subject ?? "").replace(/^[a-z-]+:/i, "").split("@")[0];
  return local ? local.replace(/[._-]+/g, " ").replace(/\b\w/g, c => c.toUpperCase()) : "Someone";
}

/** A stored time as a person reads it: "Nov 23, 2026, 7:25 AM" in their own time zone. */
export function readableTime(value: string | null | undefined): string {
  if (!value) return "at an unrecorded time";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

/** "current run" or "older run" for a file reviewed in more than one run, judged by when its wait began. */
export function runLabel<T extends { packageId: string; fileKey: string; workflowId: string; review?: { waiting_since: string } }>(file: T, all: T[]): string {
  const same = all.filter(other => other.packageId === file.packageId && other.fileKey === file.fileKey);
  if (same.length < 2) return "";
  const newest = same.reduce((a, b) => (Date.parse(b.review?.waiting_since ?? "") || 0) > (Date.parse(a.review?.waiting_since ?? "") || 0) ? b : a);
  return newest.workflowId === file.workflowId ? " · current run" : " · older run";
}

/** A run's stage in plain words; never the machine name (Matt 2026-11-23 17:03: the labels read as junk). */
export function plainStage(stage: string | null | undefined): string {
  const value = (stage ?? "").toLowerCase();
  if (value.startsWith("awaiting")) return "Waiting for you";
  if (["completed", "succeeded", "done", "published"].some(word => value.startsWith(word))) return "Done";
  if (value.includes("fail") || value.includes("error")) return "Failed";
  return value ? "In progress" : "";
}

/** Whether another run of the same file started its wait later, making this one an older run. */
export function isOlderRun<T extends { packageId: string; fileKey: string; workflowId: string; review?: { waiting_since: string } }>(file: T, all: T[]): boolean {
  return runLabel(file, all) === " · older run";
}

export function formatReviewWait(since: string, readAt: number): string {
  const minutes = Math.floor((readAt - Date.parse(since)) / 60_000);
  if (!Number.isFinite(minutes) || minutes < 0) return `since ${since}`;
  return minutes < 1 ? "less than a minute" : minutes < 60 ? `${minutes} min` : minutes < 1440 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${Math.floor(minutes / 1440)} d ${Math.floor(minutes % 1440 / 60)} h`;
}
