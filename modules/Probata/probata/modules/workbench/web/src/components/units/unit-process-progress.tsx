import { useQuery } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { Button } from "@/components/ui/button";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { AppLink, useBrowserSearchParams } from "@/lib/router-compat";
import { processIsOpen, processParamName, readUnitProcess, verifiedSourceReaderParams } from "@/lib/unit-catalog-client";

/** Show the real progress of the selected unit's latest process run.
 * Inputs: the `unit` URL parameter and that unit's `wf_<unit_id>` workflow parameter. Output: state, per-source step,
 * record counts and errors, with a reader link for each verified source. Effects: polls the process route every 3 seconds
 * while the run is open and stops once it closes or a read fails (Retry restarts it); nothing is written.
 * Choose in the Activity / Workflow card; start runs from the unit list.
 */
export function UnitProcessProgress() {
  const params = useBrowserSearchParams();
  const unitId = params.get("unit") || "";
  const workflowId = unitId ? params.get(processParamName(unitId)) || "" : "";
  const run = useQuery({
    queryKey: ["unit-process", unitId, workflowId], enabled: !!unitId && !!workflowId, retry: false,
    queryFn: ({ signal }) => readUnitProcess(unitId, workflowId, signal),
    refetchInterval: query => (query.state.error || !processIsOpen(query.state.data) ? false : 3000),
  });
  if (!unitId) return <div className="pw-empty"><div className="pw-empty-symbol"><Activity size={29} strokeWidth={1.25} /></div><h3>No unit selected</h3><p>Select a unit in Source Package, then choose Process.</p></div>;
  if (!workflowId) return <div className="pw-empty"><div className="pw-empty-symbol"><Activity size={29} strokeWidth={1.25} /></div><h3>No processing run for this unit</h3><p>Unit <span className="break-all">{unitId}</span> has no run recorded in this URL. Choose Process in the unit list.</p></div>;
  const status = run.data;
  const error = run.error instanceof Error ? run.error.message : "";
  return <div className="space-y-3 p-4 text-sm" aria-label="Processing progress">
    <p className="break-all">Unit <code>{unitId}</code> · workflow <code>{workflowId}</code></p>
    {run.isPending && <p role="status">Reading the process run…</p>}
    {error && <div role="alert" className="space-y-2"><p>{error}</p><Button type="button" variant="outline" disabled={run.isFetching} onClick={() => void run.refetch()}>Retry</Button></div>}
    {status && <>
      <p role="status">State: <strong>{status.state}</strong> · Temporal: {status.temporal_status}{processIsOpen(status) ? " · refreshing every 3 seconds" : ""}</p>
      <table className="w-full text-left"><thead><tr><th>Source</th><th>Format</th><th>Step</th><th>Records</th><th>Result</th></tr></thead><tbody>
        {status.sources.map(source => {
          const reader = verifiedSourceReaderParams(unitId, source);
          return <tr key={`${source.occurrence_id}/${source.version_id}`}>
            <td className="break-all">{source.occurrence_id}<br /><small>version {source.version_id}</small></td>
            <td>{source.format}</td><td>{source.step}</td><td>{source.record_count ?? "n/a"}</td>
            <td>{source.error ? <span role="alert">{source.error}</span> : reader ? <AppLink className="underline" href={intakeWorkspaceHref(params, reader)}>Read verified context</AppLink> : "In progress"}</td></tr>;
        })}
      </tbody></table>
    </>}
  </div>;
}
