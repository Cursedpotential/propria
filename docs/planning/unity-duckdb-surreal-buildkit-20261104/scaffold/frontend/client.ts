import type { RunStatus } from "./contracts";

/** Read an existing run; input is an opaque run ID and output is validated status.
 * Intended effect: one same-origin GET, with the current Workbench auth contract.
 * Choose for polling existing work, never to trigger ingest during rendering.
 */
export async function readRunStatus(runId: string): Promise<RunStatus> {
  // TODO(codex) [F0]: wire the proposed operation route using the existing client conventions.
  // TODO(codex) [F1]: prove status and source navigation against the real backend.
  throw new Error(`Scaffold only: run status route is not wired for ${runId}`);
}
