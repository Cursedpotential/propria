/** Clear one package run: see what would be removed first, then confirm. Matt only (server/review/clear_routes.py:58-62).
 * Matt, 2026-11-23 16:46 EST, on the stale six-day run of the chatgpt export: "Close it". A run left open keeps asking for
 * reviews he already finished in the newer run. POST /api/review/runs/{workflow}/clear {dry_run, reason}; 200 with the
 * engine's answer, 202 while it is still running, 502 with the failure. Claude Code · Opus 5.5 · 2026-11-23.
 */
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

interface ClearAnswer {
  workflow_id: string; package_id?: string; run_status?: string; outcome?: "dry_run" | "cleared" | "refused" | string;
  reason?: string; stopped?: boolean; step?: { tables?: unknown; kept?: unknown }; audit?: unknown;
}
interface ClearResponse { workflow_id: string; state?: string; answer?: ClearAnswer; error?: string }

async function clearRun(workflowId: string, dryRun: boolean, reason: string): Promise<ClearResponse> {
  const response = await fetch(`/api/review/runs/${encodeURIComponent(workflowId)}/clear`, {
    method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ dry_run: dryRun, reason }),
  });
  const body = await response.json().catch(() => ({})) as ClearResponse & { detail?: unknown };
  if (!response.ok && response.status !== 202) {
    const detail = typeof body.detail === "string" ? body.detail : body.error;
    throw new Error(detail || `Clearing failed (${response.status})`);
  }
  return body;
}

/** What a clear touches, in plain lines: table name and row count when the engine gives them. */
function tableLines(tables: unknown): string[] {
  if (Array.isArray(tables)) return tables.map(item => {
    if (item && typeof item === "object") {
      const record = item as Record<string, unknown>;
      const name = String(record.table ?? record.name ?? "table");
      const rows = record.rows ?? record.count ?? record.deleted;
      return rows === undefined ? name : `${name}: ${String(rows)}`;
    }
    return String(item);
  });
  if (tables && typeof tables === "object") return Object.entries(tables as Record<string, unknown>).map(([name, rows]) => `${name}: ${String(rows)}`);
  return [];
}

export function ClearRun({ workflowId, current }: { workflowId: string; current: boolean }) {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState(current ? "" : "Older run of the same file; its reviews were finished in the newer run.");
  const check = useMutation({ mutationFn: () => clearRun(workflowId, true, reason) });
  const clear = useMutation({ mutationFn: () => clearRun(workflowId, false, reason),
    onSuccess: () => { void client.invalidateQueries({ queryKey: ["review", "pending"] }); } });
  if (!open) return <button type="button" className="pw-button" onClick={() => setOpen(true)}>{current ? "Clear this run" : "Clear this older run"}</button>;
  const preview = check.data?.answer;
  const done = clear.data;
  return <section className="pk-clear" aria-label="Clear this run">
    {current && <p className="pk-bad">This is the package's current run. Clearing it stops its processing.</p>}
    <label className="pk-clear-reason">Why<input value={reason} onChange={event => setReason(event.target.value)} placeholder="Say why this run should go" /></label>
    {!preview && <button type="button" className="pw-button" disabled={!reason.trim() || check.isPending} onClick={() => check.mutate()}>
      {check.isPending ? "Checking…" : "Show what would be removed"}</button>}
    {check.isError && <p className="pk-bad" role="alert">{check.error.message}</p>}
    {check.data && !preview && <p className="pk-muted" role="status">Still checking ({check.data.workflow_id}). Try again in a minute.</p>}
    {preview && !done && <>
      <p>{preview.outcome === "refused" || preview.outcome === "skipped" ? <span className="pk-bad">Not allowed: {preview.reason}</span> : "Clearing would remove (rows per table):"}</p>
      <ul className="pk-clear-list">{tableLines(preview.step?.tables).map(line => <li key={line}>{line}</li>)}</ul>
      {tableLines(preview.step?.kept).length > 0 && <><p className="pk-muted">Kept, with the reason:</p>
        <ul className="pk-clear-list">{tableLines(preview.step?.kept).map(line => <li key={line}>{line}</li>)}</ul></>}
      {preview.outcome !== "refused" && preview.outcome !== "skipped" && <button type="button" className="pw-button pw-primary" disabled={clear.isPending} onClick={() => clear.mutate()}>
        {clear.isPending ? "Clearing…" : "Clear it"}</button>}
    </>}
    {clear.isError && <p className="pk-bad" role="alert">Clearing failed: {clear.error.message}</p>}
    {done && (done.answer
      ? <p role="status">{done.answer.outcome === "cleared" ? "Cleared. It won't ask for reviews again." : `Not cleared: ${done.answer.reason ?? done.answer.outcome}`}</p>
      : <p className="pk-muted" role="status">Clearing is still running ({done.workflow_id}). This page updates when it finishes.</p>)}
  </section>;
}
