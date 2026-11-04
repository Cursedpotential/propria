import { useMemo } from "react";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import { shortId } from "@/lib/intake-selection";
import { PackageProcessPanel } from "./package-process-panel";
import { ShortId } from "./intake-status";
import { useContainerDetail } from "./container-page";

/** The package page: where the package sits and the Process action with per-member progress.
 * Inputs: the package id, the container id when known, the stored process workflow id, and callbacks to store a workflow, open the container and build reader links.
 * Output: breadcrumbs (container, package), the package id with copy, and `PackageProcessPanel`. Effects: reads the container to find the package's name and member count; processing starts only on the Process button.
 * Choose it when a package node is opened. A package is the dataset (ADR-0101); there is no separate dataset object.
 */
export function PackagePage({ packageId, containerId, workflowId, onWorkflow, onOpenContainer, readerHref }: {
  packageId: string; containerId?: string; workflowId?: string; onWorkflow: (workflowId: string) => void; onOpenContainer: () => void; readerHref: (params: Record<string, string>) => string;
}) {
  const { detail } = useContainerDetail(containerId);
  const pkg = useMemo(() => detail?.packages.find((entry) => entry.package_id === packageId), [detail, packageId]);
  const containerLabel = detail ? ((detail.container as { label?: string; path?: string }).label || (detail.container as { path?: string }).path || containerId) : containerId;
  const name = pkg?.name ?? `Package ${shortId(packageId)}`;
  return (
    <div className="package-page">
      <div className="package-page__head">
        <PureEntityIcon entityType="VIRTUAL_DATASET" style={{ width: 24, height: 24 }} />
        <h3 className="container-page__title">
          <BreadCrumbs fullPath={containerLabel ? [containerLabel, name] : [name]} onNavigate={(index) => { if (index === 0 && containerLabel) onOpenContainer(); }} />
        </h3>
        <span className="package-page__id">package <ShortId id={packageId} label="package id" /></span>
      </div>
      <PackageProcessPanel packageId={packageId} memberCount={pkg?.member_count} workflowId={workflowId} onWorkflow={onWorkflow} readerHref={readerHref} />
    </div>
  );
}
