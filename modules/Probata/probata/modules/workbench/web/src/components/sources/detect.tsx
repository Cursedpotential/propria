// Byline: Claude Code · Opus 5.5 · 2026-11-21 (Sources plan step 6: detection as workflows, progress beside the folder).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { STUDIO_KEY, studioApi, type StudioDetectionRun, type StudioScanResult } from "@/lib/studio-client";
import { PROVIDER_OPTIONS } from "@/components/studio/studio-adapter";

const ENDED = new Set([
  "completed",
  "finished",
  "failed",
  "canceled",
  "cancelled",
  "terminated",
  "timed_out",
  "not_found",
]);
const FAILED = new Set(["failed", "canceled", "cancelled", "terminated", "timed_out", "not_found"]);

/** The text shown for a run's state: the workflow's own state word, and its error when it failed. Pure. */
export function runText(run: StudioDetectionRun | undefined): string {
  if (!run) return "";
  const state = run.state.replaceAll("_", " ");
  const error =
    typeof run.error === "string"
      ? run.error
      : run.error && typeof run.error === "object" && "message" in run.error
        ? String((run.error as { message: unknown }).message)
        : "";
  return error ? `${state}: ${error}` : state;
}

/** Poll one detection run every 3 s until it ends, then refresh the candidate reads. Inputs: the run ID and its reader. */
function useRun(id: string | null, read: (id: string, signal?: AbortSignal) => Promise<StudioDetectionRun>) {
  const client = useQueryClient();
  return useQuery({
    queryKey: [...STUDIO_KEY, "detection-run", id ?? ""],
    queryFn: async ({ signal }) => {
      const run = await read(id ?? "", signal);
      if (ENDED.has(run.state)) void client.invalidateQueries({ queryKey: [...STUDIO_KEY, "candidates"] });
      return run;
    },
    enabled: !!id,
    retry: false,
    refetchInterval: (query) => (query.state.data && ENDED.has(query.state.data.state) ? false : 3_000),
  });
}

/** Detect on the open folder: one Detector selector and Detect, with the run's state beside it.
 * SMS Backup & Restore starts the SMS detection workflow (`POST /sms/sets/propose`, read with `/sms/sets/jobs/{id}`). The other
 * detectors run `POST /scans` on the mount (detection inside the request; plan O6 asks for a workflow route that does not
 * exist yet). Either way only candidate rows are written. Inputs: the open `root` and `folder`. Effects: those writes.
 */
export function DetectFolder({ root, folder }: { root: string; folder: string }) {
  const client = useQueryClient();
  const [detector, setDetector] = useState("sms");
  const [runId, setRunId] = useState<string | null>(null);
  const run = useRun(runId, studioApi.smsRun);
  const start = useMutation({
    mutationFn: async () => {
      setRunId(null);
      if (detector === "sms") return studioApi.smsPropose(root, folder);
      return studioApi.scan({ rootId: root, subpath: folder, provider: detector, recursive: true, inspectZip: false });
    },
    onSuccess: async (result) => {
      if (detector === "sms") {
        const r = result as StudioDetectionRun;
        setRunId(r.workflow_id ?? r.id ?? null);
      }
      await client.invalidateQueries({ queryKey: [...STUDIO_KEY, "candidates"] });
    },
  });
  const running = start.isPending || (!!run.data && !ENDED.has(run.data.state));
  const scanResult =
    detector !== "sms" && start.data && "candidate_packages" in start.data ? (start.data as StudioScanResult) : null;
  return (
    <div className="src-detect">
      <label>
        Detector
        <select
          value={detector}
          onChange={(event) => {
            setDetector(event.target.value);
            setRunId(null);
            start.reset();
          }}
        >
          <option value="sms">SMS Backup & Restore</option>
          {PROVIDER_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <button type="button" className="pw-button" disabled={running} onClick={() => start.mutate()}>
        {running ? "Detecting…" : "Detect"}
      </button>
      {run.data && (
        <span
          role="status"
          className={FAILED.has(run.data.state) ? "studio-error" : "studio-muted"}
          title={runId ?? undefined}
        >
          {runText(run.data)}
        </span>
      )}
      {scanResult && (
        <span role="status" className="studio-muted">
          {scanResult.candidate_packages.toLocaleString("en-US")} candidates
        </span>
      )}
      {start.isError && (
        <span role="alert" className="studio-error">
          {start.error instanceof Error ? start.error.message : "Failed"}
        </span>
      )}
      {run.isError && (
        <span role="alert" className="studio-error">
          {run.error instanceof Error ? run.error.message : "Failed"}
        </span>
      )}
    </div>
  );
}

/** Rescan every stored candidate with today's detectors as a workflow (`POST /candidates/rescan`, read with
 * `/candidates/rescan/{id}`), with the run's state beside the button. Writes candidate rows only. */
export function RescanCandidates() {
  const [runId, setRunId] = useState<string | null>(null);
  const run = useRun(runId, studioApi.rescanRun);
  const start = useMutation({
    mutationFn: () => studioApi.rescan(),
    onSuccess: (result) => setRunId(result.workflow_id ?? null),
  });
  const running = start.isPending || (!!run.data && !ENDED.has(run.data.state));
  return (
    <div className="src-detect">
      <button type="button" className="pw-button" disabled={running} onClick={() => start.mutate()}>
        {running ? "Rescanning…" : "Rescan"}
      </button>
      {run.data && (
        <span
          role="status"
          className={FAILED.has(run.data.state) ? "studio-error" : "studio-muted"}
          title={runId ?? undefined}
        >
          {runText(run.data)}
        </span>
      )}
      {start.isError && (
        <span role="alert" className="studio-error">
          {start.error instanceof Error ? start.error.message : "Failed"}
        </span>
      )}
    </div>
  );
}
