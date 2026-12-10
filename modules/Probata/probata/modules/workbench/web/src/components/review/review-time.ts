// Byline: Codex · GPT-6.1 Sol · 2026-11-16.
import type { PackageProcessMember } from "@/lib/intake-client";

/** Measure a file's wait at its last successful read without inventing a backend time.
 * Inputs: waiting timestamp and observed query read time. Output: elapsed label; effects: none.
 * Pick for package metadata/activity views; keep the original timestamp on their time element.
 */
/** A file's name for a person: the last part of its path. */
export function fileName(path: string): string {
  return path.split("/").filter(Boolean).at(-1) || path;
}

/** Who decided, in plain words: the sign-in name without the provider prefix or mail domain. */
export function deciderName(subject: string | null | undefined): string {
  const local = (subject ?? "").replace(/^[a-z-]+:/i, "").split("@")[0];
  return local ? local.replace(/[._-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()) : "Someone";
}

/** A stored instant displayed in Eastern time. */
export function readableTime(value: string | null | undefined): string {
  if (!value) return "at an unrecorded time";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short", timeZone: "America/New_York" }) + " ET";
}

/** A run's stage in plain words; never the machine name (Matt 2026-11-23 17:03: the labels read as junk). */
export function plainStage(stage: string | null | undefined): string {
  const value = (stage ?? "").toLowerCase();
  if (value.startsWith("awaiting")) return "Waiting for you";
  if (["completed", "succeeded", "done", "published"].some((word) => value.startsWith(word))) return "Done";
  if (value.includes("fail") || value.includes("error")) return "Failed";
  return value ? "In progress" : "";
}

export function formatReviewWait(since: string, readAt: number): string {
  const minutes = Math.floor((readAt - Date.parse(since)) / 60_000);
  if (!Number.isFinite(minutes) || minutes < 0) return `since ${since}`;
  return minutes < 1
    ? "less than a minute"
    : minutes < 60
      ? `${minutes} min`
      : minutes < 1440
        ? `${Math.floor(minutes / 60)} h ${minutes % 60} min`
        : `${Math.floor(minutes / 1440)} d ${Math.floor((minutes % 1440) / 60)} h`;
}

const stageLabels: Record<string, string> = {
  parsing: "Reading the file",
  verifying: "Verifying the file",
  verified: "File verified",
  proposing_metadata: "Preparing metadata",
  awaiting_metadata: "Review metadata",
  chunking: "Preparing sections",
  awaiting_chunks: "Review sections",
  brain_documents: "Preparing documents",
  extracting_held: "Finding candidates",
  awaiting_candidates: "Review candidates",
  awaiting_commit: "Review before saving",
  awaiting_analysis_publish: "Review before publishing",
  committing: "Saving reviewed results",
  publishing: "Publishing results",
  held_brain_stages_off: "Processing paused",
  ended_at_parse: "Reading complete",
  committed: "Saved",
  failed: "Processing failed",
  cancelled: "Processing cancelled",
  rejected: "Review declined",
};

export function memberActivity(member: PackageProcessMember, open: boolean) {
  if (member.error || member.stage_error) return { label: "Processing failed", action: false };
  const stage = member.stage || member.step;
  const action = open && (!!member.pause || stage.startsWith("awaiting_"));
  const label =
    action &&
    (member.pause === "P1" || stage === "awaiting_metadata") &&
    ["smsbackuprestore_sms_xml", "smsbackuprestore_calls_xml"].includes(member.detected_format)
      ? "Confirm backup details"
      : (stageLabels[stage] ?? (action ? "Review required" : plainStage(stage) || "Status unavailable"));
  return { label, action };
}
