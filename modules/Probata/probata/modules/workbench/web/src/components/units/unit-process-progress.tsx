import { Activity } from "lucide-react";
import { ContainerWorkflowSteps } from "@/components/intake/container-page";
import { PackageProcessPanel } from "@/components/intake/package-process-panel";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { packageProcessParam } from "@/lib/intake-client";
import { useBrowserSearchParams } from "@/lib/router-compat";

/** Show the real progress of the selected package's latest process run, and of the container marking run when one is stored.
 * Inputs: the `unit` URL parameter (package id) and its `wf_<package>` workflow parameter; `container` and `mark_wf` for the marking run. Output: the same polled members table as the Source Package card
 * (detected format, route, step, record count, errors, reader link for verified members) and the marking steps. Effects: read-only polling on the 1 s then 3 s schedule; nothing is started from here.
 * Choose it in the Activity / Workflow card; start runs from the package page.
 */
export function UnitProcessProgress() {
  const params = useBrowserSearchParams();
  const packageId = params.get("unit") || "";
  const workflowId = packageId ? params.get(packageProcessParam(packageId)) || "" : "";
  const containerId = params.get("container") || "";
  const markWorkflow = params.get("mark_wf") || "";
  const empty = (title: string, text: string) => <div className="pw-empty"><div className="pw-empty-symbol"><Activity size={29} strokeWidth={1.25} /></div><h3>{title}</h3><p>{text}</p></div>;
  if (!packageId && !(containerId && markWorkflow)) return empty("No package selected", "Open a package in Source Package, then choose Process.");
  return (
    <div className="space-y-3 p-4 text-sm dremio-ui" aria-label="Processing progress">
      {containerId && markWorkflow && <ContainerWorkflowSteps containerId={containerId} workflowId={markWorkflow} />}
      {packageId && !workflowId && empty("No processing run for this package", `Package ${packageId.slice(0, 8)} has no run recorded in this URL. Choose Process on its page.`)}
      {packageId && workflowId && <PackageProcessPanel readOnly packageId={packageId} workflowId={workflowId} onWorkflow={() => undefined} readerHref={(reader) => intakeWorkspaceHref(params, reader)} />}
    </div>
  );
}
