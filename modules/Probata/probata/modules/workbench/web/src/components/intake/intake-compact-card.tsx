import { useInfiniteQuery } from "@tanstack/react-query";
import { Box, FolderOpen } from "lucide-react";
import { listIntakeContainers, packageProcessParam, readPackageProcess, runIsOpen } from "@/lib/intake-client";
import { shortId } from "@/lib/intake-selection";
import { useBrowserSearchParams } from "@/lib/router-compat";
import { usePolledRun } from "./use-polled-run";

/** The collapsed Source Package card: counts only, then Open.
 * Inputs: `onOpen` to expand the card. Output: the number of marked containers and packages, and the state of the run in the URL when one is stored. No tree here (spec section 7).
 * Effects: GET `/api/intake/containers` (first page, following cursors for the counts) and, when the URL holds a package workflow, a polled read of that run. Choose it in the nine-card grid.
 */
export function IntakeCompactCard({ onOpen }: { onOpen: () => void }) {
  const params = useBrowserSearchParams();
  const packageId = params.get("unit") || "";
  const workflowId = packageId ? params.get(packageProcessParam(packageId)) || "" : "";
  const containers = useInfiniteQuery({
    queryKey: ["intake-containers"], initialPageParam: "", retry: false,
    queryFn: ({ pageParam, signal }) => listIntakeContainers(pageParam || undefined, signal), getNextPageParam: (page) => page.next_cursor || undefined,
  });
  const run = usePolledRun({ queryKey: ["intake-package-process", packageId, workflowId], enabled: !!workflowId, queryFn: (signal) => readPackageProcess(packageId, workflowId, signal), isOpen: (data) => !data || runIsOpen(data.state) });
  const items = containers.data?.pages.flatMap((page) => page.items) ?? [];
  const packages = items.reduce((sum, item) => sum + item.package_count, 0);
  const more = containers.hasNextPage ? "+" : "";
  return (
    <div className="pw-empty intake-compact">
      <div className="pw-empty-symbol"><Box size={29} strokeWidth={1.25} /></div>
      {containers.isError ? <p role="alert">{`Couldn't list containers: ${containers.error instanceof Error ? containers.error.message : "request failed"}`}</p> : (
        <dl className="intake-compact__counts">
          <div><dt>Containers</dt><dd>{containers.isPending ? "…" : `${items.length.toLocaleString("en-US")}${more}`}</dd></div>
          <div><dt>Packages</dt><dd>{containers.isPending ? "…" : `${packages.toLocaleString("en-US")}${more}`}</dd></div>
          <div><dt>Last run</dt><dd>{!workflowId ? "None open" : run.data ? `${run.data.state} (${shortId(workflowId)})` : run.error ? "unreadable" : "…"}</dd></div>
        </dl>
      )}
      <button className="pw-button pw-primary" onClick={onOpen}><FolderOpen size={16} /> Open</button>
    </div>
  );
}
