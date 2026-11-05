import { Activity } from "lucide-react";
import { ContainerWorkflowSteps } from "@/components/intake/container-page";
import { PackageProcessPanel } from "@/components/intake/package-process-panel";
import { NativeChatGPTPanel } from "@/components/intake/native-chatgpt-panel";
import { intakeWorkspaceHref } from "@/lib/intake-workspace-href";
import { packageProcessParam } from "@/lib/intake-client";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";

/** Show the real progress of the selected package's latest process run, and of the container marking run when one is stored.
 * Inputs: the selected `context_unit` (or legacy `unit`) and its package-specific workflow parameter;
 * `container` and `mark_wf` for the marking run. Output: member format, route, state, record count and reader links.
 * Effects: polls Temporal and starts processing only when the user clicks Process for a canonical package.
 */
export function UnitProcessProgress() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const canonicalPackageId = params.get("context_unit") || "";
  const packageId = canonicalPackageId || params.get("unit") || "";
  const workflowId = packageId ? params.get(packageProcessParam(packageId)) || "" : "";
  const containerId = params.get("container") || "";
  const markWorkflow = params.get("mark_wf") || "";
  const empty = (title: string, text: string) => <div className="pw-empty"><div className="pw-empty-symbol"><Activity size={29} strokeWidth={1.25} /></div><h3>{title}</h3><p>{text}</p></div>;
  const process = <PackageProcessPanel readOnly={!canonicalPackageId} packageId={packageId}
    workflowId={workflowId || undefined}
    onWorkflow={(id) => void navigate.replace(intakeWorkspaceHref(params, { [packageProcessParam(packageId)]: id }))}
    readerHref={(reader) => intakeWorkspaceHref(params, reader)} />;
  if (!packageId && !(containerId && markWorkflow)) return empty("No package selected", "Open a package in Source Package, then choose Process.");
  return (
    <div className="space-y-3 p-4 text-sm dremio-ui" aria-label="Processing progress">
      {containerId && markWorkflow && <ContainerWorkflowSteps containerId={containerId} workflowId={markWorkflow} />}
      {packageId && !canonicalPackageId && !workflowId && empty("No processing run for this package", `Package ${packageId.slice(0, 8)} has no run recorded in this URL. Choose Process on its page.`)}
      {canonicalPackageId ? <NativeChatGPTPanel unitId={canonicalPackageId} fallback={process} /> : workflowId && process}
    </div>
  );
}
