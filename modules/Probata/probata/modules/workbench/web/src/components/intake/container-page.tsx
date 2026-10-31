import { useMemo } from "react";
import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import BreadCrumbs from "@/donors/dremio/bread-crumbs";
import CatalogListingView from "@/donors/dremio/catalog-listing";
import Wiki from "@/donors/dremio/wiki";
import CatalogDetailsPanel from "@/donors/dremio/catalog-details-panel";
import { containerEntity, packageToNode } from "@/donors/dremio/adapter";
import { PureEntityIcon } from "@/donors/dremio/entity-icon";
import type { DremioNode } from "@/donors/dremio/resource-tree-utils";
import { INTAKE_CAPABILITIES } from "@/lib/intake-capabilities";
import { useOperatingMode } from "@/lib/fixed-case-context";
import { markContainer, newRequestKey, noWorkerWarning, readContainerWorkflow, readIntakeContainer, runIsOpen, type IntakeContainerDetail, type IntakeContainerSummary, type MemberStatus } from "@/lib/intake-client";
import { usePollInterval, usePolledRun } from "./use-polled-run";
import { ManifestStatusBadge, MemberStatusCell } from "./intake-status";

/** Read one container with its packages and manifest, following `members_cursor` pages, and poll while its manifest is still being written.
 * Inputs: the container id and enabled flag. Output: the infinite query (pages of the detail) plus the merged detail. Effects: GETs `/containers/{id}`; polls every 1 s then 3 s while the manifest is pending.
 */
export function useContainerDetail(containerId: string | undefined) {
  const refetchInterval = usePollInterval(`container:${containerId}`, (data) => (data as { pages?: IntakeContainerDetail[] } | undefined)?.pages?.[0]?.manifest.status === "pending");
  const query = useInfiniteQuery({
    queryKey: ["intake-container", containerId], enabled: !!containerId, retry: false, staleTime: 0, initialPageParam: "",
    queryFn: ({ pageParam, signal }) => readIntakeContainer(containerId as string, pageParam || undefined, signal),
    getNextPageParam: (page) => page.members_next_cursor || undefined, refetchInterval,
  });
  const detail = useMemo<IntakeContainerDetail | undefined>(() => {
    const pages = query.data?.pages;
    if (!pages?.length) return undefined;
    return { ...pages[0], members: pages.flatMap((page) => page.members), members_next_cursor: pages[pages.length - 1].members_next_cursor };
  }, [query.data]);
  return { query, detail };
}

/** Pick the summary for a container from the detail's `container` object, falling back to the list entry. */
export function summaryFrom(detail: IntakeContainerDetail, fallback?: IntakeContainerSummary): IntakeContainerSummary | undefined {
  const raw = detail.container as Partial<IntakeContainerSummary>;
  if (raw && typeof raw.container_id === "string") return { container_id: raw.container_id, label: raw.label ?? "", root: raw.root ?? "", path: raw.path ?? "", member_count: raw.member_count ?? detail.members.length, package_count: raw.package_count ?? detail.packages.length, manifest_status: raw.manifest_status ?? detail.manifest.status };
  return fallback;
}

/** Steps of the marking workflow for a container, with the state of each.
 * Inputs: container id and the stored workflow id. Output: a list of steps. Effects: polls the workflow read on the shared 1 s then 3 s schedule; announces failures with role=alert.
 */
export function ContainerWorkflowSteps({ containerId, workflowId }: { containerId: string; workflowId: string }) {
  const run = usePolledRun({ queryKey: ["intake-container-workflow", containerId, workflowId], enabled: true, queryFn: (signal) => readContainerWorkflow(containerId, workflowId, signal), isOpen: (data) => !data || runIsOpen(data.state) });
  if (run.error) return <div role="alert" className="intake-alert">{`Couldn't read marking workflow ${workflowId.slice(0, 8)}: ${run.error instanceof Error ? run.error.message : "request failed"}`}<button type="button" className="intake-btn intake-btn--secondary" onClick={() => void run.refetch()}>Retry</button></div>;
  if (!run.data) return <p role="status" className="intake-field__help">Reading the marking workflow…</p>;
  return (
    <section aria-label="Marking workflow" className="workflow-steps">
      <p role="status">{`Marking: ${run.data.state}`}</p>
      {noWorkerWarning(runIsOpen(run.data.state), run.data.pollers) && <div role="alert" className="intake-alert">{noWorkerWarning(runIsOpen(run.data.state), run.data.pollers)}</div>}
      <ol>{run.data.steps.map((step) => <li key={step.name} className={`workflow-steps__${step.state}`}><strong>{step.name}</strong> {step.state}{step.detail ? `: ${step.detail}` : ""}</li>)}</ol>
    </section>
  );
}

/** The container page: manifest status, packages and the Dremio dataset page (Columns = members, Wiki = generated manifest summary, Overview and labels).
 * Inputs: the container id, a list-derived summary, `onOpenPackage(id, containerId)`, the stored marking workflow id and `onNavigateRoot`. Output: the page.
 * Effects: reads the container (polling while the manifest is pending); "Retry write" re-sends the mark for the same root and path with a new request key so the server can write the manifest again;
 * nothing is moved, copied or deleted and mismatches are only shown. Choose it when a container node or Containers entry is opened.
 */
export function ContainerPage({ containerId, summary, onOpenPackage, markWorkflowId, onClose, panel = false }: {
  containerId: string; summary?: IntakeContainerSummary; onOpenPackage: (packageId: string, containerId: string) => void; markWorkflowId?: string; onClose?: () => void; panel?: boolean;
}) {
  const queryClient = useQueryClient();
  const mode = useOperatingMode();
  const { query, detail } = useContainerDetail(containerId);
  const info = detail ? summaryFrom(detail, summary) : summary;
  const retryWrite = useMutation({
    mutationFn: () => markContainer({ root: info?.root ?? "", path: info?.path ?? "", label: info?.label || undefined, request_key: newRequestKey() }, mode),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["intake-container", containerId] }),
  });
  const packages: DremioNode[] = useMemo(() => (detail && info ? detail.packages.map((pkg) => packageToNode(pkg, info)) : []), [detail, info]);
  const entity = useMemo(() => (detail && info ? containerEntity(detail, info) : undefined), [detail, info]);
  const error = query.error instanceof Error ? `Couldn't read container ${containerId.slice(0, 8)}: ${query.error.message}` : undefined;
  const statusByPath = useMemo(() => new Map((detail?.members ?? []).map((member) => [member.archive_entry ? `${member.path} (${member.archive_entry})` : member.path, member])), [detail]);
  const columnExtra = (column: { name: string; status?: MemberStatus }) => {
    const member = statusByPath.get(column.name);
    return column.status ? <MemberStatusCell status={column.status} b2Version={member?.b2_version} /> : null;
  };
  const footer = query.hasNextPage ? <button type="button" className="resourceTreeNode-loadMore listing-load-more" disabled={query.isFetchingNextPage} onClick={() => void query.fetchNextPage()}>{query.isFetchingNextPage ? "Loading more…" : "Load more members"}</button> : null;
  const title = info?.label || info?.path || containerId;

  if (panel) {
    return <CatalogDetailsPanel entity={entity} title={title} iconName="entities/space" isLoading={query.isPending} error={error} onClose={onClose ?? (() => undefined)} focusOnOpen capabilities={INTAKE_CAPABILITIES} renderColumnExtra={columnExtra} columnsFooter={footer}>
      {detail && <div className="intake-panel-badge"><ManifestStatusBadge manifest={detail.manifest} onRetryWrite={() => retryWrite.mutate()} retrying={retryWrite.isPending} /></div>}
    </CatalogDetailsPanel>;
  }
  return (
    <div className="container-page">
      <CatalogListingView
        title={<><PureEntityIcon entityType="SPACE" locked={detail?.manifest.status === "credential_missing"} style={{ width: 24, height: 24 }} /><h3 className="container-page__title"><BreadCrumbs fullPath={[title]} showCopyButton copyText={info ? `${info.root}:${info.path}` : title} /></h3></>}
        rows={packages} isLoading={query.isPending} error={error} onRetry={() => void query.refetch()} emptyTitle="No packages yet. Check files in this container, then choose Mark package."
        onOpen={(node) => onOpenPackage(String(node.meta?.packageId), containerId)} />
      <div className="container-page__body">
        {detail && <ManifestStatusBadge manifest={detail.manifest} onRetryWrite={() => retryWrite.mutate()} retrying={retryWrite.isPending} />}
        {retryWrite.isError && <div role="alert" className="intake-alert">{`Couldn't retry the manifest write for ${info?.path ?? containerId}: ${retryWrite.error instanceof Error ? retryWrite.error.message : "request failed"}`}</div>}
        {markWorkflowId && <ContainerWorkflowSteps containerId={containerId} workflowId={markWorkflowId} />}
        <Wiki entity={entity} isLoading={query.isPending} error={error} capabilities={INTAKE_CAPABILITIES} renderColumnExtra={columnExtra} columnsFooter={footer} />
      </div>
    </div>
  );
}
