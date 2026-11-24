/** Reads for the package step flow's Approve and Move into place steps (backend shapes from the App planning handoff
 * session, 2026-11-23). Run state and failures come from Temporal; where a file is comes from the placement record,
 * re-checked in B2 with `verify=head`. GET only. Claude Code · Opus 5.5 · 2026-11-23.
 */
import { studioRequest } from "@/lib/studio-client";
import type { SmsSummary } from "@/components/sbv/sms-summary";

const get = <T,>(path: string, signal?: AbortSignal) => studioRequest<T>(path, { signal });

export type RunStatus = "RUNNING" | "COMPLETED" | "FAILED" | "TERMINATED" | "TIMED_OUT" | "CANCELED" | "not_found";
export interface PendingActivity { activity: string; state: string; attempt: number; maximum_attempts: number; last_failure: string | null; last_started_at: string | null }
/** `GET /proposals/{id}/run`: the approval workflow as Temporal sees it. */
export interface ProposalRun { workflow_id: string; status: RunStatus; pending: PendingActivity[]; failure: string | null }

export interface PlacementFile {
  association_id: string; package_id: string; path: string; expected_destination: string; placed: boolean;
  location: { bucket: string; key: string; version: string; size: number } | null; source_retained: boolean;
  source: { key: string; version: string } | null; moved_at: string | null; plan_id: string | null;
  verified?: { exists: boolean; version_matches: boolean; size_matches: boolean };
}
/** `GET /packages/{id}/placement-status`: is each file in its container's home, checked against B2 with `verify=head`. */
export interface PlacementStatus {
  contract: string; container_id: string | null; home: { bucket: string; prefix: string; folder: string } | null;
  package_id: string | null; package_status?: "placed" | "not_placed" | "partial" | "not_adopted";
  packages: Array<{ package_id: string; files: number; placed: number; status: "placed" | "not_placed" | "partial" }>;
  files: PlacementFile[]; next_cursor: string | null; verify: string;
}
export interface PlacementPlan {
  plan_id: string; created_at: string; actor: string;
  status: { state: string; error?: string | null };
  workflow: { workflow_id: string; state: string; run_id: string | null; close_time: string | null; pending_activities: Array<{ activity: string; attempt: number; state: string; last_failure: string | null }> } | null;
  home: string; container_directory: string;
}

export const placementApi = {
  proposalRun: (proposalId: string, signal?: AbortSignal) => get<ProposalRun>(`/proposals/${encodeURIComponent(proposalId)}/run`, signal),
  packageStatus: (packageId: string, signal?: AbortSignal) => get<PlacementStatus>(`/packages/${encodeURIComponent(packageId)}/placement-status?verify=head`, signal),
  /** The package row; its `sms_summaries` are what the SBV parser read from each SMS backup. */
  packageRow: (packageId: string, signal?: AbortSignal) => get<{ sms_summaries?: SmsSummary[] }>(`/packages/${encodeURIComponent(packageId)}`, signal),
  plans: (containerId: string, signal?: AbortSignal) => get<{ container_id: string; plans: PlacementPlan[] }>(`/containers/${encodeURIComponent(containerId)}/placement-plans?limit=5`, signal),
};

/** One line for a failing activity, as the backend asked: "Failed: <last failure> (attempt N)". */
export function activityFailure(run: Pick<ProposalRun, "pending" | "failure"> | undefined): string | null {
  if (!run) return null;
  const failing = run.pending.find(activity => activity.last_failure);
  if (failing) return `Failed: ${failing.last_failure} (attempt ${failing.attempt}${failing.maximum_attempts ? ` of ${failing.maximum_attempts}` : ""})`;
  return run.failure ? `Failed: ${run.failure}` : null;
}
